"""Tourist-analyst object/theme and sentiment views from the observed CSV review sample.
All review/topic counts use composite (object_id, review_id) identity.
"""
from collections import Counter, defaultdict
from datetime import date, datetime
from calendar import monthrange
import io
from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import select
from .excel_safety import save_literal_workbook
from .models import TouristObject, City, Category, ObjectDetail, Review, ReviewDetail

INFRASTRUCTURE_TOPICS = {
    'Благоустройство и инфраструктура', 'Транспортная доступность',
    'Санитарные условия', 'Организация посещения',
}
SEASONS = ['Зима', 'Весна', 'Лето', 'Осень']
POSITIVE='Позитивный'; NEGATIVE='Негативный'
ASPECT_SENTIMENTS=['Положительная','Нейтральная','Отрицательная']


def valid_range(first, last):
    if first > last: raise HTTPException(422,'Дата начала позже даты окончания')
    if (last-first).days > 3650: raise HTTPException(422,'Максимальный период — 10 лет')


def all_objects(db, city_id=None, categories=None, object_id=None, object_ids=None):
    q=select(TouristObject, City.city_name,Category.category_name,ObjectDetail.rating,ObjectDetail.rating_count).join(City).join(Category).join(ObjectDetail)
    if city_id is not None: q=q.where(TouristObject.city_id==city_id)
    if categories: q=q.where(TouristObject.category_id.in_(categories))
    if object_id is not None: q=q.where(TouristObject.object_id==object_id)
    if object_ids: q=q.where(TouristObject.object_id.in_(object_ids))
    return [dict(object_id=o.object_id, object_name=o.object_name, city_id=o.city_id,city_name=city,
                 category_id=o.category_id, category_name=cat, latitude=o.latitude, longitude=o.longitude,
                 rating=rating,rating_count=ratings) for o,city,cat,rating,ratings in db.execute(q.order_by(TouristObject.object_name))]


def season_of(d):
    return 'Зима' if d.month in (12,1,2) else 'Весна' if d.month in (3,4,5) else 'Лето' if d.month in (6,7,8) else 'Осень'


def review_rows(db, ids, first, last):
    if not ids: return []
    q=select(Review.object_id,Review.review_id,Review.published_at,Review.sentiment).where(Review.object_id.in_(ids),Review.published_at>=first,Review.published_at<=last)
    return [dict(object_id=o,review_id=r,date=d,sentiment=s) for o,r,d,s in db.execute(q)]


def detail_rows(db, ids, first, last):
    if not ids: return []
    q=select(ReviewDetail.object_id,ReviewDetail.review_id,ReviewDetail.topic,ReviewDetail.characteristic,ReviewDetail.aspect_sentiment).join(
        Review,(ReviewDetail.object_id==Review.object_id)&(ReviewDetail.review_id==Review.review_id)).where(
        ReviewDetail.object_id.in_(ids), Review.published_at>=first, Review.published_at<=last)
    return [dict(object_id=o,review_id=r,topic=t,characteristic=c,sentiment=s) for o,r,t,c,s in db.execute(q)]


