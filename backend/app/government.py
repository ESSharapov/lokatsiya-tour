"""Territorial analytics for the government role, calculated from the imported sample.
Review identity is (object_id, review_id); counts never imply actual visitor traffic.
"""
from collections import Counter, defaultdict
from calendar import monthrange
from datetime import date
import io
from fastapi import HTTPException
from sqlalchemy import select, func
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter
from .models import City, Category, TouristObject, Review
from .analyst_pages import (all_objects, review_rows, detail_rows, valid_range, season_of,
                            all_time_interest_positive_matrix, matrix_quadrant, SEASONS,
                            POSITIVE, NEGATIVE, ASPECT_SENTIMENTS)
from .dynamics import month_starts, MONTHS

PAGES = ('interest-geography', 'priorities', 'sentiment-seasons')
MOODS = {'positive': POSITIVE, 'neutral': 'Нейтральный', 'negative': NEGATIVE, 'mixed': 'Смешанная'}


def pct(num, den):
    return round(100 * num / den, 2) if den else None


def summarize(reviews):
    counts = Counter(r['sentiment'] for r in reviews)
    total = len(reviews)
    return {'reviews': total, **{key: counts[mood] for key, mood in MOODS.items()},
            'positive_percent': pct(counts[POSITIVE], total), 'negative_percent': pct(counts[NEGATIVE], total)}


def territory_matrix(db, objects):
    cities = {o['object_id']: (o['city_id'], o['city_name']) for o in objects}
    grouped = defaultdict(lambda: {'rating_count': 0, 'reviews': 0, 'positive': 0})
    for row in all_time_interest_positive_matrix(db):
        cid, name = cities[row['id']]
        slot = grouped[cid, name]
        for k in ('rating_count', 'reviews', 'positive'):
            slot[k] += row[k]
    result = [{'id': cid, 'name': name, **v, 'positive_percent': pct(v['positive'], v['reviews']),
               'low_sample': v['reviews'] < 10} for (cid, name), v in sorted(grouped.items(), key=lambda x:x[0][1])]
    return [{**r, 'sector': matrix_quadrant(r, result)} for r in result]


def calendar_coverage(db, first, last):
    minimum, maximum = db.execute(select(func.min(Review.published_at), func.max(Review.published_at))).one()
    coverage = []
    for start in month_starts(first, last):
        end = date(start.year, start.month, monthrange(start.year, start.month)[1])
        days = max(0, (min(end,last,maximum)-max(start,first,minimum)).days+1) if minimum and maximum else 0
        coverage.append((start, days))
    return coverage, minimum, maximum


