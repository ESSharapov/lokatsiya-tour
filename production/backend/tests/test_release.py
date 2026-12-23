"""RC27 checks with independent CSV calculations and complete API route coverage.
The existing integration suite provides the isolated SQLite configuration.
"""
import csv
import io
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path
from statistics import median, mean
from math import sqrt, isclose
from time import perf_counter
from openpyxl import Workbook, load_workbook
from fastapi.testclient import TestClient
import pytest
from test_app import app, import_all
from app.admin import bootstrap_admin

ROOT=Path(__file__).resolve().parents[2]
PAGES={
 'tourist_analyst':['objects-topics','territory-dynamics','problems-perception'],
 'government':['government/interest-geography','government/priorities','government/sentiment-seasons'],
 'investor':['investor/location-trends','investor/object-seasons','investor/potential'],
 'researcher':['researcher/territory-compare','researcher/interest-structure','researcher/perception-change'],
}
ADMIN_EMAIL='admin26@example.com'
ADMIN_PASSWORD='a-unique-admin-secret-26'

@pytest.fixture(scope='module')
def admin():
    import_all()
    from unittest.mock import patch
    with patch.dict('os.environ',{'ADMIN_EMAIL':ADMIN_EMAIL,'ADMIN_PASSWORD':ADMIN_PASSWORD}):bootstrap_admin()
    with TestClient(app) as c:
        assert c.post('/api/auth/login',json={'email':ADMIN_EMAIL,'password':ADMIN_PASSWORD}).status_code==200
        yield c

def source(name):
    with (ROOT/'backend/data'/name).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f,delimiter=';'))

@pytest.fixture(scope='module')
def corpus():
    objects={int(r['object_id']):r for r in source('objects.csv')}
    ratings={int(r['object_id']):int(r['rating_count']) for r in source('object_detail.csv')}
    scores={int(r['object_id']):float(r['rating'].replace(',','.')) for r in source('object_detail.csv')}
    reviews={(int(r['object_id']),int(r['review_id'])):{**r,'day':datetime.strptime(r['datetime'],'%d.%m.%Y').date() if r['datetime'].strip() else None} for r in source('reviews.csv')}
    details=[((int(r['object_id']),int(r['review_id'])),r['topic'],r['characteristic'] or 'Без характеристики',r['aspect_sentiment']) for r in source('review_detail.csv')]
    return objects,ratings,scores,reviews,details

def subset(reviews,first,last,ids=None,platforms=None):
    return {k:r for k,r in reviews.items() if r['day'] and first<=r['day']<=last and (ids is None or k[0] in ids) and (platforms is None or int(r['platform_id']) in platforms)}

def aspect_reference(details,selected):
    obs=defaultdict(set)
    for key,topic,char,mood in details:
        if key in selected and mood in ('Положительная','Нейтральная','Отрицательная'):obs[char].add((key,mood))
    return {char:(Counter(m for _,m in values),len(values),len({k for k,_ in values})) for char,values in obs.items()}

def days_by_month(first,last,reviews):
    dates=[r['day'] for r in reviews.values() if r['day']]
    first=max(first,min(dates));last=min(last,max(dates));out=Counter()
    for i in range(max(0,(last-first).days+1)):out[(first+timedelta(days=i)).month]+=1
    return out

def percent(n,d,digits=2):return round(n*100/d,digits) if d else None

