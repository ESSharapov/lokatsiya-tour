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


def test_government_role_territorial_geography_and_exports():
    assert client.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
    assert client.get('/api/government/interest-geography').status_code==403
    assert client.get('/api/export/government/interest-geography.xlsx').status_code==403
    client.post('/api/auth/logout')
    assert client.post('/api/auth/register',json={'email':'government@example.com','password':'x','role':'government'}).status_code==201
    assert client.post('/api/auth/login',json={'email':'government@example.com','password':'x'}).status_code==200
    assert [r['id'] for r in client.get('/api/navigation').json()]==['interest_geography','priorities','sentiment_seasons']
    r=client.get('/api/government/interest-geography');assert r.status_code==200,r.text
    a=r.json()['a'];cities=a['cities']
    assert len(cities)==23
    assert sum(c['objects'] for c in cities)==50
    assert sum(c['ratings'] for c in cities)==223073
    assert sum(c['reviews'] for c in cities)==a['kpi']['reviews']==1692
    assert abs(sum(c['rating_share'] for c in cities)-100)<.13
    assert all(sum(m['count'] or 0 for m in c['monthly'])==c['reviews'] for c in cities)
    selected=cities[:2];ids=','.join(str(c['id']) for c in selected)
    q=client.get('/api/government/interest-geography?city_ids='+ids).json()['a']['cities']
    assert {c['id'] for c in q}=={c['id'] for c in selected}
    assert abs(sum(c['rating_share'] for c in q)-100)<.02
    filtered=client.get('/api/government/interest-geography?category_ids=1').json()['a']
    assert 0<sum(c['objects'] for c in filtered['cities'])<50
    partial=client.get('/api/government/interest-geography?city_ids='+ids+'&date_from=2025-07-05&date_to=2025-07-17').json()['a']['cities']
    assert [c['ratings'] for c in partial]==[c['ratings'] for c in q]
    assert all(c['monthly'][0]['observed_days']==13 for c in partial)
    assert client.get('/api/government/interest-geography?city_ids=999999').status_code==422
    assert client.get('/api/government/interest-geography?date_from=2026-01-01&date_to=2025-12-31').status_code==422
    assert client.get('/api/government/unknown').status_code==404
    r=client.get('/api/export/government/interest-geography.xlsx?city_ids='+ids);assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True)
    assert w.sheetnames==['Параметры','Территории','География','Динамика','Концентрация']
    assert w['Территории'].max_row==3
    assert w['Динамика'].max_row==25
    client.post('/api/auth/logout')


def test_government_problems_matrix_filters_and_excel():
    assert client.post('/api/auth/login',json={'email':'government@example.com','password':'x'}).status_code==200
    r=client.get('/api/government/priorities');assert r.status_code==200,r.text
    data=r.json();a=data['a'];matrix=data['matrix']
    assert len(matrix)==23 and sum(x['rating_count'] for x in matrix)==223073
    assert sum(x['reviews'] for x in matrix)==4524
    assert all(x['sector'] in ('Особые','Известные','Скромные','Малозаметные','Нет отзывов') for x in matrix)
    assert a['problems'] and a['aspects'] and a['priority_rows'] and a['problem_heatmap']
    assert all(c['problem_reviews']<=c['reviews'] for c in a['cities'])
    # Distinct review/characteristic/negative counts agree across the heatmap, ranking and priority table.
    for i,p in enumerate(a['problems']):
        assert p['reviews']==sum(r['values'][i] or 0 for r in a['problem_heatmap'])
        assert p['reviews']==sum(r['reviews'] for r in a['priority_rows'] if r['name']==p['name'])
    for p in a['priority_rows']:
        assert p['reviews']==p['negative']<=p['total']
        assert p['negative_percent']==round(100*p['negative']/p['total'],2)
    city=a['cities'][0];query=f'?city_ids={city["id"]}&topic=Транспортная доступность'
    r=client.get('/api/government/priorities'+query);assert r.status_code==200,r.text
    filtered=r.json()
    assert filtered['matrix']==matrix
    assert len(filtered['a']['cities'])==1
    assert filtered['a']['kpi']['reviews']==city['reviews']
    assert all(p['city_id']==city['id'] for p in filtered['a']['priority_rows'])
    # An object filter is a true intersection, and the global matrix is unchanged.
    r=client.get('/api/government/priorities?object_ids=1');assert r.status_code==200,r.text
    assert sum(c['objects'] for c in r.json()['a']['cities'])==1
    assert r.json()['matrix']==matrix
    r=client.get('/api/export/government/priorities.xlsx'+query);assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True)
    assert w.sheetnames==['Параметры','География проблем','Проблемы','Матрица','Территории и проблемы','Сильные и слабые стороны','Приоритеты']
    assert w['Матрица'].max_row==24
    assert w['География проблем'].max_row==2
    client.post('/api/auth/logout')


