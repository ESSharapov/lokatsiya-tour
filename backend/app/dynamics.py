"""Territory dynamics from the observed review sample; no visitation claims."""
import io
from collections import Counter, defaultdict
from calendar import monthrange
from datetime import date, datetime, timedelta
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from .models import Review, ReviewDetail, TouristObject, City

router = APIRouter()
MONTHS = ['Январь','Февраль','Март','Апрель','Май','Июнь','Июль','Август','Сентябрь','Октябрь','Ноябрь','Декабрь']


def month_starts(first, last):
    year, month = first.year, first.month
    while (year, month) <= (last.year, last.month):
        yield date(year, month, 1)
        month += 1
        if month == 13:
            year, month = year + 1, 1


def territory_data(db: Session, city_a=None, city_b=None, date_from=date(2025,1,1), date_to=date(2025,12,31)):
    if date_from > date_to:
        raise HTTPException(422, 'Дата начала должна быть не позже даты окончания')
    if (date_to-date_from).days > 3650:
        raise HTTPException(422, 'Максимальный интервал — 10 лет')
    if city_a is not None and city_b == city_a:
        raise HTTPException(422, 'Выберите разные территории')
    selected = [city_a] + ([city_b] if city_b is not None else [])
    cities = {c.city_id:c.city_name for c in db.scalars(select(City)).all()}
    for key in selected:
        if key is not None and key not in cities:
            raise HTTPException(422, 'Неизвестный населённый пункт')
    global_min, global_max = db.execute(select(func.min(Review.published_at),func.max(Review.published_at))).one()
    if not global_min or not global_max:
        raise HTTPException(503, 'Нет импортированных отзывов')
    observed_start = max(date_from, global_min)
    observed_end = min(date_to, global_max)
    months = list(month_starts(date_from,date_to))
    series = []
    all_topics = set()
    for index, city_id in enumerate(selected):
        stmt = select(Review.object_id, Review.review_id, Review.published_at).join(
            TouristObject,TouristObject.object_id == Review.object_id
        ).where(Review.published_at >= date_from, Review.published_at <= date_to)
        if city_id is not None:
            stmt = stmt.where(TouristObject.city_id == city_id)
        rows = db.execute(stmt).all()
        by_month = Counter((r.published_at.year,r.published_at.month) for r in rows)
        included = {(r.object_id,r.review_id) for r in rows}
        # Distinct review-topic pairs, not the number of aspect records.
        topics = Counter()
        if included:
            detail_stmt = select(ReviewDetail.object_id,ReviewDetail.review_id,ReviewDetail.topic).join(
                Review, (Review.object_id==ReviewDetail.object_id)&(Review.review_id==ReviewDetail.review_id)
            ).join(TouristObject,TouristObject.object_id==Review.object_id).where(
                Review.published_at>=date_from,Review.published_at<=date_to
            )
            if city_id is not None:
                detail_stmt=detail_stmt.where(TouristObject.city_id==city_id)
            distinct_pairs = {(r.object_id,r.review_id,r.topic) for r in db.execute(detail_stmt)}
            topics = Counter(t for _,__,t in distinct_pairs)
        all_topics.update(topics)
        points=[]
        month_daily_rates=defaultdict(lambda: {'count':0,'days':0})
        for start in months:
            last=date(start.year,start.month,monthrange(start.year,start.month)[1])
            lo=max(start,observed_start)
            hi=min(last,observed_end)
            days=max(0,(hi-lo).days+1)
            count=by_month[(start.year,start.month)]
            if days:
                month_daily_rates[start.month]['count']+=count
                month_daily_rates[start.month]['days']+=days
            points.append({'month':start.strftime('%Y-%m'), 'count':count, 'observed_days':days})
        observed_days=sum(v['days'] for v in month_daily_rates.values())
        total=sum(v['count'] for v in month_daily_rates.values())
        baseline=total/observed_days if observed_days else 0
        seasonal=[]
        for m in range(1,13):
            slot=month_daily_rates.get(m)
            rate=(slot['count']/slot['days']) if slot and slot['days'] else None
            idx=round(100*rate/baseline,1) if rate is not None and baseline else None
            seasonal.append({'month_number':m,'month':MONTHS[m-1], 'count':slot['count'] if slot else 0,
                             'observed_days':slot['days'] if slot else 0,'index':idx})
        valid=[x for x in seasonal if x['index'] is not None]
        maximum=max(valid,key=lambda x:x['index']) if valid else None
        minimum=min(valid,key=lambda x:x['index']) if valid else None
        series.append({'id':'a' if index==0 else 'b', 'city_id':city_id,'name':cities.get(city_id,'Вся область'),
                       'total_reviews':len(rows),'monthly':points,'seasonality':seasonal,
                       'max_month': maximum['month'] if maximum else None,
                       'max_index': maximum['index'] if maximum else None,
                       'min_month': minimum['month'] if minimum else None,
                       'min_index': minimum['index'] if minimum else None,
                       'topics':topics})
    comparison=[]
    for topic in sorted(all_topics):
        item={'topic':topic}
        for part in series:
            count=part['topics'].get(topic,0)
            item[part['id']+'_count']=count
            item[part['id']+'_percent']=round(100*count/part['total_reviews'],2) if part['total_reviews'] else 0
        comparison.append(item)
    for part in series:
        part['topics']=[{'name':topic,'reviews':part['topics'].get(topic,0),
                         'percent':round(100*part['topics'].get(topic,0)/part['total_reviews'],2) if part['total_reviews'] else 0} for topic in sorted(all_topics)]
    messages=[]
    if date_from<global_min or date_to>global_max:
        messages.append(f'Часть выбранного периода вне диапазона опубликованных отзывов ({global_min} — {global_max}); дни за пределами диапазона исключены из индекса.')
    if not series[0]['total_reviews']:
        messages.append('Для основной территории в выбранном периоде нет отзывов; сезонность не вычисляется.')
    messages.append('Активность основана на собранных отзывах и не измеряет туристический поток. Индекс рассчитывается по среднему числу отзывов в день в пределах выбранного периода; для коротких интервалов он не характеризует устойчивую многолетнюю сезонность.')
    return {'date_from':str(date_from),'date_to':str(date_to),'coverage_from':str(global_min), 'coverage_to':str(global_max),
            'series':series,'comparison':comparison,'warnings':messages,
            'method':'Индекс = 100 × (отзывов за календарный месяц / наблюдаемых дней этого месяца) / (всего отзывов / наблюдаемых дней выбранного периода). При нескольких годах одинаковые календарные месяцы объединяются. Отзывы в месяцы без данных не добавляются.'}