def check_period(admin,corpus,first,last,ids=None,city=None,platforms=None):
    objects,ratings,scores,reviews,details=corpus
    rr=subset(reviews,first,last,ids,platforms);args={'date_from':str(first),'date_to':str(last)}
    if city is not None:args['city_ids']=str(city)
    if platforms:args['platform_ids']=','.join(map(str,platforms))
    r=admin.get('/api/researcher/interest-structure',params=args);assert r.status_code==200,r.text
    a=r.json()['a'];oids=set(objects) if ids is None else ids
    assert a['kpi']['objects']==len(oids)
    assert a['kpi']['ratings']==sum(ratings[o] for o in oids)
    assert a['kpi']['reviews']==len(rr)
    assert a['kpi']['avg_rating']==(round(mean(scores[o] for o in oids),2) if oids else None)
    assert a['kpi']['details']==sum(k in rr for k,*_ in details)
    for k,m in [('positive','Позитивный'),('negative','Негативный'),('neutral','Нейтральный'),('mixed','Смешанная')]:assert a['kpi'][k]==sum(r['semantic_type']==m for r in rr.values())
    topics=defaultdict(set)
    for k,t,*_ in details:
        if k in rr:topics[t].add(k)
    assert {x['name']:(x['count'],x['percent']) for x in a['themes']}=={t:(len(ks),percent(len(ks),len(rr))) for t,ks in topics.items()}
    days=days_by_month(first,last,reviews);month_counts=Counter(r['day'].month for r in rr.values());total_days=sum(days.values())
    for m,x in enumerate(a['seasonality'],1):
        assert x['days']==days[m]
        expected=round(100*month_counts[m]/days[m]/(len(rr)/total_days),2) if days[m] and rr else None
        assert x['index']==expected
    return a

def test_independent_csv_counts_themes_rating_seasonality(admin,corpus):
    objects,ratings,scores,reviews,details=corpus
    assert len(objects)==50 and sum(ratings.values())==223073 and len(reviews)==4524 and len(details)==13544
    a=check_period(admin,corpus,date(2025,1,1),date(2025,12,31));assert a['kpi']['reviews']==1692
    city=1;ids={k for k,r in objects.items() if int(r['city_id'])==city}
    check_period(admin,corpus,date(2024,6,11),date(2026,10,19),ids=ids,city=city,platforms={1})
    check_period(admin,corpus,date(2025,7,5),date(2025,7,17))
    check_period(admin,corpus,date(1990,1,1),date(1990,12,31))
    d=admin.get('/api/territory-dynamics').json()['series'][0]
    for m,x in enumerate(d['seasonality'],1):assert x['index']==round(a['seasonality'][m-1]['index'],1) or abs(x['index']-a['seasonality'][m-1]['index'])<=.051

def test_independent_csv_tonality_balance_and_deltas(admin,corpus):
    objects,ratings,scores,reviews,details=corpus
    aa=aspect_reference(details,subset(reviews,date(2025,1,1),date(2025,12,31)))
    bb=aspect_reference(details,subset(reviews,date(2024,1,1),date(2024,12,31)))
    q={'compare_from':'2024-01-01','compare_to':'2024-12-31'}
    for path in ('problems-perception','government/sentiment-seasons','researcher/perception-change'):
        r=admin.get('/api/'+path,params=q);assert r.status_code==200,r.text;data=r.json()
        for period,ref in [('a',aa),('b',bb)]:
            assert set(x['name'] for x in data[period]['aspects'])==set(ref)
            for x in data[period]['aspects']:
                c,n,_=ref[x['name']];p,z,b=[c[k] for k in ('Положительная','Нейтральная','Отрицательная')]
                assert (x['positive'],x['neutral'],x['negative'],x['total'])==(p,z,b,n)
                assert x['negative_percent']==percent(b,n)
                if 'balance' in x:assert x['balance']==percent(p-b,n)
        mood='Положительная' if path.startswith('researcher') else 'Отрицательная'
        for x in data['comparison']:
            name=x['name'];v=round(100*(bb[name][0][mood]/bb[name][1]-aa[name][0][mood]/aa[name][1]),2) if name in aa and name in bb else None
            assert x['delta_pp']==v