def objects_topics_data(db,city_id=None,category_ids=(),season='Все',date_from=date(2025,1,1),date_to=date(2025,12,31)):
    valid_range(date_from,date_to)
    if season not in ['Все']+SEASONS: raise HTTPException(422,'Неизвестный сезон')
    if city_id is not None and not db.get(City,city_id):raise HTTPException(422,'Неизвестная территория')
    rows=all_objects(db,city_id,category_ids)
    ids=[x['object_id'] for x in rows]
    all_reviews=review_rows(db,ids,date_from,date_to)
    current=[r for r in all_reviews if season=='Все' or season_of(r['date'])==season]
    selected={(r['object_id'],r['review_id']) for r in current}
    rc=Counter(r['object_id'] for r in current)
    # Distinct review-topic pairs prevent duplicate aspect mentions from inflating topic shares.
    d=detail_rows(db,ids,date_from,date_to)
    topic_pairs={(r['object_id'],r['review_id'],r['topic']) for r in d if (r['object_id'],r['review_id']) in selected}
    topics=Counter(t for _,__,t in topic_pairs)
    total=len(current)
    topic_chart=[{'topic':t,'reviews':n,'percent':round(100*n/total,2) if total else 0} for t,n in topics.most_common()]
    # Heatmap always spans four seasons even with a selected season in the toolbar.
    seasonal=defaultdict(Counter)
    for r in all_reviews:seasonal[r['object_id']][season_of(r['date'])]+=1
    enriched=[]
    for r in rows:
        oid=r['object_id'];counts=seasonal[oid];denom=sum(counts.values())
        enriched.append({**r,'reviews_count':rc[oid], 'seasons':[{'season':s,'count':counts[s],'percent':round(100*counts[s]/denom,2) if denom else None} for s in SEASONS]})
    rank=sorted(enriched,key=lambda x:(-x['reviews_count'],x['object_name']))
    return {'filters':{'city_id':city_id,'category_ids':list(category_ids),'season':season,'date_from':str(date_from),'date_to':str(date_to)},
            'objects':enriched,'rank_reviews':rank[:10],
            'rank_ratings':sorted(enriched,key=lambda x:(-x['rating_count'],x['object_name']))[:10],
            'topics':topic_chart,'heatmap':rank,'total_reviews':total,
            'notes':['Количество оценок — накопленный показатель объекта, не зависит от сезона и периода.',
                     'Отзывы и доли тематик рассчитаны по исследуемой выборке; она не измеряет посещаемость.',
                     'Тематические доли могут суммироваться более чем в 100%, поскольку отзыв содержит несколько тем.']}


def all_time_interest_positive_matrix(db):
    """Independent of *every* dashboard filter: all objects, all available reviews.

    Interest is the lifetime Yandex rating count; positivity is measured only in
    the observed text-review sample. Missing sample gets a null positivity rate.
    """
    objects = all_objects(db)
    sentiments = defaultdict(lambda: Counter())
    for oid, sentiment in db.execute(select(Review.object_id, Review.sentiment)):
        sentiments[oid][sentiment] += 1
    output = []
    for obj in objects:
        counts = sentiments[obj['object_id']]
        total = sum(counts.values())
        positives = counts[POSITIVE]
        output.append({
            'id': obj['object_id'], 'name': obj['object_name'],
            'city_name': obj['city_name'], 'rating_count': obj['rating_count'],
            'reviews': total, 'positive': positives,
            'positive_percent': round(100 * positives / total, 2) if total else None,
            'low_sample': total < 10,
        })
    return output


