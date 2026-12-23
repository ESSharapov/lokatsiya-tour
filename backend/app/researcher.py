"""Research views: reproducible descriptive statistics over the selected corpus."""
from collections import Counter, defaultdict
from datetime import date
from statistics import mean
from sqlalchemy import select
from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import io
from .excel_safety import save_literal_workbook
from .models import City, Category, TouristObject, Platform, Review, ReviewDetail
from .analyst_pages import all_objects, valid_range, season_of, SEASONS, ASPECT_SENTIMENTS, all_time_interest_positive_matrix, matrix_quadrant
from .government import calendar_coverage, pct, summarize, MOODS
from .dynamics import MONTHS

PAGES=('interest-structure','territory-compare','perception-change')

def lorenz(values):
    n=len(values);total=sum(values)
    if n<2 or total<=0:return None,[]
    acc=0;points=[[0,0]]
    for i,v in enumerate(sorted(values),1):
        acc+=v;points.append([100*i/n,100*acc/total])
    g=sum((2*i-n-1)*v for i,v in enumerate(sorted(values),1))/(n*total)
    return g,points

def researcher_data(db,page,city_ids=(),category_ids=(),object_ids=(),platform_ids=(),date_from=date(2025,1,1),date_to=date(2025,12,31),compare_from=None,compare_to=None,topic=None,characteristic=None,grain='month',raw=False):
    if page not in PAGES:raise HTTPException(404,'Неизвестный раздел')
    if grain not in ('month','quarter','year'):raise HTTPException(422,'Неизвестная детализация')
    valid_range(date_from,date_to)
    if (compare_from is None)!=(compare_to is None):raise HTTPException(422,'Укажите обе даты периода Б')
    if compare_from is not None:valid_range(compare_from,compare_to)
    for model,ids in ((City,city_ids),(Category,category_ids),(TouristObject,object_ids),(Platform,platform_ids)):
        if any(db.get(model,i) is None for i in ids):raise HTTPException(422,'Неизвестный фильтр')
    objects=[o for o in all_objects(db,categories=category_ids,object_ids=object_ids) if not city_ids or o['city_id'] in city_ids]
    ids=[o['object_id'] for o in objects];by_id={o['object_id']:o for o in objects}
    notes=['Оценки Яндекс.Карт — накопленный показатель, не зависит от периода и платформы отзывов. Отзывы характеризуют наблюдаемую выборку, не фактическую посещаемость.','Доля темы = уникальные отзывы с темой / все отзывы выборки; сумма долей может превышать 100%.','Тематическая тональность: уникальные сочетания объекта, отзыва, характеристики и тональности. Общая тональность рассчитывается отдельно по отзывам.','— означает отсутствие данных или знаменателя. Объём выборки приведён в таблицах; сравнение не является тестом статистической значимости.']
    def bucket(d):return str(d.year) if grain=='year' else f'{d.year} Q{(d.month-1)//3+1}' if grain=='quarter' else d.strftime('%Y-%m')
    def collect(first,last):
        columns=[Review.object_id,Review.review_id,Review.published_at,Review.sentiment,Review.platform_id,Platform.platform_name.label('platform'),Review.rating]
        if raw:columns.append(Review.text)
        q=select(*columns).select_from(Review).join(Platform).where(Review.object_id.in_(ids),Review.published_at>=first,Review.published_at<=last)
        if platform_ids:q=q.where(Review.platform_id.in_(platform_ids))
        reviews=[dict(object_id=r.object_id,review_id=r.review_id,date=r.published_at,sentiment=r.sentiment,platform_id=r.platform_id,platform=r.platform,rating=r.rating,text=r.text if raw else None) for r in db.execute(q)]
        lookup={(r['object_id'],r['review_id']):r for r in reviews}
        dq=select(ReviewDetail).join(Review,(ReviewDetail.object_id==Review.object_id)&(ReviewDetail.review_id==Review.review_id)).where(Review.object_id.in_(ids),Review.published_at>=first,Review.published_at<=last)
        if platform_ids:dq=dq.where(Review.platform_id.in_(platform_ids))
        details=[]
        for r in db.scalars(dq):
            if page=='perception-change' and ((topic and r.topic!=topic) or (characteristic and r.characteristic!=characteristic)):continue
            details.append(dict(detail_id=r.review_detail_id,object_id=r.object_id,review_id=r.review_id,topic=r.topic,characteristic=r.characteristic or 'Без характеристики',sentiment=r.aspect_sentiment))
        coverage,_,_=calendar_coverage(db,first,last);period_days=Counter();month_days=Counter();season_days=Counter()
        for d,n in coverage:period_days[bucket(d)]+=n;month_days[d.month]+=n;season_days[season_of(d)]+=n
        periods=list(period_days);rr=defaultdict(list);ss=defaultdict(list);themes=defaultdict(set);theme_period=defaultdict(set);theme_city=defaultdict(set);aspect=defaultdict(set);aspect_period=defaultdict(set)
        for r in reviews:rr[bucket(r['date'])].append(r);ss[season_of(r['date'])].append(r)
        for d in details:
            key=(d['object_id'],d['review_id']);r=lookup[key];t=d['topic'];p=bucket(r['date']);c=by_id[d['object_id']]['city_name'];name=d['characteristic'];m=d['sentiment']
            themes[t].add(key);theme_period[t,p].add(key);theme_city[t,c].add(key)
            if m in ASPECT_SENTIMENTS:aspect[name,m].add(key);aspect_period[name,p,m].add(key)
        def aspects(names):
            out=[]
            for name in sorted(names):
                pos,neu,neg=[len(aspect[name,m]) for m in ASPECT_SENTIMENTS];total=pos+neu+neg
                out.append(dict(name=name,positive=pos,neutral=neu,negative=neg,total=total,negative_percent=pct(neg,total),positive_percent=pct(pos,total),balance=pct(pos-neg,total)))
            return out
        ar=aspects({k[0] for k in aspect});total_days=sum(month_days.values());base=len(reviews)/total_days if total_days else 0;mc=Counter(r['date'].month for r in reviews)
        review_by_object=defaultdict(list); detail_count=Counter(d['object_id'] for d in details)
        for r in reviews: review_by_object[r['object_id']].append(r)
        def summary_group(os):
            oids={o['object_id'] for o in os};rs=[r for oid in oids for r in review_by_object[oid]];rating=sum(o['rating_count'] for o in os)
            return dict(objects=len(os),ratings=rating,ratings_per_object=round(rating/len(os),2) if os else None,reviews_per_object=round(len(rs)/len(os),2) if os else None,avg_rating=round(mean(o['rating'] for o in os),2) if os else None,**summarize(rs))
        categories=[dict(name=c,**summary_group([o for o in objects if o['category_name']==c])) for c in sorted({o['category_name'] for o in objects})]
        cities=[dict(name=c,**summary_group([o for o in objects if o['city_name']==c])) for c in sorted({o['city_name'] for o in objects})]
        for group in categories+cities:
            group['ratings_share']=pct(group['ratings'],sum(o['rating_count'] for o in objects))
            group['reviews_share']=pct(group['reviews'],len(reviews))
            group['objects_share']=pct(group['objects'],len(objects))
        tn=sorted(themes);balances=[];balance_counts=[]
        for a in ar:
            vals=[];ns=[]
            for p in periods:
                pos,neu,neg=[len(aspect_period[a['name'],p,m]) for m in ASPECT_SENTIMENTS];vals.append(pct(pos-neg,pos+neu+neg));ns.append(pos+neu+neg)
            balances.append(dict(name=a['name'],values=vals));balance_counts.append(dict(name=a['name'],values=ns))
        def moodrow(rs):
            k=summarize(rs);return {**k,**{m+'_percent':pct(k[m],len(rs)) for m in MOODS}}
        result=dict(kpi={**summary_group(objects),'details':len(details)},periods=periods,trend=[dict(period=p,days=period_days[p],count=len(rr[p]) if period_days[p] else None,**moodrow(rr[p])) for p in periods],seasonality=[dict(month=MONTHS[m-1],days=month_days[m],count=mc[m] if month_days[m] else None,index=round(100*mc[m]/month_days[m]/base,2) if month_days[m] and base else None) for m in range(1,13)],categories=categories,cities=cities,themes=[dict(name=t,count=len(themes[t]),percent=pct(len(themes[t]),len(reviews))) for t in tn],theme_period_count=[dict(name=t,values=[len(theme_period[t,p]) if period_days[p] else None for p in periods]) for t in tn],theme_period_share=[dict(name=t,values=[pct(len(theme_period[t,p]),len(rr[p])) for p in periods]) for t in tn],theme_city_count=[dict(name=c['name'],values=[len(theme_city[t,c['name']]) for t in tn]) for c in cities],theme_city_share=[dict(name=c['name'],values=[pct(len(theme_city[t,c['name']]),c['reviews']) for t in tn]) for c in cities],aspects=ar,balances=balances,balance_counts=balance_counts,sentiment_seasons=[dict(name=m,values=[pct(summarize(ss[s])[m],len(ss[s])) if season_days[s] else None for s in SEASONS]) for m in MOODS],sample=[dict(name=o['object_name'],city=o['city_name'],category=o['category_name'],ratings=o['rating_count'],reviews=len(review_by_object[o['object_id']]),details=detail_count[o['object_id']]) for o in objects])
        if raw:result.update(raw_reviews=reviews,raw_details=details)
        return result
    a=collect(date_from,date_to);b=collect(compare_from,compare_to) if page=='perception-change' and compare_from is not None else None
    comparison=[]
    if b:
        aa={r['name']:r for r in a['aspects']};bb={r['name']:r for r in b['aspects']}
        for name in sorted(aa.keys()|bb.keys()):
            x,y=aa.get(name),bb.get(name);pa=x['positive_percent'] if x else None;pb=y['positive_percent'] if y else None
            comparison.append(dict(name=name,a_positive_percent=pa,b_positive_percent=pb,delta_pp=round(100*(y['positive']/y['total']-x['positive']/x['total']),2) if x and y else None,a_total=x['total'] if x else 0,b_total=y['total'] if y else 0))
    matrix=all_time_interest_positive_matrix(db) if page=='territory-compare' else []
    for r in matrix:r['sector']=matrix_quadrant(r,matrix)
    curves=[]
    if page=='territory-compare':
        for name,os in [('Выборка целиком',objects)]+[(c['name'],[o for o in objects if o['city_name']==c['name']]) for c in a['cities']]:
            g,p=lorenz([o['rating_count'] for o in os]);curves.append(dict(name=name,objects=len(os),gini=g,points=p))
    notes.extend(['Индекс сезонности = 100 × дневная интенсивность календарного месяца / дневная интенсивность периода. Покрытие — между первой и последней датами корпуса.','Баланс = 100 × (положительные − отрицательные) / все классифицированные тематические наблюдения.','Матрица интереса и позитива — все объекты за всё время, независимо от селекторов. Кривая Лоренца — накопленная доля оценок по объектам в порядке возрастания; Джини = площадь между диагональю и кривой × 2. Для менее двух объектов или нулевой суммы оценок не рассчитывается.'])
    return dict(page=page,filters=dict(city_ids=list(city_ids),category_ids=list(category_ids),object_ids=list(object_ids),platform_ids=list(platform_ids),date_from=str(date_from),date_to=str(date_to),compare_from=str(compare_from) if compare_from else None,compare_to=str(compare_to) if compare_to else None,grain=grain,topic=topic,characteristic=characteristic),notes=notes,objects=objects,a=a,b=b,matrix=matrix,curves=curves,comparison=comparison)