def aggregate(db, objects, first, last, topic=None, characteristic=None, with_details=True):
    ids = [r['object_id'] for r in objects]
    reviews = review_rows(db, ids, first, last)
    coverage, minimum, maximum = calendar_coverage(db, first, last)
    coverage_seasons = Counter()
    for start,days in coverage:
        coverage_seasons[season_of(start)] += days
    by_object = {r['object_id']: r for r in objects}
    by_city = defaultdict(list)
    for obj in objects:
        by_city[obj['city_id']].append(obj)
    city_reviews, city_month, city_season, monthly = defaultdict(list), defaultdict(Counter), defaultdict(Counter), defaultdict(list)
    review_seasons = {}
    for r in reviews:
        cid = by_object[r['object_id']]['city_id']; key = (r['object_id'], r['review_id'])
        month = r['date'].strftime('%Y-%m'); season = season_of(r['date'])
        city_reviews[cid].append(r); city_month[cid][month] += 1; city_season[cid][season] += 1
        monthly[month].append(r); review_seasons[key] = season
    # Sets preserve review/characteristic/sentiment identity across repeated detail rows.
    aspects = defaultdict(lambda: defaultdict(set)); city_aspects = defaultdict(lambda: defaultdict(set))
    city_problems = defaultdict(set); season_problems = defaultdict(set); problem_reviews = defaultdict(set)
    if with_details:
        for r in detail_rows(db, ids, first, last):
            if topic and r['topic'] != topic: continue
            if characteristic and r['characteristic'] != characteristic: continue
            mood = r['sentiment']
            if mood not in ASPECT_SENTIMENTS: continue
            key = (r['object_id'], r['review_id']); cid = by_object[r['object_id']]['city_id']
            name = r['characteristic'] or 'Без характеристики'
            aspects[name][mood].add(key); city_aspects[cid,name][mood].add(key)
            if mood == 'Отрицательная':
                city_problems[cid,name].add(key); problem_reviews[cid].add(key)
                season_problems[name,review_seasons[key]].add(key)
    def aspect_row(name, moods):
        pos,neu,neg = (len(moods[m]) for m in ASPECT_SENTIMENTS)
        total = pos+neu+neg
        return {'name': name, 'positive':pos, 'neutral':neu, 'negative':neg, 'total':total,
                'negative_percent':pct(neg,total)}
    aspect_rows = sorted((aspect_row(n,v) for n,v in aspects.items()), key=lambda x:(-x['total'], x['name']))
    problems = sorted(({'name':r['name'],'reviews':r['negative']} for r in aspect_rows if r['negative']),key=lambda x:(-x['reviews'],x['name']))
    cities = []
    all_ratings = sum(o['rating_count'] for o in objects)
    for cid, obs in by_city.items():
        count = len(obs); summary = summarize(city_reviews[cid]); ratings = sum(o['rating_count'] for o in obs)
        cities.append({'id':cid,'name':obs[0]['city_name'],'objects':count,'ratings':ratings,
                       'rating_share':pct(ratings,all_ratings),'avg_rating':round(sum(o['rating'] for o in obs)/count,2),
                       'latitude':sum(o['latitude'] for o in obs)/count,'longitude':sum(o['longitude'] for o in obs)/count,
                       **summary,'problem_reviews':len(problem_reviews[cid]),
                       'monthly':[{'month':m.strftime('%Y-%m'),'count':city_month[cid][m.strftime('%Y-%m')] if days else None,'observed_days':days} for m,days in coverage],
                       'seasons':[{'season':s,'count':city_season[cid][s] if coverage_seasons[s] else None,
                                   'percent':pct(city_season[cid][s],summary['reviews']) if coverage_seasons[s] else None} for s in SEASONS]})
    cities.sort(key=lambda c:(-c['ratings'],c['name']))
    names = {c['id']:c['name'] for c in cities}
    priority_rows = []
    for (cid,name), values in city_problems.items():
        r = aspect_row(name,city_aspects[cid,name]); total_reviews = len(city_reviews[cid])
        priority_rows.append({'city_id':cid,'city':names[cid],**r,'reviews':len(values),
                              'review_share':pct(len(values),total_reviews)})
    priority_rows.sort(key=lambda r:(-r['reviews'],r['city'],r['name']))
    problem_heatmap = [{'name':c['name'],'values':[len(city_problems[c['id'],p['name']]) if c['reviews'] else None for p in problems]} for c in cities]
    seasonal_problems = [{'name':p['name'],'values':[len(season_problems[p['name'],s]) if coverage_seasons[s] else None for s in SEASONS]} for p in problems]
    days_by_month, counts_by_month = Counter(), Counter()
    month_sentiment = []
    for start,days in coverage:
        label = start.strftime('%Y-%m'); days_by_month[start.month] += days; counts_by_month[start.month] += len(monthly[label])
        stats = summarize(monthly[label]); total = stats['reviews']
        month_sentiment.append({'month':label,'observed_days':days,**stats,**{f'{k}_percent':pct(stats[k],total) for k in MOODS}})
    observed_days = sum(days_by_month.values()); baseline = len(reviews)/observed_days if observed_days else 0
    seasonal = [{'month':MONTHS[m-1], 'count':counts_by_month[m] if days_by_month[m] else None,
                 'observed_days':days_by_month[m],
                 'index':round(100*(counts_by_month[m]/days_by_month[m])/baseline,1) if days_by_month[m] and baseline else None} for m in range(1,13)]
    return {'kpi':summarize(reviews),'cities':cities,'aspects':aspect_rows,'problems':problems,'priority_rows':priority_rows,
            'problem_heatmap':problem_heatmap,'seasonal_problems':seasonal_problems,'seasonality':seasonal,
            'month_sentiment':month_sentiment,'coverage_from':str(minimum) if minimum else None,'coverage_to':str(maximum) if maximum else None}


