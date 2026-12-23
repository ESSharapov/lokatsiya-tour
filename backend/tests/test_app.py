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
    assert len(nav)==3 and [x['title'] for x in nav]==['Объекты и темы интереса','Динамика и сравнение территорий','Проблемы и восприятие']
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
    assert wb.sheetnames==['Параметры','Сезонность','Тематики']
    assert wb['Сезонность'].max_row==25
    assert client.post('/api/auth/logout').status_code==200

def test_objects_topics_data_export():
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
    r=client.get('/api/objects-topics?season=Лето&date_from=2025-01-01&date_to=2025-12-31')
    assert r.status_code==200,r.text
    d=r.json()
    assert len(d['objects'])==50
    assert len(d['rank_ratings'])==10
    assert len(d['heatmap'])==50
    assert all(len(x['seasons'])==4 for x in d['heatmap'])
    assert d['total_reviews']<=1692
    for t in d['topics']:
        assert 0<=t['reviews']<=d['total_reviews']
        assert 0<=t['percent']<=100
    without_season=client.get('/api/objects-topics?date_from=2025-01-01&date_to=2025-12-31').json()
    # Full-period season matrix is not affected by chosen season.
    assert d['heatmap'][0]['seasons']==without_season['heatmap'][0]['seasons'] if d['heatmap'][0]['object_id']==without_season['heatmap'][0]['object_id'] else True
    assert sorted(x['rating_count'] for x in d['objects'])==sorted(x['rating_count'] for x in without_season['objects'])
    assert client.get('/api/objects-topics?season=Несуществующий').status_code==422
    r=client.get('/api/export/objects-topics.xlsx?city_id=5')
    assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True)
    assert w.sheetnames==['Параметры','Объекты','Рейтинг','Тематики','Сезонность','География']
    assert client.get('/api/analytic-options').json()['topics']


def test_problems_perception_export():
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
    a=client.get('/api/problems-perception').json()
    k=a['a']['kpi']
    assert k['reviews']==1692
    assert k['positive']+k['negative']+k['neutral']+k['mixed']==k['reviews']
    assert 0<=k['negative_percent']<=100
    assert a['a']['aspects']
    assert a['a']['problems_infrastructure']
    assert a['a']['matrix_territories']
    assert a['a']['objects']
    assert all(x['negative']<=x['reviews'] for x in a['a']['objects'])
    filtered=client.get('/api/problems-perception?topic=Транспортная доступность').json()
    assert filtered['a']['kpi']==k   # Topic filter affects aspects, not whole-review polarity.
    b=client.get('/api/problems-perception?compare_from=2024-01-01&compare_to=2024-12-31').json()
    assert b['b'] is not None
    assert b['comparison']
    assert client.get('/api/problems-perception?compare_from=2024-01-01').status_code==422
    r=client.get('/api/export/problems-perception.xlsx?compare_from=2024-01-01&compare_to=2024-12-31')
    assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True)
    assert w.sheetnames==['Параметры','Показатели','Тональность','Проблемы','Матрица','Объекты','Сравнение периодов']
    client.post('/api/auth/logout')

def test_interest_positive_matrix_is_unfiltered_all_time_and_exported():
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
    original=client.get('/api/problems-perception').json()['interest_positive_matrix']
    assert len(original)==50
    assert sum(o['rating_count'] for o in original)==223073
    assert sum(o['reviews'] for o in original)==4524
    assert all(o['positive_percent'] is None or 0<=o['positive_percent']<=100 for o in original)
    changed=client.get('/api/problems-perception?city_id=1&date_from=2024-01-05&date_to=2024-01-06&topic=Транспортная доступность&characteristic=Парковка').json()
    assert changed['interest_positive_matrix']==original
    r=client.get('/api/export/problems-perception.xlsx?city_id=1&date_from=2024-01-05&date_to=2024-01-06')
    assert r.status_code==200,r.text
    wb=load_workbook(io.BytesIO(r.content),read_only=True)
    ws=wb['Матрица']
    assert ws.max_row==51
    assert list(next(ws.values))==['Объект','Территория','Оценок за всё время','Отзывов в выборке','Положительных отзывов','Доля позитива, %','Сектор']
    assert set(row[6] for row in list(ws.values)[1:]) <= {'Особые','Известные','Скромные','Малозаметные','Нет отзывов'}
    assert client.post('/api/auth/logout').status_code==200
