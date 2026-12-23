"""Administrative API. Analytics data backups never include credentials or sessions."""
import csv, io, json, os, re, secrets, math, hashlib
from datetime import datetime, date, timedelta
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy import select, func, delete, text
from sqlalchemy.exc import SQLAlchemyError
from .main import current_user, get_db, PH, ROLE_NAMES
from .db import SessionLocal
from .models import User, Session, UserBlock, PasswordReset, AdminEvent, AdminState, DataBackup, City, Category, Platform, TouristObject, ObjectDetail, Review, ReviewDetail

ADMIN_TABS=[('admin_overview','Обзор системы','layout-grid'),('admin_data','Управление данными','scan'),('admin_users','Управление пользователями','users'),('admin_log','Журнал операций','history'),('admin_backup','Резервное копирование','database'),('admin_preview','Пользовательские представления','monitor')]

def lock(db):
    if db.bind.dialect.name=='postgresql': db.execute(text('SELECT pg_advisory_xact_lock(16052026)'))

def bootstrap_admin():
    email=os.getenv('ADMIN_EMAIL','').strip().lower(); password=os.getenv('ADMIN_PASSWORD','')
    if not email and not password: return
    with SessionLocal.begin() as db:
        lock(db)
        if db.scalar(select(User.id).where(User.role=='admin')): return
        if not re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+',email) or len(password)<12:
            raise RuntimeError('ADMIN_EMAIL и ADMIN_PASSWORD (не менее 12 символов) обязательны для создания администратора')
        if db.scalar(select(User.id).where(func.lower(User.email)==email)):
            raise RuntimeError('ADMIN_EMAIL уже принадлежит обычному пользователю; выберите другой адрес')
        db.add(User(email=email,password_hash=PH.hash(password),role='admin'))
        db.add(AdminEvent(actor=email,action='Создание администратора',status='Успешно',detail='Первичная настройка'))

def admin_user(u=Depends(current_user)):
    if u.role!='admin': raise HTTPException(403,'Требуются права администратора')
    return u

router=APIRouter(prefix='/api/admin',dependencies=[Depends(admin_user)])

def event(db,u,action,detail='',status='Успешно'):
    db.add(AdminEvent(actor=u.email,action=action,status=status,detail=detail))

def failed(db,u,action,ex):
    db.rollback(); event(db,u,action,str(ex)[:1000],'Ошибка'); db.commit()
    raise HTTPException(422,str(ex)[:1000])

# Mapping includes only fields actually stored in the analytical schema.
SPECS={
 'cities.csv':(City,{'city_id':'city_id','city_name':'city_name'}),
 'object_category.csv':(Category,{'category_id':'category_id','category_name':'category_name'}),
 'platforms.csv':(Platform,{'platform_id':'platform_id','platform_name':'platform_name'}),
 'objects.csv':(TouristObject,{k:k for k in ('object_id','object_name','city_id','category_id','address','latitude','longitude')}),
 'object_detail.csv':(ObjectDetail,{k:k for k in ('object_id','rating','rating_count')}),
 'reviews.csv':(Review,{'object_id':'object_id','review_id':'review_id','platform_id':'platform_id','review_rating':'rating','datetime':'published_at','review_text':'text','semantic_type':'sentiment'}),
 'review_detail.csv':(ReviewDetail,{k:k for k in ('review_detail_id','object_id','review_id','topic','characteristic','aspect_sentiment')})}

def key(cls,row):
    return tuple(row[c.name] for c in cls.__table__.primary_key.columns)

def snapshot(db):
    return {name:[{c.name:getattr(o,c.name) for c in cls.__table__.columns} for o in db.scalars(select(cls))] for name,(cls,_) in SPECS.items()}

def encode(data): return json.dumps(data,ensure_ascii=False,default=str,allow_nan=False)