def researcher_workbook(data):
    wb=Workbook();wb.remove(wb.active)
    def add(name,headers,rows):
        s=wb.create_sheet(name);s.append(headers)
        for row in rows:
            s.append(list(row))
        return s
    add('Параметры исследования',['Параметр','Значение'],[(k,', '.join(map(str,v)) if isinstance(v,list) else v) for k,v in data['filters'].items()]);add('Методика',['Описание'],[(n,) for n in data['notes']])
    def records(name,rows,keys):add(name,keys,([r.get(k) for k in keys] for r in rows))
    records('Объекты',data['objects'],['object_id','object_name','city_id','city_name','category_id','category_name','latitude','longitude','rating','rating_count'])
    a=data['a'];b=data['b'];parts=[('А',a)]+([('Б',b)] if b else [])
    records('Отзывы',[dict(period=p,**r) for p,d in parts for r in d['raw_reviews']],['period','object_id','review_id','date','platform_id','platform','rating','sentiment','text'])
    records('Тематические записи',[dict(period=p,**r) for p,d in parts for r in d['raw_details']],['period','detail_id','object_id','review_id','topic','characteristic','sentiment'])
    add('Показатели',['Период','Показатель','Значение'],[(p,k,v) for p,d in parts for k,v in d['kpi'].items()])
    for title,key in [('Динамика','trend'),('Сезонность','seasonality'),('Категории','categories'),('Тематики','themes'),('Территории','cities'),('Характеристики','aspects'),('Выборка','sample')]:
        rows=[dict(period_label=p,**r) for p,d in parts for r in d[key]];keys=list(rows[0]) if rows else ['period_label','name'];records(title,rows,keys)
    for title,key,cols in [('Темы периоды количество','theme_period_count',a['periods']),('Темы периоды доля','theme_period_share',a['periods']),('Территории темы количество','theme_city_count',[r['name'] for r in a['themes']]),('Территории темы доля','theme_city_share',[r['name'] for r in a['themes']]),('Баланс тональности','balances',a['periods']),('Наблюдения баланса','balance_counts',a['periods']),('Тональность сезоны','sentiment_seasons',SEASONS)]:add(title,['Название',*cols],[(r['name'],*r['values']) for r in a[key]])
    records('Матрица',data['matrix'],['id','name','city_name','rating_count','reviews','positive','positive_percent','sector']);records('Джини',data['curves'],['name','objects','gini']);add('Лоренц',['Территория','Доля объектов','Доля оценок'],[(r['name'],*p) for r in data['curves'] for p in r['points']]);records('Изменение позитива',data['comparison'],['name','a_positive_percent','b_positive_percent','delta_pp','a_total','b_total'])
    for s in wb:
        s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
        for c in s[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='BE3205')
        for col in s.columns:s.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(15,max(len(str(c.value or '')) for c in col)+2))
        for row in s.iter_rows(min_row=2):
            for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
    out=io.BytesIO();save_literal_workbook(wb,out);out.seek(0);return out
