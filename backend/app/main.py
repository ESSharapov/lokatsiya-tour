import hashlib
import io
import json
import os
import re
import secrets
from collections import Counter, defaultdict
from datetime import datetime, timedelta, date
from pathlib import Path
from typing import Optional

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, InvalidHashError
from fastapi import FastAPI, Depends, HTTPException, Response, Cookie, Query, Request
from fastapi.responses import StreamingResponse, JSONResponse
from starlette.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter

from .excel_safety import save_literal_workbook
from .db import SessionLocal, Base, engine, ensure_query_indexes
from .models import User, Session as AuthSession, City, Category, TouristObject, ObjectDetail, Platform, Review, ReviewDetail, UserBlock, AdminState, AdminEvent

ROLE_TABS = {
    'tourist_analyst': [('objects_topics', 'Объекты и темы интереса', 'map-pinned'), ('territory_dynamics', 'Динамика и сравнение территорий', 'chart-no-axes-combined'), ('problems_perception', 'Проблемы и восприятие', 'message-circle')],
    'government': [('interest_geography', 'Динамика и география интереса', 'map'), ('priorities', 'Проблемы и приоритеты развития', 'construction'), ('sentiment_seasons', 'Сезонность и динамика восприятия', 'calendar-days')],
    'investor': [('location_trends', 'Сравнение локаций: интерес и тренды', 'chart-no-axes-combined'), ('object_seasons', 'Объекты и сезонность', 'trending-up'), ('potential', 'Сильные стороны и потенциал развития', 'building-2')],
    'researcher': [('territory_compare', 'Сравнение территорий', 'layers'), ('interest_structure', 'Динамика и структура интереса', 'chart-no-axes-combined'), ('perception_change', 'Динамика восприятия', 'message-circle')],
}
ROLE_NAMES = {
    'tourist_analyst': 'Аналитик туристической организации',
    'government': 'Специалист органа власти',
    'investor': 'Инвестор/девелопер',
    'researcher': 'Аналитик предметной области',
}
PRODUCTION = os.getenv('TOUR_PRODUCTION') == '1'
app = FastAPI(title='Локация Тур API', version='1.0.0', docs_url=None if PRODUCTION else '/docs', redoc_url=None if PRODUCTION else '/redoc', openapi_url=None if PRODUCTION else '/openapi.json')
@app.middleware('http')
async def response_security_headers(request: Request, call_next):
    path = request.scope.get('path', '')
    response = None
    body_exceeded = False
    if path.startswith('/api/') and request.method in ('POST', 'PUT', 'PATCH', 'DELETE'):
        origin = request.headers.get('origin')
        allowed = {'http://localhost:5173', 'http://127.0.0.1:5173', 'http://localhost:8000', 'http://127.0.0.1:8000'}
        if PRODUCTION: allowed.clear()
        allowed.update(x.strip() for x in os.getenv('TOUR_ALLOWED_ORIGINS', '').split(',') if x.strip())
        if origin is not None and origin not in allowed:
            response = JSONResponse({'detail':'Недопустимый источник запроса'}, status_code=403)
        upload = path.rstrip('/') == '/api/admin/data/import'
        limit = 176 * 1024 * 1024 if upload else 64 * 1024
        raw_length = request.headers.get('content-length')
        if response is None and raw_length is not None:
            try:
                length = int(raw_length)
                if length < 0: raise ValueError()
            except ValueError:
                response = JSONResponse({'detail':'Некорректный Content-Length'}, status_code=400)
            else:
                if length > limit:
                    response = JSONResponse({'detail':'Превышен допустимый размер запроса'}, status_code=413)
        if response is None and upload:
            def check_upload_auth():
                with SessionLocal() as db:
                    user = current_user(request.cookies.get(COOKIE), db)
                    if user.role != 'admin': raise HTTPException(403, 'Требуются права администратора')
            try:
                await run_in_threadpool(check_upload_auth)
            except HTTPException as exc:
                response = JSONResponse({'detail':exc.detail}, status_code=exc.status_code)
            if response is None and request.headers.get('content-type','').split(';',1)[0].strip().lower() != 'multipart/form-data':
                response = JSONResponse({'detail':'Требуется multipart/form-data'}, status_code=415)
        # Bound actual streamed bytes too; do not rely solely on Content-Length.
        if response is None:
            receive = request._receive
            received = 0
            async def limited_receive():
                nonlocal received, body_exceeded
                message = await receive()
                if message['type'] == 'http.request':
                    received += len(message.get('body', b''))
                    if received > limit:
                        body_exceeded = True
                        raise HTTPException(413, 'Превышен допустимый размер запроса')
                return message
            request._receive = limited_receive
    if response is None:
        try:
            response = await call_next(request)
        except Exception:
            if not body_exceeded:
                raise
        if body_exceeded:
            response = JSONResponse({'detail':'Превышен допустимый размер запроса'}, status_code=413)
    response.headers.setdefault('X-Content-Type-Options', 'nosniff')
    if path.startswith('/api/'):
        response.headers.setdefault('Cache-Control', 'no-store')
    return response