def test_independent_csv_three_matrices_lorenz_gini(admin,corpus):
    objects,ratings,scores,reviews,details=corpus
    pos=Counter(k[0] for k,r in reviews.items() if r['semantic_type']=='Позитивный');tot=Counter(k[0] for k in reviews)
    expected={o:(ratings[o],tot[o],pos[o],percent(pos[o],tot[o])) for o in objects}
    r=admin.get('/api/researcher/territory-compare').json()
    points=r['matrix'];assert {p['id']:(p['rating_count'],p['reviews'],p['positive'],p['positive_percent']) for p in points}==expected
    med_r=median(v[0] for v in expected.values() if v[3] is not None);med_p=median(v[3] for v in expected.values() if v[3] is not None)
    for p in points:
        hi=p['rating_count']>=med_r;hp=p['positive_percent']>=med_p
        assert p['sector']=={(True,True):'Особые',(True,False):'Известные',(False,True):'Скромные',(False,False):'Малозаметные'}[hi,hp]
    city_ids={int(o['city_id']) for o in objects.values()};cities={int(x['city_id']):x['city_name'] for x in source('cities.csv')}
    for row in admin.get('/api/government/priorities').json()['matrix']:
        group=[o for o in objects if int(objects[o]['city_id'])==row['id']]
        assert row['rating_count']==sum(ratings[o] for o in group);assert row['positive_percent']==percent(sum(pos[o] for o in group),sum(tot[o] for o in group))
    for c in r['curves']:
        values=sorted(ratings[o] for o in objects if c['name']=='Выборка целиком' or cities[int(objects[o]['city_id'])]==c['name']);n=len(values)
        if n<2 or not sum(values):assert c['gini'] is None;continue
        # Independent pairwise difference definition, not the production rank formula.
        expected_g=sum(abs(x-y) for x in values for y in values)/(2*n*sum(values));assert isclose(c['gini'],expected_g,abs_tol=1e-12)
        for i,(x,y) in enumerate(c['points']):assert isclose(x,100*i/n) and isclose(y,100*sum(values[:i])/sum(values))
    first,last=date(2025,1,1),date(2025,12,31);rr=subset(reviews,first,last);ds=days_by_month(first,last,reviews);by=Counter((k[0],x['day'].month) for k,x in rr.items())
    matrix=admin.get('/api/investor/object-seasons').json()['matrix'];expected_cv={}
    for o in objects:
        vals=[by[o,m]/ds[m] for m in range(1,13)];avg=sum(vals)/12
        if avg and ratings[o]>0:expected_cv[o]=sqrt(sum((v-avg)**2 for v in vals)/12)/avg
    assert {p['object_id'] for p in matrix}==set(expected_cv)
    mx=median(expected_cv.values());my=median(ratings[o] for o in expected_cv)
    for p in matrix:
        o=p['object_id'];assert isclose(p['cv'],expected_cv[o],abs_tol=1e-12)
        # For values mathematically tied at median, floating precision can differ by one ulp.
        assert p['sector']=={(True,True):'Сезонные лидеры',(True,False):'Устойчивые',(False,True):'Нестабильные',(False,False):'Нишевые'}[ratings[o]>=my,p['cv']>=median(x['cv'] for x in matrix)]
    ref=aspect_reference(details,rr);aspects=admin.get('/api/investor/potential').json()['aspects'];frequency_median=median(v[2] for v in ref.values());negative_median=median(percent(v[0]['Отрицательная'],v[1]) for v in ref.values())
    for p in aspects:
        c,n,f=ref[p['name']];assert p['frequency']==f and p['negative_percent']==percent(c['Отрицательная'],n)
        assert p['sector']=={(True,True):'Приоритетные проблемы',(True,False):'Мало негатива',(False,True):'Локальные проблемы',(False,False):'Второстепенные'}[f>=frequency_median,p['negative_percent']>=negative_median]