def test_government_seasonality_and_comparison():
    assert client.post('/api/auth/login',json={'email':'government@example.com','password':'x'}).status_code==200
    query='?compare_from=2024-01-01&compare_to=2024-12-31'
    r=client.get('/api/government/sentiment-seasons'+query);assert r.status_code==200,r.text
    d=r.json();a,b=d['a'],d['b']
    assert b and d['comparison']
    assert len(a['month_sentiment'])==12 and len(a['seasonality'])==12
    assert sum(m['reviews'] for m in a['month_sentiment'])==a['kpi']['reviews']==1692
    for m in a['month_sentiment']:
        if m['reviews']:
            assert abs(sum(m[k+'_percent'] for k in ('positive','neutral','negative','mixed'))-100)<.03
    assert all(len(c['seasons'])==4 and sum(s['count'] or 0 for s in c['seasons'])==c['reviews'] for c in a['cities'])
    for p in a['seasonal_problems']:
        assert sum(v or 0 for v in p['values'])==next(r['reviews'] for r in a['problems'] if r['name']==p['name'])
    for row in d['comparison']:
        if row['delta_pp'] is not None:
            xa=next(x for x in a['aspects'] if x['name']==row['name']); xb=next(x for x in b['aspects'] if x['name']==row['name'])
            assert row['delta_pp']==round(100*(xb['negative']/xb['total']-xa['negative']/xa['total']),2)
    # Same calculation as the analyst endpoint for a matching selection.
    # The government role may no longer directly call the tourist-analyst endpoint.
    assert client.get('/api/problems-perception'+query).status_code==403
    with TestClient(app) as analyst:
        assert analyst.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
        other=analyst.get('/api/problems-perception'+query).json()
    assert d['comparison']==other['comparison']
    assert a['kpi']['reviews']==other['a']['kpi']['reviews']
    partial=client.get('/api/government/sentiment-seasons?date_from=2025-07-05&date_to=2025-07-17').json()['a']
    assert partial['seasonality'][6]['observed_days']==13
    assert partial['seasonality'][6]['index']==100.0
    assert sum(x['observed_days'] for x in partial['seasonality'])==13
    assert all(c['seasons'][0]['count'] is None for c in partial['cities'])
    assert client.get('/api/government/sentiment-seasons?compare_from=2024-01-01').status_code==422
    empty=client.get('/api/government/sentiment-seasons?date_from=1990-01-01&date_to=1990-12-31').json()['a']
    assert empty['kpi']['reviews']==0 and all(r['index'] is None for r in empty['seasonality'])
    r=client.get('/api/export/government/sentiment-seasons.xlsx'+query);assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True)
    assert w.sheetnames==['Параметры','Динамика тональности','Сезонность','Территории и сезоны','Проблемы и сезоны','Сравнение восприятия','Изменение проблем']
    assert w['Сезонность'].max_row==13
    assert w['Территории и сезоны'].max_row==93
    assert w['Сравнение восприятия'].max_row==9
    assert w['Изменение проблем'].max_row==len(d['comparison'])+1
    client.post('/api/auth/logout')


