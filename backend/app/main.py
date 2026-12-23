from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession

from .config import COOKIE_SECURE, SESSION_DAYS
from .roles import ROLE_TABS
from .db import Base, engine, get_db
from .models import Session, User, TouristObject, Category, City, ObjectDetail, Platform, Review
from .schemas import LoginRequest, RegisterRequest, UserResponse

app = FastAPI(title='Локация Тур API', version='0.1.0')
password_hasher = PasswordHasher()
COOKIE_NAME = 'tour_session'

@app.on_event('startup')
def create_tables():
    # MVP bootstrap. Before production, replace with versioned Alembic migrations.
    Base.metadata.create_all(bind=engine)

@app.get('/api/health')
def health():
    return {'status': 'ok'}

def get_current_user(request: Request, db: DBSession = Depends(get_db)) -> User:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        raise HTTPException(status_code=401, detail='Требуется вход')
    token_hash = sha256(token.encode()).hexdigest()
    session = db.scalar(select(Session).where(Session.token_hash == token_hash))
    if not session or session.expires_at < datetime.now(timezone.utc).replace(tzinfo=None):
        raise HTTPException(status_code=401, detail='Сессия истекла')
    user = db.get(User, session.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail='Пользователь не найден')
    return user

def issue_session(response: Response, db: DBSession, user: User) -> None:
    token = secrets.token_urlsafe(32)
    db.add(Session(
        user_id=user.id,
        token_hash=sha256(token.encode()).hexdigest(),
        expires_at=(datetime.now(timezone.utc) + timedelta(days=SESSION_DAYS)).replace(tzinfo=None),
    ))
    db.commit()
    response.set_cookie(
        COOKIE_NAME, token, httponly=True, secure=COOKIE_SECURE,
        samesite='strict', max_age=SESSION_DAYS * 86400, path='/api',
    )

@app.post('/api/auth/register', response_model=UserResponse, status_code=201)
def register(data: RegisterRequest, db: DBSession = Depends(get_db)):
    user = User(email=data.email, password_hash=password_hasher.hash(data.password), role=data.role)
    db.add(user)
    try:
        db.commit()
        db.refresh(user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail='Пользователь с таким email уже существует')
    return user

@app.post('/api/auth/login', response_model=UserResponse)
def login(data: LoginRequest, response: Response, db: DBSession = Depends(get_db)):
    user = db.scalar(select(User).where(User.email == data.email))
    if user is None:
        raise HTTPException(status_code=401, detail='Неверный email или пароль')
    try:
        password_hasher.verify(user.password_hash, data.password)
    except (VerifyMismatchError, VerificationError):
        raise HTTPException(status_code=401, detail='Неверный email или пароль')
    issue_session(response, db, user)
    return user

