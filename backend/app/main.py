from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError, VerificationError
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session as DBSession

from .config import COOKIE_SECURE, SESSION_DAYS
from .roles import ROLE_TABS
from .db import Base, engine, get_db
from .models import Session, User, TouristObject, Category, City, ObjectDetail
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
def tourist_objects(category_id: list[int] | None = Query(default=None), db: DBSession = Depends(get_db), user: User = Depends(get_current_user)):
    query = (select(TouristObject, City, Category, ObjectDetail)
        .join(City, TouristObject.city_id == City.id)
        .join(Category, TouristObject.category_id == Category.id)
        .join(ObjectDetail, ObjectDetail.object_id == TouristObject.id))
    if category_id:
        query = query.where(TouristObject.category_id.in_(category_id))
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