def make_dynamics_workbook(data):
    wb=Workbook(); summary=wb.active;summary.title='Параметры'
    summary.append(['Параметр','Значение'])
    summary.append(['Сформировано',datetime.now().strftime('%d.%m.%Y %H:%M')])
    for k,label in [('date_from','Период с'),('date_to','Период по'),('coverage_from','Отзывы доступны с'),('coverage_to','Отзывы доступны по'),('method','Методика сезонности')]:
        summary.append([label,data[k]])
    for part in data['series']:
        summary.append([part['name']+' — отзывов',part['total_reviews']])
    for warning in data['warnings']:summary.append(['Примечание',warning])
    sheet=wb.create_sheet('Динамика');sheet.append(['Территория','Месяц','Количество отзывов','Дней наблюдения'])
    for part in data['series']:
        for x in part['monthly']:sheet.append([part['name'],x['month'],x['count'],x['observed_days']])
    sheet=wb.create_sheet('Сезонность');sheet.append(['Территория','Календарный месяц','Количество отзывов','Дней наблюдения','Индекс, %'])
    for part in data['series']:
        for x in part['seasonality']:sheet.append([part['name'],x['month'],x['count'],x['observed_days'],x['index']])
    sheet=wb.create_sheet('Тематики');sheet.append(['Тема','Территория','Уникальных отзывов с темой','Доля отзывов, %'])
    for part in data['series']:
        for x in part['topics']:sheet.append([x['name'],part['name'],x['reviews'],x['percent']])
    for ws in wb:
        ws.freeze_panes='A2';ws.auto_filter.ref=ws.dimensions
        for cell in ws[1]:cell.font=Font(color='FFFFFF',bold=True);cell.fill=PatternFill('solid',fgColor='BE3205')
        for col in ws.columns:
            letter=get_column_letter(col[0].column)
            ws.column_dimensions[letter].width=min(max(16,max(len(str(c.value or '')) for c in col)+2),65)
    stream=io.BytesIO();wb.save(stream);stream.seek(0);return stream