def sentiment_data(db,city_id=None,object_id=None,object_ids=(),date_from=date(2025,1,1),date_to=date(2025,12,31),compare_from=None,compare_to=None,topic=None,characteristic=None):
    valid_range(date_from,date_to)
    if (compare_from is None) != (compare_to is None):raise HTTPException(422,'Укажите обе даты периода Б')
    if compare_from is not None:valid_range(compare_from,compare_to)
    if city_id is not None and not db.get(City,city_id):raise HTTPException(422,'Неизвестная территория')
    rows=all_objects(db,city_id,object_id=object_id,object_ids=object_ids)
    if object_id is not None and not rows and not db.get(TouristObject,object_id):raise HTTPException(422,'Неизвестный объект')
    ids=[x['object_id'] for x in rows]

    def aggregate(first,last):
        revs=review_rows(db,ids,first,last)
        details=detail_rows(db,ids,first,last)
        sentiments=Counter(r['sentiment'] for r in revs)
        total=len(revs)
        # Whole-review sentiment never depends on topic/characteristic filters.
        kpi={'reviews':total,'positive':sentiments[POSITIVE],'negative':sentiments[NEGATIVE],
             'neutral':sentiments['Нейтральный'],'mixed':sentiments['Смешанная'],
             'negative_percent':round(100*sentiments[NEGATIVE]/total,2) if total else None}
        grouped=defaultdict(lambda:defaultdict(set))
        negative_all=defaultdict(set);negative_infra=defaultdict(set)
        object_issues=defaultdict(lambda:defaultdict(set))
        for d in details:
            if topic and d['topic']!=topic:continue
            if characteristic and d['characteristic']!=characteristic:continue
            c=d['characteristic'] or 'Без характеристики'
            key=(d['object_id'],d['review_id']); mood=d['sentiment']
            if mood in ASPECT_SENTIMENTS:grouped[c][mood].add(key)
            if mood=='Отрицательная':
                negative_all[c].add(key);object_issues[d['object_id']][c].add(key)
                if d['topic'] in INFRASTRUCTURE_TOPICS:negative_infra[c].add(key)
        aspects=[]
        for name,counters in grouped.items():
            data={s:len(counters[s]) for s in ASPECT_SENTIMENTS}
            count=sum(data.values())
            aspects.append({'name':name,'total':count,'positive':data[ASPECT_SENTIMENTS[0]],'neutral':data[ASPECT_SENTIMENTS[1]],'negative':data[ASPECT_SENTIMENTS[2]],
                            'negative_percent':round(100*data[ASPECT_SENTIMENTS[2]]/count,2) if count else None})
        aspects.sort(key=lambda r:(-r['total'],r['name']))
        negative_by_object=Counter(r['object_id'] for r in revs if r['sentiment']==NEGATIVE)
        counts_by_object=Counter(r['object_id'] for r in revs)
        objects=[]
        for o in rows:
            oid=o['object_id'];n=counts_by_object[oid];bad=negative_by_object[oid]
            issues=object_issues[oid]
            most=max(issues,key=lambda x:len(issues[x])) if issues else None
            objects.append({'object_id':oid,'object_name':o['object_name'],'city_name':o['city_name'],'city_id':o['city_id'],
                            'reviews':n,'negative':bad,'negative_percent':round(100*bad/n,2) if n else None,
                            'main_problem':most,'low_sample':n<10})
        objects.sort(key=lambda r:(r['negative_percent'] is None,-(r['negative_percent'] or 0),-r['reviews']))
        by_city=defaultdict(lambda:{'reviews':0,'negative':0})
        for o in objects:
            slot=by_city[(o['city_id'],o['city_name'])];slot['reviews']+=o['reviews'];slot['negative']+=o['negative']
        def matrix_points(level):
            if level=='objects':return [dict(name=o['object_name'],id=o['object_id'],reviews=o['reviews'],negative_percent=o['negative_percent'],low_sample=o['low_sample']) for o in objects if o['reviews']]
            return [dict(name=name,id=cid,reviews=x['reviews'],negative_percent=round(100*x['negative']/x['reviews'],2) if x['reviews'] else None,low_sample=x['reviews']<10) for (cid,name),x in by_city.items() if x['reviews']]
        return {'kpi':kpi,'aspects':aspects,
                'problems_all':[{'name':k,'reviews':len(v)} for k,v in sorted(negative_all.items(),key=lambda x:-len(x[1]))],
                'problems_infrastructure':[{'name':k,'reviews':len(v)} for k,v in sorted(negative_infra.items(),key=lambda x:-len(x[1]))],
                'objects':objects,'matrix_objects':matrix_points('objects'),'matrix_territories':matrix_points('cities')}
    a=aggregate(date_from,date_to)
    b=aggregate(compare_from,compare_to) if compare_from is not None else None
    comparison=[]
    if b is not None:
        aa={x['name']:x for x in a['aspects']};bb={x['name']:x for x in b['aspects']}
        for name in sorted(set(aa)|set(bb)):
            xa=aa.get(name);xb=bb.get(name)
            comparison.append({'name':name,'a_negative_percent':xa['negative_percent'] if xa else None,
                               'b_negative_percent':xb['negative_percent'] if xb else None,
                               'delta_pp':round(100*(xb['negative']/xb['total']-xa['negative']/xa['total']),2) if xa and xb and xa['negative_percent'] is not None and xb['negative_percent'] is not None else None})
    return {'filters':{'city_id':city_id,'object_id':object_id,'object_ids':list(object_ids),'date_from':str(date_from),'date_to':str(date_to),
                       'compare_from':str(compare_from) if compare_from else None,'compare_to':str(compare_to) if compare_to else None,'topic':topic,'characteristic':characteristic},
            'a':a,'b':b,'comparison':comparison,'interest_positive_matrix':all_time_interest_positive_matrix(db),'infra_topics':sorted(INFRASTRUCTURE_TOPICS),
            'notes':['Общая тональность отзывов независима от тематического фильтра; смешанные отзывы учитываются отдельно.',
                     'Тональность характеристик рассчитывается по уникальным отзывам с характеристикой и соответствующей тональностью.',
                     'Матрица «Интерес × позитив»: интерес — накопленные оценки Яндекс.Карт, позитив — доля положительных отзывов во всей доступной выборке. Период, территория, объект и тематические фильтры на матрицу не влияют. Небольшие выборки (< 10 отзывов) отмечены.']}