def test_investor_trends_and_permissions():
    assert client.post('/api/auth/login',json={'email':'government@example.com','password':'x'}).status_code==200
    assert client.get('/api/investor/location-trends').status_code==403
    assert 'Нижняя Синячиха' not in ' '.join(client.get('/api/government/interest-geography').json()['notes'])
    client.post('/api/auth/logout')
    assert client.post('/api/auth/register',json={'email':'investor@example.com','password':'x','role':'investor'}).status_code==201
    assert client.post('/api/auth/login',json={'email':'investor@example.com','password':'x'}).status_code==200
    assert [r['id'] for r in client.get('/api/navigation').json()]==['location_trends','object_seasons','potential']
    r=client.get('/api/investor/location-trends?city_b=1');assert r.status_code==200,r.text
    d=r.json();a,b=d['series'];assert len(a['objects'])==50 and a['ratings']==223073 and a['reviews']==1692
    assert sum(m['count'] or 0 for m in a['monthly'])==a['reviews'];assert all(o['city_id']==1 for o in b['objects'])
    assert all(t['count']<=a['reviews'] for t in a['themes'])
    assert client.get('/api/investor/location-trends?city_a=1&city_b=1').status_code==422
    assert client.get('/api/investor/location-trends?category_ids=9999').status_code==422
    r=client.get('/api/export/investor/location-trends.xlsx?city_b=1');assert r.status_code==200,r.text
    assert load_workbook(io.BytesIO(r.content),read_only=True).sheetnames==['Параметры','Сравнение территорий','Динамика','География','Тематики']
    client.post('/api/auth/logout')


def test_investor_seasonality_and_matrix():
    assert client.post('/api/auth/login',json={'email':'investor@example.com','password':'x'}).status_code==200
    r=client.get('/api/investor/object-seasons');assert r.status_code==200,r.text
    d=r.json();assert d['full_year'] and len(d['objects'])==50 and d['matrix']
    assert sum(r['reviews'] for r in d['objects'])==1692
    assert sum(r['ratings'] for r in d['categories'])==223073
    assert all(r['cv']>=0 and r['sector'] in ('Устойчивые','Сезонные лидеры','Нишевые','Нестабильные') for r in d['matrix'])
    assert all(sum(s['count'] or 0 for s in r['seasons'])==r['all_reviews'] for r in d['objects'])
    winter=client.get('/api/investor/object-seasons?season=Зима').json();assert winter['matrix']==d['matrix'] and winter['seasonality']==d['seasonality']
    assert sum(r['reviews'] for r in winter['objects'])<1692
    short=client.get('/api/investor/object-seasons?date_from=2025-07-01&date_to=2025-07-31').json();assert not short['full_year'] and not short['matrix']
    assert short['seasonality'][6]['index']==100
    r=client.get('/api/export/investor/object-seasons.xlsx');assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True);assert w['Матрица сезонности'].max_row==len(d['matrix'])+1
    assert w['Объекты и сезоны'].max_row==201
    client.post('/api/auth/logout')


def test_investor_potential_and_export():
    assert client.post('/api/auth/login',json={'email':'investor@example.com','password':'x'}).status_code==200
    r=client.get('/api/investor/potential');assert r.status_code==200,r.text
    d=r.json();assert len(d['matrix'])==50 and d['aspects'] and d['heatmap']
    assert sum(r['rating_count'] for r in d['matrix'])==223073
    for a in d['aspects']:
        assert a['frequency']<=a['total'] and a['negative_percent']==round(100*a['negative']/a['total'],2)
        if a['negative']:
            i=d['heat_columns'].index(a['name']);assert sum(r['values'][i] for r in d['heatmap'])==a['negative']
    r=client.get('/api/investor/potential?object_ids=1&topic=Транспортная доступность');assert r.status_code==200,r.text
    f=r.json();assert len(f['objects'])==1 and f['matrix']==d['matrix']
    r=client.get('/api/export/investor/potential.xlsx');assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True);assert w['Матрица интереса'].max_row==51 and w['Характеристики'].max_row==len(d['aspects'])+1
    client.post('/api/auth/logout')