def parse(name,raw):
    cls,mapping=SPECS[name]; out=[]; seen=set()
    reader=csv.DictReader(io.StringIO(raw.decode('utf-8-sig')),delimiter=';')
    if not set(mapping)<=set(reader.fieldnames or []): raise ValueError(f'{name}: отсутствуют столбцы {", ".join(sorted(set(mapping)-set(reader.fieldnames or [])))}')
    for i,r in enumerate(reader,2):
        vals={}
        try:
            for source,target in mapping.items():
                c=cls.__table__.columns[target]; value=r[source]
                if value is None: raise ValueError('неполная строка')
                if not value.strip() and c.nullable: v=None
                elif c.type.python_type is int: v=int(value)
                elif c.type.python_type is float:
                    v=float(value.replace(',','.'))
                    if not math.isfinite(v): raise ValueError('нечисловое значение')
                elif c.type.python_type is date: v=datetime.strptime(value.strip(),'%d.%m.%Y').date()
                else:
                    v=value
                    if not v.strip() and not c.nullable: raise ValueError('пустое обязательное значение')
                    if getattr(c.type,'length',None) and len(v)>c.type.length: raise ValueError('слишком длинное значение')
                vals[target]=v
            k=key(cls,vals)
            if k in seen: raise ValueError('дубликат ключа')
            seen.add(k);out.append(vals)
        except (ValueError,TypeError) as e: raise ValueError(f'{name}, строка {i}: {e}') from e
    if not out: raise ValueError(f'{name}: нет записей')
    return out

def validate(data):
    ids={n:{key(SPECS[n][0],r) for r in rows} for n,rows in data.items()}
    for r in data['objects.csv']:
        if (r['city_id'],) not in ids['cities.csv'] or (r['category_id'],) not in ids['object_category.csv']: raise ValueError('Объект с отсутствующим городом или категорией')
        if not -90<=r['latitude']<=90 or not -180<=r['longitude']<=180: raise ValueError('Некорректные координаты')
        if (r['object_id'],) not in ids['object_detail.csv']: raise ValueError('Для объекта отсутствуют показатели оценок')
    for r in data['object_detail.csv']:
        if (r['object_id'],) not in ids['objects.csv'] or not 0<=r['rating']<=5 or r['rating_count']<0: raise ValueError('Некорректная детализация объекта')
    for r in data['reviews.csv']:
        if (r['object_id'],) not in ids['objects.csv'] or (r['platform_id'],) not in ids['platforms.csv']: raise ValueError('Отзыв с отсутствующим объектом или платформой')
        if r['rating'] is not None and not 0<=r['rating']<=5: raise ValueError('Некорректная оценка отзыва')
    for r in data['review_detail.csv']:
        if (r['object_id'],r['review_id']) not in ids['reviews.csv']: raise ValueError('Тематическая запись без соответствующего отзыва')

def merge(db,uploads):
    data=snapshot(db); result=[]
    for name,rows in uploads.items():
        cls=SPECS[name][0]; old={key(cls,r):r for r in data[name]}; added=updated=unchanged=0
        for r in rows:
            k=key(cls,r)
            if k not in old: added+=1
            elif old[k]!=r: updated+=1
            else: unchanged+=1
            old[k]=r
        data[name]=list(old.values());result.append(dict(name=name,added=added,updated=updated,unchanged=unchanged))
    validate(data);return result

def stamp(db):
    state=db.get(AdminState,'data_updated_at'); v=datetime.utcnow().isoformat()+'Z'
    if state: state.value=v
    else: db.add(AdminState(key='data_updated_at',value=v))

def counts(db): return [{'name':n,'count':db.scalar(select(func.count()).select_from(cls))} for n,(cls,_) in SPECS.items()]

def log_rows(db):
    return [dict(id=e.id,created_at=e.created_at.isoformat()+'Z',actor=e.actor,action=e.action,status=e.status,detail=e.detail) for e in db.scalars(select(AdminEvent).order_by(AdminEvent.id.desc()).limit(500))]