PH = PasswordHasher()
COOKIE = 'tour_session'
GEOFILE = Path(__file__).resolve().parent.parent/'data'/'sverdlovskaya_oblast.csv'

@app.on_event('startup')
def init_db():
    Base.metadata.create_all(engine)
    ensure_query_indexes()
    from .admin import bootstrap_admin
    bootstrap_admin()

def get_db():
    with SessionLocal() as db:
        yield db

def current_user(token: Optional[str] = Cookie(None, alias=COOKIE), db: DBSession = Depends(get_db)):
    if not token:
        raise HTTPException(401, 'Требуется вход')
    digest = hashlib.sha256(token.encode()).hexdigest()
    sess = db.get(AuthSession, digest)
    if not sess or sess.expires_at <= datetime.utcnow():
        raise HTTPException(401, 'Сессия истекла')
    user = db.get(User, sess.user_id)
    if not user or db.get(UserBlock, user.id):
        raise HTTPException(401, 'Пользователь не найден')
    return user

class Credentials(BaseModel):
    email: str
    password: str

class Registration(Credentials):
    role: str

def profile(u):
    return {'id':u.id, 'email':u.email, 'role':u.role, 'role_name':('Администратор системы' if u.role=='admin' else ROLE_NAMES.get(u.role, u.role))}

def start_session(response, db, u):
    token = secrets.token_urlsafe(36)
    digest = hashlib.sha256(token.encode()).hexdigest()
    db.add(AuthSession(token_hash=digest, user_id=u.id, expires_at=datetime.utcnow()+timedelta(days=7)))
    db.commit()
    response.set_cookie(COOKIE, token, max_age=7*86400, httponly=True, secure=os.getenv('COOKIE_SECURE')=='1', samesite='lax', path='/')

@app.get('/api/roles')
def roles():
    return [{'id':k,'name':v} for k,v in ROLE_NAMES.items()]

@app.post('/api/auth/register', status_code=201)
def register(payload: Registration, db: DBSession=Depends(get_db)):
    email = payload.email.strip().lower()
    if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', email):
        raise HTTPException(422, 'Неверный формат email')
    if not payload.password or len(payload.password)>1024:
        raise HTTPException(422, 'Введите пароль длиной до 1024 символов')
    if len(email)>320: raise HTTPException(422, 'Слишком длинный email')
    if payload.role not in ROLE_NAMES:
        raise HTTPException(422, 'Выберите роль')
    if db.scalar(select(User).where(func.lower(User.email)==email)):
        raise HTTPException(409, 'Такой email уже зарегистрирован')
    u = User(email=email, password_hash=PH.hash(payload.password), role=payload.role)
    db.add(u)
    db.add(AdminEvent(actor=email,action='Регистрация пользователя',status='Успешно',detail=payload.role))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, 'Такой email уже зарегистрирован')
    return {'message':'Аккаунт создан. Теперь войдите.'}