def test_all_12_pages_exports_and_permissions(admin):
    timings={}
    for role,paths in PAGES.items():
        with TestClient(app) as member,TestClient(app) as anonymous:
            email='rc27-'+role+'@example.com';assert member.post('/api/auth/register',json={'email':email,'password':'x','role':role}).status_code==201
            assert member.post('/api/auth/login',json={'email':email,'password':'x'}).status_code==200
            nav=member.get('/api/navigation').json();assert len(nav)==3
            assert len(admin.get('/api/navigation',params={'preview':role}).json())==3
            for p in paths:
                url='/api/'+p;export='/api/export/'+p+'.xlsx'
                for x in (url,export):assert anonymous.get(x).status_code==401
                start=perf_counter();r=member.get(url);data_ms=(perf_counter()-start)*1000;assert r.status_code==200,r.text
                assert admin.get(url).json()==r.json()
                start=perf_counter();w=member.get(export);xlsx_ms=(perf_counter()-start)*1000;assert w.status_code==200,w.text
                book=load_workbook(io.BytesIO(w.content),read_only=True);assert book.sheetnames;assert all(c.data_type!='f' for s in book for row in s for c in row);book.close()
                assert admin.get(export).status_code==200
                empty=member.get(url,params={'date_from':'1990-01-01','date_to':'1990-01-02'});assert empty.status_code==200,empty.text
                assert member.get(url,params={'date_from':'2025-12-31','date_to':'2025-01-01'}).status_code==422
                timings[p]={'api_ms':round(data_ms,1),'excel_ms':round(xlsx_ms,1),'xlsx_bytes':len(w.content)}
            for other,otherpaths in PAGES.items():
                if other==role:continue
                for p in otherpaths:
                    assert member.get('/api/'+p).status_code==403;assert member.get('/api/export/'+p+'.xlsx').status_code==403
            for p in ('overview','data','users','log','backups'):assert member.get('/api/admin/'+p).status_code==403
    (ROOT/'tests-results').mkdir(exist_ok=True)
    (ROOT/'tests-results'/'api-smoke-timings.json').write_text(json.dumps(timings,ensure_ascii=False,indent=2))

def test_security_export_headers_and_index_creation(admin):
    from app.excel_safety import save_literal_workbook
    from app.db import engine, ensure_query_indexes
    from sqlalchemy import inspect
    wb=Workbook();values=['=1+1','+1','-1','@SUM(A1:A2)','#REF!','Обычный текст',12]
    wb.active.append(values);out=io.BytesIO();save_literal_workbook(wb,out);out.seek(0);cells=list(load_workbook(out).active[1]);assert [c.value for c in cells]==values;assert all(c.data_type=='s' for c in cells[:-1]);assert cells[-1].data_type=='n'
    r=admin.get('/api/admin/users');assert r.headers['Cache-Control']=='no-store' and r.headers['X-Content-Type-Options']=='nosniff'
    assert all(not ({'password_hash','token_hash','password'}&set(u)) for u in r.json())
    ensure_query_indexes();ensure_query_indexes();i=inspect(engine)
    for table,name in [('reviews','ix_reviews_published_at_rc27'),('review_details','ix_review_details_review_key_rc27'),('auth_sessions_v14','ix_auth_sessions_user_rc27'),('tourist_objects','ix_tourist_objects_city_rc27')]:assert name in {x['name'] for x in i.get_indexes(table)}
    # SQL metacharacters are data, not executable SQL.
    assert admin.get('/api/researcher/interest-structure',params={'city_ids':"1 OR 1=1"}).status_code==422
    assert admin.get('/api/admin/data/export/unknown.csv').status_code==404

def test_mutating_request_guards(admin):
    with TestClient(app) as anon:
        r=anon.post('/api/admin/data/import',files={'files':('cities.csv',b'city_id;city_name\n1;test\n','text/csv')});assert r.status_code==401
        r=anon.post('/api/auth/login',headers={'Origin':'https://untrusted.example'},json={'email':'x@y.z','password':'x'});assert r.status_code==403
        r=anon.post('/api/auth/login',content=b'x'*65537,headers={'Content-Type':'application/json'});assert r.status_code==413
        # No Content-Length: actual streamed bytes must also be limited.
        r=anon.post('/api/auth/login',content=iter([b'x'*40000,b'x'*40000]),headers={'Content-Type':'application/json'});assert r.status_code==413
    assert admin.post('/api/admin/data/import',data={'x':'y'}).status_code==415
    assert admin.post('/api/admin/data/import',headers={'Origin':'https://untrusted.example'},files={'files':('cities.csv',b'city_id;city_name\n1;test\n','text/csv')}).status_code==403
    r=admin.post('/api/admin/data/import',headers={'Origin':'http://localhost:5173'},files={'files':('cities.csv','city_id;city_name\n1;Тест\n'.encode(),'text/csv')});assert r.status_code==200,r.text