@router.get('/overview')
def overview(db=Depends(get_db)):
    state=db.get(AdminState,'data_updated_at')
    return dict(version='27.0-rc',database=db.bind.dialect.name,counts=counts(db),users=[dict(role=r,count=n) for r,n in db.execute(select(User.role,func.count()).group_by(User.role))],updated_at=state.value if state else None,events=log_rows(db)[:10])

@router.get('/data')
def data(db=Depends(get_db)): return counts(db)

@router.post('/data/import')
def import_csv(files:list[UploadFile]=File(...), apply:bool=False, db=Depends(get_db),u=Depends(admin_user)):
    action='Импорт CSV' if apply else 'Проверка CSV'
    try:
        if len(files)>len(SPECS): raise ValueError('Слишком много файлов')
        uploads={}
        for f in files:
            name=f.filename
            if name not in SPECS or name in uploads: raise ValueError(f'Недопустимый или повторный файл: {name}')
            raw=f.file.read(25*1024*1024+1)
            if len(raw)>25*1024*1024: raise ValueError('Лимит файла: 25 МБ')
            uploads[name]=parse(name,raw)
        if not uploads: raise ValueError('Выберите файлы')
        lock(db); result=merge(db,uploads)
        if apply:
            for name,(cls,_) in SPECS.items():
                for r in uploads.get(name,[]): db.merge(cls(**r))
                db.flush()
            stamp(db)
        event(db,u,action,encode(result));db.commit();return result
    except (ValueError,UnicodeError,SQLAlchemyError) as ex: failed(db,u,action,ex if not isinstance(ex,SQLAlchemyError) else ValueError('Ошибка базы данных; изменения отменены'))

@router.get('/data/export/{name}')
def export_csv(name:str, db=Depends(get_db)):
    if name not in SPECS: raise HTTPException(404,'Набор не найден')
    cls,mapping=SPECS[name]; buf=io.StringIO();w=csv.DictWriter(buf,fieldnames=list(mapping),delimiter=';');w.writeheader()
    for o in db.scalars(select(cls)):
        row={k:getattr(o,v) for k,v in mapping.items()};row={k:v.strftime('%d.%m.%Y') if isinstance(v,date) else v for k,v in row.items()};w.writerow(row)
    return Response(buf.getvalue().encode('utf-8-sig'),media_type='text/csv',headers={'Content-Disposition':f'attachment; filename="{name}"','Cache-Control':'no-store'})

@router.get('/users')
def users(db=Depends(get_db)):
    blocked=set(db.scalars(select(UserBlock.user_id)))
    return [dict(id=u.id,email=u.email,role=u.role,blocked=u.id in blocked) for u in db.scalars(select(User).order_by(User.email))]

class UserChange(BaseModel):
    role:str|None=None
    blocked:bool|None=None
    reset_password:bool=False

@router.post('/users/{uid}')
def change_user(uid:int, p:UserChange, db=Depends(get_db),u=Depends(admin_user)):
    lock(db); target=db.get(User,uid)
    if not target: raise HTTPException(404,'Пользователь не найден')
    if target.role=='admin': raise HTTPException(403,'Изменение администратора здесь запрещено')
    if p.role is not None and p.role not in ROLE_NAMES: raise HTTPException(422,'Недопустимая роль')
    if p.role is None and p.blocked is None and not p.reset_password: raise HTTPException(422,'Не указано действие')
    temp=None; changes=[]
    if p.role is not None: target.role=p.role;changes.append('роль: '+p.role)
    if p.blocked is not None:
        block=db.get(UserBlock,uid)
        if p.blocked and not block: db.add(UserBlock(user_id=uid))
        if not p.blocked and block: db.delete(block)
        changes.append('блокировка' if p.blocked else 'разблокировка')
    if p.reset_password:
        temp=secrets.token_urlsafe(32)
        digest=hashlib.sha256(temp.encode()).hexdigest()
        target.password_hash=PH.hash(secrets.token_urlsafe(48))
        old=db.get(PasswordReset,uid)
        expires=datetime.utcnow()+timedelta(hours=1)
        if old: old.token_hash=digest;old.expires_at=expires
        else: db.add(PasswordReset(user_id=uid,token_hash=digest,expires_at=expires))
        changes.append('выдача одноразового кода сброса пароля')
    db.execute(delete(Session).where(Session.user_id==uid));event(db,u,'Изменение пользователя',target.email+': '+', '.join(changes));db.commit()
    return Response(encode({'reset_token':temp}),media_type='application/json',headers={'Cache-Control':'no-store'})

