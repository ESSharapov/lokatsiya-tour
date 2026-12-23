import os
import tempfile
fd, path = tempfile.mkstemp(suffix='.db')
os.close(fd)
os.environ['DATABASE_URL'] = f'sqlite:///{path}'

from fastapi.testclient import TestClient
from app.import_data import import_all
from app.main import app


def test_analytics_filters_and_polygon():
    report = import_all()
    assert report['reviews'] == 4524
    with TestClient(app) as client:
        for url in ['/api/overview/summary','/api/region-boundary','/api/cities','/api/platforms']:
            assert client.get(url).status_code == 401
        assert client.post('/api/auth/register',json={'role':'Аналитик туристической организации','email':'overview@example.com','password':'p'}).status_code == 201
        assert client.post('/api/auth/login',json={'email':'overview@example.com','password':'p'}).status_code == 200
        base = client.get('/api/overview/summary').json()
        assert base['object_count'] == 50
        assert base['rating_count'] == 223073
        assert base['review_count'] == 4524
        assert round(base['average_rating'],2) == 4.88
        assert len(client.get('/api/platforms').json()) == 3
        assert len(client.get('/api/cities').json()) == 24
        boundary = client.get('/api/region-boundary').json()
        assert boundary['name'] == 'Свердловская область'
        assert len(boundary['rings']) >= 1
        only_object = client.get('/api/overview/summary',params={'object_id':1}).json()
        assert only_object['object_count'] == 50
        assert only_object['rating_count'] == 149
        assert only_object['review_count'] == 100
        assert only_object['average_rating'] == 4.7
        only_platform = client.get('/api/overview/summary',params={'platform_id':2}).json()
        assert only_platform['object_count'] == 50
        assert only_platform['rating_count'] == 223073
        assert only_platform['review_count'] < 4524
        assert only_platform['average_rating'] == base['average_rating']
        only_period = client.get('/api/overview/summary',params={'date_from':'2026-01-01','date_to':'2026-11-29'}).json()
        assert only_period['object_count'] == 50
        assert only_period['rating_count'] == 223073
        assert only_period['review_count'] < 4524
        assert only_period['average_rating'] == base['average_rating']
        assert client.get('/api/overview/summary',params={'date_from':'2026-12-01','date_to':'2026-01-01'}).status_code == 422
        objs = client.get('/api/objects').json()
        city = objs[0]['city_id']
        city_result = client.get('/api/overview/summary',params={'city_id':city}).json()
        expected = [o for o in objs if o['city_id']==city]
        assert city_result['object_count'] == len(expected)
        assert city_result['rating_count'] == sum(o['rating_count'] for o in expected)
