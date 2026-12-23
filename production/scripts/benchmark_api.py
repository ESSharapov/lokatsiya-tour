"""Read-only benchmark against a running application. No admin mutation.
Set TOUR_BENCH_EMAIL / TOUR_BENCH_PASSWORD to a test administrator.
Uses standard library, reports medians of repeated HTTP calls. Does not log credentials.
"""
import os, json, statistics, time, urllib.request, http.cookiejar
from pathlib import Path
PAGES=['objects-topics','territory-dynamics','problems-perception','government/interest-geography','government/priorities','government/sentiment-seasons','investor/location-trends','investor/object-seasons','investor/potential','researcher/territory-compare','researcher/interest-structure','researcher/perception-change']
base=os.environ.get('TOUR_BENCH_URL','http://localhost:5173').rstrip('/')+'/api/'
email=os.environ.get('TOUR_BENCH_EMAIL');password=os.environ.get('TOUR_BENCH_PASSWORD')
if not email or not password:raise SystemExit('Set TOUR_BENCH_EMAIL and TOUR_BENCH_PASSWORD (test administrator)')
client=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def get(path):
    start=time.perf_counter()
    with client.open(base+path,timeout=120) as r:body=r.read()
    return round((time.perf_counter()-start)*1000,1),len(body)
with client.open(urllib.request.Request(base+'auth/login',data=json.dumps({'email':email,'password':password}).encode(),headers={'Content-Type':'application/json'}),timeout=30) as r:
    if json.load(r)['role']!='admin':raise SystemExit('Administrator is required')
results={}
try:
    for p in PAGES:
        data=[get(p)[0] for _ in range(3)];exports=[get('export/'+p+'.xlsx')[0] for _ in range(3)]
        results[p]={'api_ms':data,'api_median_ms':statistics.median(data),'excel_ms':exports,'excel_median_ms':statistics.median(exports)}
finally:
    with client.open(urllib.request.Request(base+'auth/logout',data=b'',method='POST'),timeout=30):pass
print(json.dumps(results,indent=2,ensure_ascii=False))