def test_researcher_structure_and_platforms():
    assert client.post('/api/auth/login',json={'email':'investor@example.com','password':'x'}).status_code==200
    assert client.get('/api/researcher/interest-structure').status_code==403
    client.post('/api/auth/logout')
    assert client.post('/api/auth/register',json={'email':'researcher@example.com','password':'x','role':'researcher'}).status_code==201
    assert client.post('/api/auth/login',json={'email':'researcher@example.com','password':'x'}).status_code==200
    assert [r['id'] for r in client.get('/api/navigation').json()]==['territory_compare','interest_structure','perception_change']
    r=client.get('/api/researcher/interest-structure');assert r.status_code==200,r.text
    a=r.json()['a'];assert a['kpi']['reviews']==1692 and a['kpi']['ratings']==223073 and a['kpi']['objects']==50
    assert sum(x['count'] or 0 for x in a['trend'])==1692
    assert sum(x['details'] for x in a['sample'])==a['kpi']['details']
    assert all(x['count']<=1692 for x in a['themes'])
    p=client.get('/api/researcher/interest-structure?platform_ids=1&grain=quarter').json()['a'];assert len(p['periods'])==4 and p['kpi']['ratings']==223073 and p['kpi']['reviews']<=1692
    assert sum(x['count'] or 0 for x in p['trend'])==p['kpi']['reviews']
    assert client.get('/api/researcher/interest-structure?platform_ids=9999').status_code==422
    r=client.get('/api/export/researcher/interest-structure.xlsx?platform_ids=1&grain=quarter');assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True);assert w['Отзывы'].max_row==p['kpi']['reviews']+1 and w['Тематические записи'].max_row==p['kpi']['details']+1
    assert all(row[4]==1 for row in w['Отзывы'].iter_rows(min_row=2,values_only=True))
    client.post('/api/auth/logout')


def test_researcher_territories_and_lorenz():
    from app.researcher import lorenz
    assert lorenz([10,10])[0]==0 and lorenz([0,10])[0]==.5 and lorenz([10])[0] is None
    assert client.post('/api/auth/login',json={'email':'researcher@example.com','password':'x'}).status_code==200
    r=client.get('/api/researcher/territory-compare');assert r.status_code==200,r.text
    d=r.json();assert len(d['matrix'])==50 and len(d['a']['cities'])==23
    assert sum(c['ratings'] for c in d['a']['cities'])==223073
    assert all(c['points'][0]==[0,0] and c['points'][-1]==[100,100] and 0<=c['gini']<1 for c in d['curves'] if c['gini'] is not None)
    r=client.get('/api/export/researcher/territory-compare.xlsx?city_ids=1');assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True);assert w['Матрица'].max_row==51 and 'Лоренц' in w.sheetnames
    client.post('/api/auth/logout')


def test_researcher_perception_and_balance():
    assert client.post('/api/auth/login',json={'email':'researcher@example.com','password':'x'}).status_code==200
    q='?compare_from=2024-01-01&compare_to=2024-12-31&grain=year&platform_ids=1'
    r=client.get('/api/researcher/perception-change'+q);assert r.status_code==200,r.text
    d=r.json();a=d['a'];assert d['b'] and a['aspects']
    for i,x in enumerate(a['aspects']):
        assert x['balance']==round(100*(x['positive']-x['negative'])/x['total'],2)
        assert a['balances'][i]['values']==[x['balance']]
    for x in d['comparison']:
        if x['delta_pp'] is not None:assert abs(x['delta_pp']-(x['b_positive_percent']-x['a_positive_percent']))<=.02
    assert client.get('/api/researcher/perception-change?compare_from=2024-01-01').status_code==422
    r=client.get('/api/export/researcher/perception-change.xlsx'+q);assert r.status_code==200,r.text
    w=load_workbook(io.BytesIO(r.content),read_only=True);assert w['Отзывы'].max_row==a['kpi']['reviews']+d['b']['kpi']['reviews']+1
    assert w['Изменение позитива'].max_row==len(d['comparison'])+1
    client.post('/api/auth/logout')