@app.post('/api/auth/login')
def login(payload: Credentials, response: Response, db: DBSession=Depends(get_db)):
    if len(payload.password)>1024 or len(payload.email)>320:
        raise HTTPException(401, 'Неверный email или пароль')
    u = db.scalar(select(User).where(func.lower(User.email)==payload.email.strip().lower()))
    if not u or db.get(UserBlock, u.id):
        raise HTTPException(401, 'Неверный email или пароль')
    try:
        valid = PH.verify(u.password_hash, payload.password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        valid = False
    if not valid:
        raise HTTPException(401, 'Неверный email или пароль')
    start_session(response, db, u)
    return profile(u)

@app.get('/api/auth/me')
def me(u: User=Depends(current_user)):
    return profile(u)

@app.post('/api/auth/logout')
def logout(response: Response, token: Optional[str]=Cookie(None, alias=COOKIE), db: DBSession=Depends(get_db)):
    if token:
        s = db.get(AuthSession, hashlib.sha256(token.encode()).hexdigest())
        if s:
            db.delete(s)
            db.commit()
    response.delete_cookie(COOKIE, path='/')
    return {'ok':True}

@app.get('/api/navigation')
def navigation(preview: str|None=None, u: User=Depends(current_user)):
    from .admin import ADMIN_TABS
    if preview is not None and (u.role!='admin' or preview not in ROLE_TABS):
        raise HTTPException(403,'Недоступно для выбранной роли')
    tabs = ROLE_TABS.get(preview or u.role, ADMIN_TABS if u.role=='admin' else [])
    return [{'id':a,'title':b,'icon':c} for a,b,c in tabs]

@app.get('/api/filters')
def filters(db:DBSession=Depends(get_db), _u: User=Depends(current_user)):
    return {
        'cities':[{'id':i,'name':n} for i,n in db.execute(select(City.city_id,City.city_name).order_by(City.city_name))],
        'objects':[{'id':i,'name':n,'city_id':c,'category_id':cat} for i,n,c,cat in db.execute(select(TouristObject.object_id,TouristObject.object_name,TouristObject.city_id,TouristObject.category_id).order_by(TouristObject.object_name))],
        'platforms':[{'id':i,'name':n} for i,n in db.execute(select(Platform.platform_id,Platform.platform_name).order_by(Platform.platform_id))],
    }

def get_objects(db:DBSession, city_id: int|None=None, object_id:int|None=None):
    q = (select(TouristObject.object_id, TouristObject.object_name, TouristObject.city_id, City.city_name,
                Category.category_id, Category.category_name, TouristObject.latitude, TouristObject.longitude,
                ObjectDetail.rating, ObjectDetail.rating_count)
         .join(City, City.city_id==TouristObject.city_id)
         .join(Category, Category.category_id==TouristObject.category_id)
         .join(ObjectDetail, ObjectDetail.object_id==TouristObject.object_id))
    if city_id is not None:
        q = q.where(TouristObject.city_id == city_id)
    if object_id is not None:
        q = q.where(TouristObject.object_id == object_id)
    return [dict(row._mapping) for row in db.execute(q.order_by(TouristObject.object_name))]

def compute_dashboard(db, city_id=None, object_id=None, date_from=None, date_to=None, platform_id=None):
    # Object count deliberately ignores object_id, period and platform.
    city_object_rows = get_objects(db, city_id)
    selected_rows = get_objects(db, city_id, object_id)
    object_ids = [r['object_id'] for r in selected_rows]
    reviews_count = 0
    if object_ids:
        q = select(func.count()).select_from(Review).where(Review.object_id.in_(object_ids))
        if date_from:
            q = q.where(Review.published_at >= date_from)
        if date_to:
            q = q.where(Review.published_at <= date_to)
        if platform_id is not None:
            q = q.where(Review.platform_id == platform_id)
        reviews_count = db.scalar(q) or 0
    rating_total = sum(r['rating_count'] for r in selected_rows)
    mean_rating = round(sum(r['rating'] for r in selected_rows)/len(selected_rows),2) if selected_rows else None
    breakdown_counter = Counter(r['category_name'] for r in selected_rows)
    by_cat = [{'name':k,'count':v,'share':round(v/len(selected_rows)*100,2)} for k,v in sorted(breakdown_counter.items())] if selected_rows else []
    top = sorted(selected_rows,key=lambda r:(-r['rating_count'],r['object_name']))[:10]
    return {'kpi':{'objects':len(city_object_rows),'ratings':rating_total,'reviews':reviews_count,'avg_rating':mean_rating},
            'objects':selected_rows,'categories':by_cat,'top':top,
            'applied_filters':{'city_id':city_id,'object_id':object_id,'date_from':str(date_from) if date_from else None,'date_to':str(date_to) if date_to else None,'platform_id':platform_id}}

@app.get('/api/overview')
def overview(city_id:int|None=None, object_id:int|None=None, date_from:date|None=None, date_to:date|None=None, platform_id:int|None=None, db:DBSession=Depends(get_db), _u:User=Depends(current_user)):
    return compute_dashboard(db, city_id, object_id, date_from, date_to, platform_id)

@app.get('/api/geojson')
def geojson(_u:User=Depends(current_user)):
    import csv
    with GEOFILE.open(encoding='utf-8-sig',newline='') as fh:
        data = next(csv.DictReader(fh,delimiter=';'))
    coords = json.loads(data['region_polygon'])
    # Original file stores [latitude, longitude]. Each ring needs closure.
    rings=[]
    for ring in coords:
        points=[[float(pt[1]),float(pt[0])] for pt in ring]
        if len(points)>2:
            if points[0]!=points[-1]: points.append(points[0])
            rings.append(points)
    return {'type':'FeatureCollection','features':[{'type':'Feature','properties':{'name':data['region_name']},'geometry':{'type':'MultiPolygon','coordinates':[[ring] for ring in rings]}}]}

def make_excel(data, city_name, object_name, platform_name):
    wb=Workbook()
    overview=wb.active; overview.title='Показатели'
    overview.append(['Локация Тур — Обзор области','Значение'])
    overview.append(['Сформировано',datetime.now().strftime('%d.%m.%Y %H:%M')])
    for name,value in [('Населённый пункт',city_name),('Объект',object_name),('Период с',data['applied_filters']['date_from'] or 'Все'),('Период по',data['applied_filters']['date_to'] or 'Все'),('Платформа отзывов',platform_name),('Количество объектов',data['kpi']['objects']),('Количество оценок',data['kpi']['ratings']),('Количество отзывов',data['kpi']['reviews']),('Средняя оценка',data['kpi']['avg_rating'])]:
        overview.append([name,value])
    rows=[('Туристические объекты',['Название','Населённый пункт','Категория','Средняя оценка','Количество оценок'],[[r['object_name'],r['city_name'],r['category_name'],r['rating'],r['rating_count']] for r in data['objects']]),
          ('Распределение категорий',['Категория','Количество объектов','Доля, %'],[[r['name'],r['count'],r['share']] for r in data['categories']]),
          ('Топ-10 объектов',['Название','Количество оценок'],[[r['object_name'],r['rating_count']] for r in data['top']]),
          ('География',['Название','Широта','Долгота','Категория','Средняя оценка','Количество оценок'],[[r['object_name'],r['latitude'],r['longitude'],r['category_name'],r['rating'],r['rating_count']] for r in data['objects']])]
    for title,header,body in rows:
        sheet=wb.create_sheet(title)
        sheet.append(header)
        for row in body: sheet.append(row)
    for sheet in wb:
        sheet.freeze_panes='A2'
        sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:
            cell.font=Font(name='Aptos',size=11,color='FFFFFF',bold=True)
            cell.fill=PatternFill('solid',fgColor='BE3205')
            cell.alignment=Alignment(wrap_text=True,vertical='center')
        sheet.row_dimensions[1].height=30
        for col in sheet.columns:
            letter=get_column_letter(col[0].column)
            max_len=max(len(str(c.value or '')) for c in col)
            sheet.column_dimensions[letter].width=min(max(14,max_len+3),55)
        for row in sheet.iter_rows(min_row=2):
            for cell in row:
                cell.font=Font(name='Aptos',size=10,color='253047')
                cell.alignment=Alignment(vertical='top',wrap_text=True)
    buf=io.BytesIO(); save_literal_workbook(wb,buf); buf.seek(0)
    return buf

@app.get('/api/export/overview.xlsx')
def export_overview(city_id:int|None=None, object_id:int|None=None, date_from:date|None=None, date_to:date|None=None, platform_id:int|None=None, db:DBSession=Depends(get_db), u:User=Depends(current_user)):
    if u.role not in ('tourist_analyst','admin'):
        raise HTTPException(403,'Экспорт вкладки недоступен для этой роли')
    data=compute_dashboard(db,city_id,object_id,date_from,date_to,platform_id)
    city=db.get(City,city_id) if city_id is not None else None
    obj=db.get(TouristObject,object_id) if object_id is not None else None
    platform=db.get(Platform,platform_id) if platform_id is not None else None
    buf=make_excel(data,city.city_name if city else 'Все',obj.object_name if obj else 'Все',platform.platform_name if platform else 'Все')
    return StreamingResponse(buf,media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="lokatsiya-tour-overview.xlsx"','Cache-Control':'no-store'})

# First fully specified tourist-analyst tab, kept independent of legacy overview.
from .dynamics import router as dynamics_router, territory_data, make_dynamics_workbook

@app.get('/api/territory-dynamics')
def territory_dynamics(city_a:int|None=None, city_b:int|None=None, date_from:date=date(2025,1,1), date_to:date=date(2025,12,31),
                       db:DBSession=Depends(get_db), u:User=Depends(current_user)):
    if u.role not in ('tourist_analyst','admin'):raise HTTPException(403,'Недоступно для выбранной роли')
    return territory_data(db,city_a,city_b,date_from,date_to)

@app.get('/api/export/territory-dynamics.xlsx')
def export_territory_dynamics(city_a:int|None=None, city_b:int|None=None, date_from:date=date(2025,1,1), date_to:date=date(2025,12,31),
                              db:DBSession=Depends(get_db), u:User=Depends(current_user)):
    if u.role not in ('tourist_analyst','admin'):raise HTTPException(403,'Недоступно для выбранной роли')
    result=territory_data(db,city_a,city_b,date_from,date_to)
    return StreamingResponse(make_dynamics_workbook(result),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="lokatsiya-tour-dynamics.xlsx"','Cache-Control':'no-store'})


# Second and third tourist-analyst tabs.
from .analyst_pages import objects_topics_data, sentiment_data, workbook

@app.get('/api/objects-topics')
def objects_topics(city_id:int|None=None, category_ids:str='', season:str='Все', date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),db:DBSession=Depends(get_db),_u:User=Depends(current_user)):
    if _u.role not in ('tourist_analyst','admin'): raise HTTPException(403,'Недоступно для роли')
    try:cats=[int(x) for x in category_ids.split(',') if x]
    except ValueError:raise HTTPException(422,'Неверная категория')
    return objects_topics_data(db,city_id,cats,season,date_from,date_to)

@app.get('/api/export/objects-topics.xlsx')
def objects_topics_export(city_id:int|None=None,category_ids:str='',season:str='Все',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),db:DBSession=Depends(get_db),u:User=Depends(current_user)):
    if u.role not in ('tourist_analyst','admin'):raise HTTPException(403,'Недоступно для роли')
    try:cats=[int(x) for x in category_ids.split(',') if x]
    except ValueError:raise HTTPException(422,'Неверная категория')
    return StreamingResponse(workbook('objects',objects_topics_data(db,city_id,cats,season,date_from,date_to)),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="lokatsiya-tour-objects-topics.xlsx"','Cache-Control':'no-store'})

@app.get('/api/problems-perception')
def problems_perception(city_id:int|None=None,object_id:int|None=None,object_ids:str='',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),compare_from:date|None=None,compare_to:date|None=None,topic:str|None=None,characteristic:str|None=None,db:DBSession=Depends(get_db),_u:User=Depends(current_user)):
    if _u.role not in ('tourist_analyst','admin'): raise HTTPException(403,'Недоступно для роли')
    try:ids=[int(x) for x in object_ids.split(',') if x]
    except ValueError:raise HTTPException(422,'Неверный объект')
    return sentiment_data(db,city_id,object_id,ids,date_from,date_to,compare_from,compare_to,topic,characteristic)

@app.get('/api/export/problems-perception.xlsx')
def problems_perception_export(city_id:int|None=None,object_id:int|None=None,object_ids:str='',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),compare_from:date|None=None,compare_to:date|None=None,topic:str|None=None,characteristic:str|None=None,db:DBSession=Depends(get_db),u:User=Depends(current_user)):
    if u.role not in ('tourist_analyst','admin'):raise HTTPException(403,'Недоступно для роли')
    try:ids=[int(x) for x in object_ids.split(',') if x]
    except ValueError:raise HTTPException(422,'Неверный объект')
    return StreamingResponse(workbook('perception',sentiment_data(db,city_id,object_id,ids,date_from,date_to,compare_from,compare_to,topic,characteristic)),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':'attachment; filename="lokatsiya-tour-problems-perception.xlsx"','Cache-Control':'no-store'})

@app.get('/api/analytic-options')
def analytic_options(db:DBSession=Depends(get_db),_u:User=Depends(current_user)):
    return {'categories':[{'id':k,'name':v} for k,v in db.execute(select(Category.category_id,Category.category_name).order_by(Category.category_name))],
            'topics':list(db.scalars(select(ReviewDetail.topic).distinct().order_by(ReviewDetail.topic))),
            'characteristics':list(db.scalars(select(ReviewDetail.characteristic).where(ReviewDetail.characteristic.is_not(None)).distinct().order_by(ReviewDetail.characteristic)))}

# Government role — the same filtered data are used by charts and Excel exports.
from .government import government_data, government_workbook


def government_query(page:str, city_ids:str='',category_ids:str='',object_ids:str='',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),compare_from:date|None=None,compare_to:date|None=None,topic:str|None=None,characteristic:str|None=None,db:DBSession=Depends(get_db),u:User=Depends(current_user)):
    if u.role not in ('government','admin'):raise HTTPException(403,'Недоступно для роли')
    try:
        cities,categories,objects=([int(x) for x in s.split(',') if x] for s in (city_ids,category_ids,object_ids))
    except ValueError:raise HTTPException(422,'Неверный идентификатор фильтра')
    return government_data(db,page,cities,categories,objects,date_from,date_to,compare_from,compare_to,topic,characteristic)