def government_data(db, page, city_ids=(), category_ids=(), object_ids=(), date_from=date(2025,1,1), date_to=date(2025,12,31), compare_from=None, compare_to=None, topic=None, characteristic=None):
    if page not in PAGES: raise HTTPException(404,'Неизвестный раздел')
    valid_range(date_from,date_to)
    if bool(compare_from) != bool(compare_to): raise HTTPException(422,'Укажите обе даты периода Б')
    if compare_from: valid_range(compare_from,compare_to)
    for model, ids, label in ((City,city_ids,'территория'),(Category,category_ids,'категория'),(TouristObject,object_ids,'объект')):
        if any(db.get(model,id) is None for id in ids): raise HTTPException(422,f'Неизвестная {label}')
    all_rows = all_objects(db)
    selected = [r for r in all_rows if (not city_ids or r['city_id'] in city_ids) and (not category_ids or r['category_id'] in category_ids) and (not object_ids or r['object_id'] in object_ids)]
    a = aggregate(db,selected,date_from,date_to,topic,characteristic,page!='interest-geography')
    b = aggregate(db,selected,compare_from,compare_to,topic,characteristic) if page=='sentiment-seasons' and compare_from else None
    comparison = []
    if b is not None:
        aa={x['name']:x for x in a['aspects']}; bb={x['name']:x for x in b['aspects']}
        for name in sorted(aa.keys() | bb.keys()):
            x,y=aa.get(name),bb.get(name)
            # Same convention as the existing analyst comparison: displayed shares in percentage points.
            comparison.append({'name':name,'a_negative_percent':x['negative_percent'] if x else None,
                               'b_negative_percent':y['negative_percent'] if y else None,
                               'delta_pp':round(y['negative_percent']-x['negative_percent'],2) if x and y and x['total'] and y['total'] else None})
    notes=['Количество оценок Яндекс.Карт — накопительный показатель, не зависит от периода. Отзывы отражают доступную выборку, не фактическую посещаемость.',
           'Средний рейтинг территории — среднее арифметическое рейтингов выбранных объектов. Доля оценок — от всех выбранных территорий.',
           'Маркеры территорий размещены в среднем географическом положении выбранных объектов, а не в официальных центрах населённых пунктов.'] if page=='interest-geography' else [
           'Общая тональность отзывов независима от тематического фильтра; смешанные отзывы учитываются отдельно.',
           'Тональность характеристик: уникальное сочетание отзыва, характеристики и тональности. Частота проблемы: уникальные отзывы с отрицательным упоминанием данной характеристики.']
    notes.append('В справочнике 24 населённых пункта, но объекты представлены в 23 из них. Нижняя Синячиха не имеет объектов в исходной выборке; отсутствие данных не означает отсутствие туристического интереса.')
    if not selected: notes.append('В выбранном сочетании территорий и объектов нет объектов исходной выборки.')
    if page=='priorities': notes += ['Карта показывает отзывы хотя бы с одной отрицательной характеристикой с учётом тематических фильтров. Сумма частот разных проблем может превышать количество отзывов.',
                                   'Матрица территорий использует все накопленные оценки и все доступные отзывы; фильтры на неё не влияют. Серые точки — менее 10 отзывов.',
                                   'Отрицательные упоминания — сигналы для дальнейшего исследования, не подтверждённые нарушения и не оценка потребности в финансировании.']
    if page=='sentiment-seasons': notes += ['Индекс сезонности = 100 × (отзывы за календарный месяц / дни наблюдения месяца) / (все отзывы / дни наблюдения периода А). Дни вне диапазона корпуса исключены. Одинаковые календарные месяцы объединяются.',
                                           'Тепловые карты и временная динамика используют период А; период Б — только для сравнения. Отсутствие наблюдений не равно нулевой доле.']
    return {'page':page,'filters':{'city_ids':list(city_ids),'category_ids':list(category_ids),'object_ids':list(object_ids),'date_from':str(date_from),'date_to':str(date_to),'compare_from':str(compare_from) if compare_from else None,'compare_to':str(compare_to) if compare_to else None,'topic':topic,'characteristic':characteristic},
            'a':a,'b':b,'comparison':comparison,'matrix':territory_matrix(db,all_rows) if page=='priorities' else [],'notes':notes}


