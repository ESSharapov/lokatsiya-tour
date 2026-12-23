import io
import os
import tempfile
from pathlib import Path

# SQLite integration smoke tests against actual supplied CSV.
DB = Path(tempfile.mkdtemp()) / 'tour.db'
os.environ['DATABASE_URL'] = f'sqlite:///{DB}'

from fastapi.testclient import TestClient
from openpyxl import load_workbook
from app.import_data import import_all
from app.main import app

client = TestClient(app)

def test_data_import_and_repeat():
    first = import_all()
    second = import_all()
    assert first['tourist_objects'] == second['tourist_objects'] == 50
    assert first['reviews'] == second['reviews'] == 4524
    assert first['cities'] == 24

def test_auth_roles_and_excel():
    assert client.get('/api/overview').status_code == 401
    r = client.post('/api/auth/register',json={'email':'TEST@EXAMPLE.COM','password':'x','role':'tourist_analyst'})
    assert r.status_code == 201,r.text
    assert client.post('/api/auth/register',json={'email':'test@example.com','password':'z','role':'tourist_analyst'}).status_code == 409
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'bad'}).status_code==401
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
    nav=client.get('/api/navigation').json()
    assert len(nav)==3 and nav[0]['title']=='Динамика и сравнение территорий'
    data=client.get('/api/overview').json()
    assert data['kpi']['objects']==50
    assert data['kpi']['ratings']==223073
    assert data['kpi']['reviews']==4524
    assert round(data['kpi']['avg_rating'],2)==4.88
    assert len(data['top'])==10
    geo=client.get('/api/geojson').json()
    assert geo['type']=='FeatureCollection'
    # object selection does not change overall object count
    obj=client.get('/api/overview?object_id=1').json()
    assert obj['kpi']['objects']==50
    assert len(obj['objects'])==1
    # period and platform only alter reviews, not other KPI
    different=client.get('/api/overview?date_from=2026-01-01&date_to=2026-12-31&platform_id=2').json()
    for key in ('objects','ratings','avg_rating'):
        assert data['kpi'][key]==different['kpi'][key]
    r=client.get('/api/export/overview.xlsx?object_id=1&platform_id=2')
    assert r.status_code==200,r.text
    wb=load_workbook(io.BytesIO(r.content),read_only=True)
    assert wb.sheetnames==['Показатели','Туристические объекты','Распределение категорий','Топ-10 объектов','География']
    assert wb['Туристические объекты'].max_row==2
    assert client.post('/api/auth/logout').status_code==200
    assert client.get('/api/overview').status_code==401


def test_territory_dynamics_and_index_and_export():
    r=client.post('/api/auth/login',json={'email':'test@example.com','password':'x'})
    assert r.status_code==200
    r=client.get('/api/territory-dynamics')
    assert r.status_code==200,r.text
    d=r.json()
    assert d['series'][0]['total_reviews'] > 0
    assert len(d['series'][0]['monthly']) == 12
    assert len(d['series'][0]['seasonality']) == 12
    assert d['comparison']
    # Any custom date interval: one month, partial month, no crash.
    partial=client.get('/api/territory-dynamics?date_from=2025-07-05&date_to=2025-07-17').json()
    assert partial['series'][0]['seasonality'][6]['observed_days']==13
    assert partial['series'][0]['seasonality'][6]['index']==100.0
    assert sum(x['observed_days'] for x in partial['series'][0]['seasonality'])==13
    # Full month weighted by calendar observed days; multi-year index remains defined.
    multi=client.get('/api/territory-dynamics?date_from=2024-06-11&date_to=2026-10-19').json()
    assert len(multi['series'][0]['monthly'])==29
    assert multi['series'][0]['seasonality'][5]['observed_days']>30
    assert client.get('/api/territory-dynamics?date_from=2026-01-03&date_to=2025-01-01').status_code==422
    comparison=client.get('/api/territory-dynamics?city_a=1&city_b=2').json()
    assert len(comparison['series'])==2
    assert comparison['series'][0]['name'] != comparison['series'][1]['name']
    assert client.get('/api/territory-dynamics?city_a=1&city_b=1').status_code==422
    r=client.get('/api/export/territory-dynamics.xlsx?city_a=1&city_b=2')
    assert r.status_code==200,r.text
    wb=load_workbook(io.BytesIO(r.content),read_only=True)
    assert wb.sheetnames==['Параметры','Динамика','Сезонность','Тематики']
    assert wb['Сезонность'].max_row==25
    assert client.post('/api/auth/logout').status_code==200
