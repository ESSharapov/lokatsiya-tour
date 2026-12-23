import os
import tempfile
from pathlib import Path

fd, path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{path}'

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from app.db import SessionLocal
from app.import_data import import_all, parse_data
from app.main import app
from app.models import Category, City, ObjectDetail, TouristObject


def test_source_and_idempotent_import():
    cities, categories, objects, details, platforms, reviews = parse_data()
    assert tuple(map(len, (cities, categories, objects, details, platforms, reviews))) == (24, 6, 50, 50, 3, 4524)
    assert sum(d.rating_count for d in details) == 223073
    assert import_all()['objects'] == 50
    assert import_all()['objects'] == 50
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(TouristObject)) == 50
        assert db.scalar(select(func.count()).select_from(ObjectDetail)) == 50
        assert db.scalar(select(func.count()).select_from(City)) == 24
        assert db.scalar(select(func.count()).select_from(Category)) == 6


def test_api_authorization_and_output():
    import_all()
    with TestClient(app) as client:
        assert client.get('/api/objects').status_code == 401
        assert client.get('/api/categories').status_code == 401
        r = client.post('/api/auth/register', json={
            'role': 'Аналитик туристической организации', 'email': 'csv@example.com', 'password': 'p'})
        assert r.status_code == 201
        assert client.post('/api/auth/login', json={'email': 'csv@example.com', 'password': 'p'}).status_code == 200
        r = client.get('/api/objects')
        assert r.status_code == 200 and len(r.json()) == 50
        first = r.json()[0]
        assert first['name'] == 'Природный парк «Оленьи ручьи»'
        assert first['city'] == 'Бажуково' and first['rating'] == 4.7 and first['rating_count'] == 149
        assert len(client.get('/api/categories').json()) == 6


def test_api_category_multiselect_and_reset():
    import_all()
    with TestClient(app) as client:
        assert client.post('/api/auth/register', json={
            'role': 'Аналитик туристической организации', 'email': 'filter@example.com', 'password': 'p'}).status_code == 201
        assert client.post('/api/auth/login', json={'email': 'filter@example.com', 'password': 'p'}).status_code == 200
        all_objects = client.get('/api/objects').json()
        categories = client.get('/api/categories').json()
        assert len(categories) == 6 and len(all_objects) == 50
        one_id = categories[0]['id']
        another_id = categories[1]['id']
        single = client.get('/api/objects', params=[('category_id', one_id)]).json()
        expected_single = [o for o in all_objects if o['category_id'] == one_id]
        assert single == expected_single
        multi = client.get('/api/objects', params=[('category_id', one_id), ('category_id', another_id)]).json()
        assert multi == [o for o in all_objects if o['category_id'] in (one_id, another_id)]
        assert len(multi) >= len(single)
        assert client.get('/api/objects', params={'category_id': 999999}).json() == []
        assert client.get('/api/objects', params={'category_id': 'invalid'}).status_code == 422
        assert client.get('/api/objects').json() == all_objects