@app.get('/api/government/{page}')
def government_view(data=Depends(government_query)):
    return data


@app.get('/api/export/government/{page}.xlsx')
def government_export(data=Depends(government_query)):
    return StreamingResponse(government_workbook(data),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="lokatsiya-tour-government-{data["page"]}.xlsx"','Cache-Control':'no-store'})

from .investor import investor_data, investor_workbook

def investor_query(page:str,city_a:int|None=None,city_b:int|None=None,category_ids:str='',object_ids:str='',season:str='Все',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),topic:str|None=None,characteristic:str|None=None,db:DBSession=Depends(get_db),u:User=Depends(current_user)):
    if u.role not in ('investor','admin'):raise HTTPException(403,'Недоступно для роли')
    try:cats=[int(x) for x in category_ids.split(',') if x];objects=[int(x) for x in object_ids.split(',') if x]
    except ValueError:raise HTTPException(422,'Неверный фильтр')
    return investor_data(db,page,city_a,city_b,cats,objects,season,date_from,date_to,topic,characteristic)

@app.get('/api/investor/{page}')
def investor_view(data=Depends(investor_query)):
    return data

@app.get('/api/export/investor/{page}.xlsx')
def investor_export(data=Depends(investor_query)):
    return StreamingResponse(investor_workbook(data),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="lokatsiya-tour-investor-{data["page"]}.xlsx"','Cache-Control':'no-store'})

from .researcher import researcher_data, researcher_workbook

def researcher_query(page:str,city_ids:str='',category_ids:str='',object_ids:str='',platform_ids:str='',date_from:date=date(2025,1,1),date_to:date=date(2025,12,31),compare_from:date|None=None,compare_to:date|None=None,topic:str|None=None,characteristic:str|None=None,grain:str='month',db:DBSession=Depends(get_db),u:User=Depends(current_user)):
    if u.role not in ('researcher','admin'):raise HTTPException(403,'Недоступно для роли')
    try:ids=[[int(x) for x in s.split(',') if x] for s in (city_ids,category_ids,object_ids,platform_ids)]
    except ValueError:raise HTTPException(422,'Неверный фильтр')
    return dict(db=db,page=page,city_ids=ids[0],category_ids=ids[1],object_ids=ids[2],platform_ids=ids[3],date_from=date_from,date_to=date_to,compare_from=compare_from,compare_to=compare_to,topic=topic,characteristic=characteristic,grain=grain)

@app.get('/api/researcher/{page}')
def researcher_view(params=Depends(researcher_query)):
    return researcher_data(**params)

@app.get('/api/export/researcher/{page}.xlsx')
def researcher_export(params=Depends(researcher_query)):
    return StreamingResponse(researcher_workbook(researcher_data(**params,raw=True)),media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',headers={'Content-Disposition':f'attachment; filename="lokatsiya-tour-researcher-{params["page"]}.xlsx"','Cache-Control':'no-store'})


@app.get('/api/data-info')
def data_info(db:DBSession=Depends(get_db), _u:User=Depends(current_user)):
    first,last=db.execute(select(func.min(Review.published_at),func.max(Review.published_at))).one()
    return {'objects':db.scalar(select(func.count()).select_from(TouristObject)),
            'ratings':db.scalar(select(func.coalesce(func.sum(ObjectDetail.rating_count),0))),
            'reviews':db.scalar(select(func.count()).select_from(Review)),
            'thematic_records':db.scalar(select(func.count()).select_from(ReviewDetail)),
            'platforms':db.scalar(select(func.count()).select_from(Platform)),
            'categories':db.scalar(select(func.count()).select_from(Category)),
            'date_from':first,'date_to':last,'updated_at': (state.value if (state:=db.get(AdminState,'data_updated_at')) else None)}

from .admin import router as admin_router, ResetRequest, reset_password
app.include_router(admin_router)

@app.post('/api/auth/reset-password')
def password_reset(payload:ResetRequest,db:DBSession=Depends(get_db)):
    return reset_password(db,payload)