@router.get('/log')
def logs(db=Depends(get_db)): return log_rows(db)

def backup(db,u):
    b=DataBackup(actor=u.email,payload=encode(snapshot(db)));db.add(b);db.flush();return b

@router.get('/backups')
def backups(db=Depends(get_db)):
    return [dict(id=i,created_at=t.isoformat()+'Z',actor=a) for i,t,a in db.execute(select(DataBackup.id,DataBackup.created_at,DataBackup.actor).order_by(DataBackup.id.desc()))]

@router.post('/backups')
def create_backup(db=Depends(get_db),u=Depends(admin_user)):
    lock(db);b=backup(db,u);event(db,u,'Резервное копирование',f'Копия №{b.id}');db.commit();return {'id':b.id}

@router.get('/backups/{bid}/download')
def download_backup(bid:int,db=Depends(get_db)):
    b=db.get(DataBackup,bid)
    if not b: raise HTTPException(404,'Копия не найдена')
    return Response(b.payload,media_type='application/json',headers={'Content-Disposition':f'attachment; filename="tour-data-{bid}.json"','Cache-Control':'no-store'})

class Restore(BaseModel):
    confirmation:str

@router.post('/backups/{bid}/restore')
def restore(bid:int,p:Restore,db=Depends(get_db),u=Depends(admin_user)):
    if p.confirmation!='ВОССТАНОВИТЬ': raise HTTPException(422,'Подтвердите восстановление')
    lock(db);b=db.get(DataBackup,bid)
    if not b: raise HTTPException(404,'Копия не найдена')
    try:
        data=json.loads(b.payload)
        for r in data['reviews.csv']:
            if r['published_at']: r['published_at']=date.fromisoformat(r['published_at'])
        validate(data);before=backup(db,u)
        for cls,_ in reversed(list(SPECS.values())): db.execute(delete(cls))
        for name,(cls,_) in SPECS.items():
            db.add_all(cls(**r) for r in data[name]);db.flush()
        stamp(db);event(db,u,'Восстановление данных',f'Копия №{bid}; предварительная копия №{before.id}');db.commit();return {'ok':True,'previous_backup':before.id}
    except (ValueError,SQLAlchemyError) as ex: failed(db,u,'Восстановление данных',ValueError('Восстановление отменено; база не изменена'))

class ResetRequest(BaseModel):
    email:str
    token:str
    password:str

def reset_password(db,p:ResetRequest):
    if len(p.password)<12 or len(p.password)>1024:
        raise HTTPException(422,'Новый пароль должен содержать от 12 до 1024 символов')
    lock(db)
    target=db.scalar(select(User).where(func.lower(User.email)==p.email.strip().lower()))
    reset=db.get(PasswordReset,target.id) if target else None
    digest=hashlib.sha256(p.token.encode()).hexdigest()
    if not target or target.role=='admin' or db.get(UserBlock,target.id) or not reset or reset.expires_at<=datetime.utcnow() or not secrets.compare_digest(reset.token_hash,digest):
        raise HTTPException(400,'Недействительный или просроченный код восстановления')
    target.password_hash=PH.hash(p.password)
    db.delete(reset)
    db.execute(delete(Session).where(Session.user_id==target.id))
    event(db,target,'Восстановление пароля','Одноразовый код использован')
    db.commit()
    return {'ok':True}
