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
    assert len(nav)==4 and nav[0]['title']=='Обзор области'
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