def government_workbook(data):
    wb=Workbook(); ws=wb.active; ws.title='Параметры'; ws.append(['Параметр','Значение']);ws.append(['Раздел',data['page']])
    for k,v in data['filters'].items(): ws.append([k,', '.join(map(str,v)) if isinstance(v,list) and v else ('Все' if v is None or v==[] else str(v))])
    for note in data['notes']: ws.append(['Методика',note])
    a=data['a']; ws.append(['Диапазон корпуса с',a['coverage_from']]);ws.append(['Диапазон корпуса по',a['coverage_to']])
    def add(title,columns,rows):
        sheet=wb.create_sheet(title);sheet.append(columns)
        for row in rows:sheet.append(list(row))
    if data['page']=='interest-geography':
        add('Территории',['Территория','Объекты','Оценки за всё время','Отзывы','Средний рейтинг','Позитивные','Доля позитива, %','Негативные','Доля негатива, %','Доля оценок, %'],[(c['name'],c['objects'],c['ratings'],c['reviews'],c['avg_rating'],c['positive'],c['positive_percent'],c['negative'],c['negative_percent'],c['rating_share']) for c in a['cities']])
        add('География',['Территория','Широта','Долгота','Оценки','Отзывы'],[(c['name'],c['latitude'],c['longitude'],c['ratings'],c['reviews']) for c in a['cities']])
        add('Динамика',['Территория','Месяц','Отзывы','Дней наблюдения'],[(c['name'],r['month'],r['count'],r['observed_days']) for c in a['cities'] for r in c['monthly']])
        add('Концентрация',['Территория','Оценки','Доля оценок, %'],[(c['name'],c['ratings'],c['rating_share']) for c in a['cities']])
    elif data['page']=='priorities':
        add('География проблем',['Территория','Широта','Долгота','Отзывы','Негативные отзывы','Доля негатива, %','Отзывы с отрицательными характеристиками'],[(c['name'],c['latitude'],c['longitude'],c['reviews'],c['negative'],c['negative_percent'],c['problem_reviews']) for c in a['cities']])
        add('Проблемы',['Характеристика','Уникальных отзывов'],[(r['name'],r['reviews']) for r in a['problems']])
        add('Матрица',['Территория','Оценки за всё время','Отзывы за всё время','Положительные отзывы','Доля позитива, %','Сектор'],[(r['name'],r['rating_count'],r['reviews'],r['positive'],r['positive_percent'],r['sector']) for r in data['matrix']])
        add('Территории и проблемы',['Территория']+[p['name'] for p in a['problems']],[(r['name'],*r['values']) for r in a['problem_heatmap']])
        add('Сильные и слабые стороны',['Характеристика','Положительные','Нейтральные','Отрицательные','Всего','Доля позитива, %','Доля нейтральных, %','Доля негатива, %'],[(r['name'],r['positive'],r['neutral'],r['negative'],r['total'],pct(r['positive'],r['total']),pct(r['neutral'],r['total']),r['negative_percent']) for r in a['aspects']])
        add('Приоритеты',['Территория','Характеристика','Частота негативных упоминаний','Все наблюдения по характеристике','Доля негатива характеристики, %','Доля отзывов территории с проблемой, %'],[(r['city'],r['name'],r['reviews'],r['total'],r['negative_percent'],r['review_share']) for r in a['priority_rows']])
    else:
        add('Динамика тональности',['Месяц','Отзывы','Позитивные','Нейтральные','Негативные','Смешанные','Позитив, %','Нейтральные, %','Негатив, %','Смешанные, %'],[(r['month'],r['reviews'],*(r[k] for k in MOODS),*(r[k+'_percent'] for k in MOODS)) for r in a['month_sentiment']])
        add('Сезонность',['Календарный месяц','Отзывы','Дни наблюдения','Индекс'],[(r['month'],r['count'],r['observed_days'],r['index']) for r in a['seasonality']])
        add('Территории и сезоны',['Территория','Сезон','Отзывы','Доля, %'],[(c['name'],s['season'],s['count'],s['percent']) for c in a['cities'] for s in c['seasons']])
        add('Проблемы и сезоны',['Характеристика']+SEASONS,[(r['name'],*r['values']) for r in a['seasonal_problems']])
        add('Сравнение восприятия',['Период','Отзывы','Тональность','Количество','Доля, %'],[(label,p['kpi']['reviews'],MOODS[k],p['kpi'][k],pct(p['kpi'][k],p['kpi']['reviews'])) for label,p in [('А',a),('Б',data['b'])] if p for k in MOODS])
        aa={r['name']:r for r in a['aspects']};bb={r['name']:r for r in data['b']['aspects']} if data['b'] else {}
        add('Изменение проблем',['Характеристика','А, негативные','А, наблюдения','А, доля негатива, %','Б, негативные','Б, наблюдения','Б, доля негатива, %','Изменение Б − А, п. п.'],[(r['name'],aa.get(r['name'],{}).get('negative'),aa.get(r['name'],{}).get('total'),r['a_negative_percent'],bb.get(r['name'],{}).get('negative'),bb.get(r['name'],{}).get('total'),r['b_negative_percent'],r['delta_pp']) for r in data['comparison']])
    for sheet in wb:
        sheet.freeze_panes='A2';sheet.auto_filter.ref=sheet.dimensions
        for cell in sheet[1]:cell.font=Font(color='FFFFFF',bold=True);cell.fill=PatternFill('solid',fgColor='BE3205')
        for col in sheet.columns:
            sheet.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(15,max(len(str(c.value if c.value is not None else '')) for c in col)+2))
    out=io.BytesIO();wb.save(out);out.seek(0);return out