@app.get('/api/auth/me', response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return user

@app.post('/api/auth/logout', status_code=204)
def logout(request: Request, response: Response, db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    token = request.cookies.get(COOKIE_NAME)
    db_session = db.scalar(select(Session).where(Session.token_hash == sha256(token.encode()).hexdigest()))
    if db_session:
        db.delete(db_session)
        db.commit()
    response.delete_cookie(COOKIE_NAME, path='/api', secure=COOKIE_SECURE, httponly=True, samesite='strict')
    return Response(status_code=204, headers={'Set-Cookie': response.headers['set-cookie']})

@app.get('/api/analytics/overview')
def protected_placeholder(user: User = Depends(get_current_user)):
    return {'message': 'Аналитика будет добавлена в следующей итерации', 'role': user.role}


@app.get('/api/categories')
def categories(db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    return [{'id': c.id, 'name': c.name} for c in db.scalars(select(Category).order_by(Category.id)).all()]

@app.get('/api/objects')
def tourist_objects(category_id: list[int] | None = Query(default=None), city_id: list[int] | None = Query(default=None), object_id: list[int] | None = Query(default=None), db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    query = (select(TouristObject, City, Category, ObjectDetail)
        .join(City, TouristObject.city_id == City.id)
        .join(Category, TouristObject.category_id == Category.id)
        .join(ObjectDetail, ObjectDetail.object_id == TouristObject.id))
    if category_id:
        query = query.where(TouristObject.category_id.in_(category_id))
    if city_id:
        query = query.where(TouristObject.city_id.in_(city_id))
    if object_id:
        query = query.where(TouristObject.id.in_(object_id))
    rows = db.execute(query.order_by(TouristObject.id)).all()
    return [{'id': obj.id, 'name': obj.name, 'city_id': city.id,
             'city': city.name, 'category_id': category.id, 'category': category.name,
             'rating': detail.rating, 'rating_count': detail.rating_count,
             'latitude': obj.latitude, 'longitude': obj.longitude}
            for obj, city, category, detail in rows]


@app.get('/api/navigation')
def navigation(user: User = Depends(get_current_user)):
    """Tabs are determined from the signed-in user, never client-supplied role."""
    tabs = ROLE_TABS.get(user.role)
    if tabs is None:
        raise HTTPException(status_code=403, detail='Роль не поддерживается')
    return {'role': user.role, 'tabs': tabs}


@app.get('/api/cities')
def list_cities(db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    return [{'id': c.id, 'name': c.name} for c in db.scalars(select(City).order_by(City.name)).all()]

@app.get('/api/platforms')
def list_platforms(db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    return [{'id': p.id, 'name': p.name} for p in db.scalars(select(Platform).order_by(Platform.id)).all()]

@app.get('/api/region-boundary')
def region_boundary(user: User = Depends(get_current_user)):
    import ast
    from pathlib import Path
    import csv
    file = Path(__file__).resolve().parents[1] / 'data/sverdlovskaya_oblast.csv'
    with file.open(encoding='utf-8-sig', newline='') as f:
        record = next(csv.DictReader(f, delimiter=';'))
    # Source geometry is [latitude, longitude]. Leaflet accepts the same order.
    rings = ast.literal_eval(record['region_polygon'])
    return {'name': record['region_name'], 'rings': rings}

@app.get('/api/overview/summary')
def overview_summary(
    city_id: list[int] | None = Query(default=None),
    object_id: list[int] | None = Query(default=None),
    platform_id: list[int] | None = Query(default=None),
    date_from: str | None = None,
    date_to: str | None = None,
    db: DBSession = Depends(get_db), user: User = Depends(get_current_user)
):
    from datetime import date
    try:
        start = date.fromisoformat(date_from) if date_from else None
        end = date.fromisoformat(date_to) if date_to else None
    except ValueError:
        raise HTTPException(status_code=422, detail='Неверный формат даты')
    if start and end and start > end:
        raise HTTPException(status_code=422, detail='Начало периода позже окончания')

    # Object count deliberately ignores object, period and platform filters.
    base = select(TouristObject.id)
    if city_id:
        base = base.where(TouristObject.city_id.in_(city_id))
    all_ids = list(db.scalars(base).all())
    count_objects = len(all_ids)
    chosen = set(all_ids) & set(object_id) if object_id else set(all_ids)
    selected_ids = sorted(chosen)

    ratings = 0
    if selected_ids:
        ratings = db.scalar(select(func.sum(ObjectDetail.rating_count)).where(ObjectDetail.object_id.in_(selected_ids))) or 0
    query = select(func.count(Review.review_id))
    if selected_ids:
        query = query.where(Review.object_id.in_(selected_ids))
    else:
        query = query.where(Review.object_id == -1)
    if platform_id:
        query = query.where(Review.platform_id.in_(platform_id))
    if start:
        query = query.where(Review.published_at >= start)
    if end:
        query = query.where(Review.published_at <= end)
    review_count = db.scalar(query) or 0
    # Object ratings come from Yandex Maps snapshots; review period and platform do not affect them.
    # Simple arithmetic mean across selected objects; no weighting by review volume.
    average = (db.scalar(select(func.avg(ObjectDetail.rating)).where(ObjectDetail.object_id.in_(selected_ids)))
               if selected_ids else None)
    return {'object_count': count_objects, 'rating_count': int(ratings),
            'review_count': int(review_count), 'average_rating': round(float(average), 2) if average is not None else None}