def median_value(values):
    values = sorted(values)
    if not values: return 0
    half = len(values) // 2
    return values[half] if len(values) % 2 else (values[half-1] + values[half]) / 2


def matrix_quadrant(point, points):
    usable = [x for x in points if x['positive_percent'] is not None]
    if point['positive_percent'] is None: return 'Нет отзывов'
    x_mid = median_value([x['rating_count'] for x in usable])
    y_mid = median_value([x['positive_percent'] for x in usable])
    high_interest = point['rating_count'] >= x_mid
    high_positive = point['positive_percent'] >= y_mid
    return ('Особые' if high_interest and high_positive else
            'Известные' if high_interest else
            'Скромные' if high_positive else 'Малозаметные')


def workbook(kind,data):
    wb=Workbook();sheet=wb.active;sheet.title='Параметры'
    sheet.append(['Параметр','Значение']);sheet.append(['Сформировано',datetime.now().strftime('%d.%m.%Y %H:%M')])
    for k,v in data['filters'].items():sheet.append([k,', '.join(map(str,v)) if isinstance(v,list) else str(v) if v is not None else 'Все'])
    def add(title,columns,rows):
        ws=wb.create_sheet(title);ws.append(columns)
        for row in rows:ws.append([v if not isinstance(v,(list,dict)) else str(v) for v in row])
    if kind=='objects':
        add('Объекты',['Объект','Территория','Категория','Оценок','Отзывов'],[(o['object_name'],o['city_name'],o['category_name'],o['rating_count'],o['reviews_count']) for o in data['objects']])
        add('Рейтинг',['Показатель','Объект','Значение'],[('Оценки',o['object_name'],o['rating_count']) for o in data['rank_ratings']]+[('Отзывы',o['object_name'],o['reviews_count']) for o in data['rank_reviews']])
        add('Тематики',['Тема','Уникальных отзывов','Доля, %'],[(x['topic'],x['reviews'],x['percent']) for x in data['topics']])
        add('Сезонность',['Объект','Сезон','Отзывы','Доля, %'],[(o['object_name'],s['season'],s['count'],s['percent']) for o in data['heatmap'] for s in o['seasons']])
        add('География',['Объект','Территория','Широта','Долгота'],[(o['object_name'],o['city_name'],o['latitude'],o['longitude']) for o in data['objects']])
    else:
        add('Показатели',['Период','Показатель','Значение'],[(label,k,v) for label,period in [('А',data['a']),('Б',data['b'])] if period for k,v in period['kpi'].items()])
        add('Тональность',['Период','Характеристика','Положительные','Нейтральные','Отрицательные','Всего'],[(label,x['name'],x['positive'],x['neutral'],x['negative'],x['total']) for label,p in [('А',data['a']),('Б',data['b'])] if p for x in p['aspects']])
        add('Проблемы',['Тип','Характеристика','Уникальных отзывов'],[(label,x['name'],x['reviews']) for label,field in [('Все','problems_all'),('Инфраструктура','problems_infrastructure')] for x in data['a'][field]])
        add('Матрица',['Объект','Территория','Оценок за всё время','Отзывов в выборке','Положительных отзывов','Доля позитива, %','Сектор'],[(x['name'],x['city_name'],x['rating_count'],x['reviews'],x['positive'],x['positive_percent'],matrix_quadrant(x, data['interest_positive_matrix'])) for x in data['interest_positive_matrix']])
        add('Объекты',['Название','Территория','Отзывы','Негативные','Доля негатива, %','Частая проблема'],[(o['object_name'],o['city_name'],o['reviews'],o['negative'],o['negative_percent'],o['main_problem']) for o in data['a']['objects']])
        add('Сравнение периодов',['Характеристика','Период А, %','Период Б, %','Изменение, п.п.'],[(x['name'],x['a_negative_percent'],x['b_negative_percent'],x['delta_pp']) for x in data['comparison']])
    for ws in wb:
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:cell.font=Font(color='FFFFFF',bold=True);cell.fill=PatternFill('solid',fgColor='BE3205')
        for col in ws.columns:
            ws.column_dimensions[get_column_letter(col[0].column)].width=min(60,max(15,max(len(str(c.value or '')) for c in col)+2))
    buf=io.BytesIO();save_literal_workbook(wb,buf);buf.seek(0);return buf
