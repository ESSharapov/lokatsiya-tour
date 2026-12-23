import os
import tempfile

fd, path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{path}'

from fastapi.testclient import TestClient
from app.main import app
from app.db import engine
from app.models import Base, User
from sqlalchemy import select
from app.db import SessionLocal

ROLE = 'Аналитик туристической организации'

def test_registration_login_logout_and_protection():
    with TestClient(app) as client:
        assert client.get('/api/analytics/overview').status_code == 401
        assert client.post('/api/auth/register', json={
            'role': ROLE, 'email': 'Tester@Example.COM', 'password': 'p'
        }).status_code == 201
        assert client.post('/api/auth/register', json={
            'role': ROLE, 'email': 'tester@example.com', 'password': 'another'
        }).status_code == 409
        assert client.post('/api/auth/register', json={
            'role': ROLE, 'email': 'bad', 'password': 'x'
        }).status_code == 422
        assert client.post('/api/auth/register', json={
            'role': ROLE, 'email': 'another@example.com', 'password': ''
        }).status_code == 422
        assert client.post('/api/auth/register', json={
            'role': 'Инвестор или девелопер', 'email': 'other@example.com', 'password': 'p'
        }).status_code == 422
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.email == 'tester@example.com'))
            assert user.password_hash != 'p' and user.password_hash.startswith('$argon2id$')
        assert client.post('/api/auth/login', json={
            'email': 'tester@example.com', 'password': 'wrong'
        }).status_code == 401
        r = client.post('/api/auth/login', json={
            'email': 'Tester@Example.Com', 'password': 'p'
        })
        assert r.status_code == 200
        assert r.json()['role'] == ROLE
        assert client.get('/api/auth/me').status_code == 200
        assert client.get('/api/analytics/overview').status_code == 200
        assert client.post('/api/auth/logout').status_code == 204
        assert client.get('/api/auth/me').status_code == 401