def test_data_info_for_all_roles():
    with TestClient(app) as c:
        assert c.get('/api/data-info').status_code == 401
        for role in ('tourist_analyst','government','investor','researcher'):
            email=f'info25-{role}@example.com'
            assert c.post('/api/auth/register',json={'email':email,'password':'x','role':role}).status_code==201
            assert c.post('/api/auth/login',json={'email':email,'password':'x'}).status_code==200
            response=c.get('/api/data-info')
            assert response.status_code==200,response.text
            d=response.json()
            assert [d[k] for k in ('objects','ratings','reviews','thematic_records','platforms','categories')]==[50,223073,4524,13544,3,6]
            assert d['date_from'] and d['date_to'] and d['date_from']<=d['date_to']
            assert c.post('/api/auth/logout').status_code==200


def test_admin_bootstrap_and_preview(monkeypatch):
    from app.admin import bootstrap_admin
    from app.db import SessionLocal
    from app.models import User
    from sqlalchemy import select
    monkeypatch.setenv('ADMIN_EMAIL','admin26@example.com')
    monkeypatch.setenv('ADMIN_PASSWORD','a-unique-admin-secret-26')
    bootstrap_admin()
    monkeypatch.setenv('ADMIN_PASSWORD','never-overwrite-this')
    bootstrap_admin()
    with SessionLocal() as db:
        assert len(list(db.scalars(select(User).where(User.role=='admin'))))==1
    with TestClient(app) as c:
        assert c.get('/api/admin/overview').status_code==401
        assert c.post('/api/auth/register',json={'email':'evil@example.com','password':'x','role':'admin'}).status_code==422
        assert 'admin' not in [r['id'] for r in c.get('/api/roles').json()]
        assert c.post('/api/auth/login',json={'email':'test@example.com','password':'x'}).status_code==200
        assert c.get('/api/admin/overview').status_code==403
        assert c.get('/api/navigation?preview=government').status_code==403
        assert c.post('/api/admin/backups').status_code==403
        assert c.post('/api/auth/login',json={'email':'admin26@example.com','password':'never-overwrite-this'}).status_code==401
        r=c.post('/api/auth/login',json={'email':'admin26@example.com','password':'a-unique-admin-secret-26'});assert r.status_code==200,r.text
        assert r.json()['role']=='admin'
        assert len(c.get('/api/navigation').json())==6
        for role,endpoint in [('tourist_analyst','/objects-topics'),('government','/government/interest-geography'),('investor','/investor/location-trends'),('researcher','/researcher/territory-compare')]:
            assert len(c.get('/api/navigation?preview='+role).json())==3
            assert c.get('/api'+endpoint).status_code==200
        assert c.get('/api/export/government/interest-geography.xlsx').status_code==200
        assert c.get('/api/export/objects-topics.xlsx').status_code==200
        assert c.get('/api/export/investor/location-trends.xlsx').status_code==200
        assert c.get('/api/export/researcher/territory-compare.xlsx').status_code==200
        assert c.get('/api/auth/me').json()['role']=='admin'
        overview=c.get('/api/admin/overview').json(); assert overview['version']=='27.0-rc' and overview['updated_at']


def test_admin_import_backup_and_restore():
    from app.db import SessionLocal
    from app.models import City
    from app.import_data import import_all
    with TestClient(app) as c:
        assert c.post('/api/auth/login',json={'email':'admin26@example.com','password':'a-unique-admin-secret-26'}).status_code==200
        def upload(content,apply=False,name='cities.csv'):
            return c.post('/api/admin/data/import',params={'apply':str(apply).lower()},files=[('files',(name,content.encode(),'text/csv'))])
        baseline=c.get('/api/admin/data').json()
        city_csv=c.get('/api/admin/data/export/cities.csv'); assert city_csv.status_code==200
        r=c.post('/api/admin/backups');assert r.status_code==200,r.text
        bid=r.json()['id']; dump=c.get(f'/api/admin/backups/{bid}/download').json();assert len(dump['objects.csv'])==50 and 'users' not in dump
        r=upload('city_id;city_name\n999;Тестовый город\n');assert r.status_code==200,r.text;assert r.json()[0]['added']==1
        assert c.get('/api/admin/data').json()==baseline
        assert upload('city_id;city_name\n999;Тестовый город\n999;Дубликат\n',True).status_code==422
        assert upload('object_id;rating;rating_count\n999999;4.8;1\n',True,'object_detail.csv').status_code==422
        assert c.get('/api/admin/data').json()==baseline
        r=upload('city_id;city_name\n999;Тестовый город\n',True);assert r.status_code==200,r.text
        assert import_all()['cities']==25
        with SessionLocal() as db: assert db.get(City,999).city_name=='Тестовый город'
        assert c.post(f'/api/admin/backups/{bid}/restore',json={'confirmation':'no'}).status_code==422
        r=c.post(f'/api/admin/backups/{bid}/restore',json={'confirmation':'ВОССТАНОВИТЬ'});assert r.status_code==200,r.text
        assert c.get('/api/admin/data').json()==baseline
        assert len(c.get('/api/admin/backups').json())>=2
        assert c.get('/api/auth/me').json()['role']=='admin'
        assert c.get('/api/data-info').json()['updated_at']
        assert any(e['status']=='Ошибка' for e in c.get('/api/admin/log').json())


def test_admin_user_management_and_reset():
    with TestClient(app) as admin, TestClient(app) as member:
        assert admin.post('/api/auth/login',json={'email':'admin26@example.com','password':'a-unique-admin-secret-26'}).status_code==200
        assert member.post('/api/auth/register',json={'email':'admin-test-user@example.com','password':'x','role':'investor'}).status_code==201
        assert member.post('/api/auth/login',json={'email':'admin-test-user@example.com','password':'x'}).status_code==200
        users=admin.get('/api/admin/users').json();assert all('password_hash' not in u for u in users)
        uid=next(u['id'] for u in users if u['email']=='admin-test-user@example.com'); aid=next(u['id'] for u in users if u['role']=='admin')
        assert admin.post(f'/api/admin/users/{aid}',json={'blocked':True}).status_code==403
        assert admin.post(f'/api/admin/users/{uid}',json={'role':'admin'}).status_code==422
        assert admin.post(f'/api/admin/users/{uid}',json={'role':'researcher'}).status_code==200
        assert member.get('/api/auth/me').status_code==401
        assert member.post('/api/auth/login',json={'email':'admin-test-user@example.com','password':'x'}).json()['role']=='researcher'
        assert admin.post(f'/api/admin/users/{uid}',json={'blocked':True}).status_code==200
        assert member.get('/api/auth/me').status_code==401
        assert member.post('/api/auth/login',json={'email':'admin-test-user@example.com','password':'x'}).status_code==401
        assert admin.post(f'/api/admin/users/{uid}',json={'blocked':False}).status_code==200
        r=admin.post(f'/api/admin/users/{uid}',json={'reset_password':True});assert r.status_code==200,r.text
        code=r.json()['reset_token'];assert code and r.headers['cache-control']=='no-store'
        assert member.post('/api/auth/login',json={'email':'admin-test-user@example.com','password':'x'}).status_code==401
        payload={'email':'admin-test-user@example.com','token':code,'password':'a-new-user-password'}
        assert member.post('/api/auth/reset-password',json=payload).status_code==200
        assert member.post('/api/auth/reset-password',json=payload).status_code==400
        assert member.post('/api/auth/login',json={'email':payload['email'],'password':payload['password']}).status_code==200
        assert code not in str(admin.get('/api/admin/log').json())
