"""Investor views: descriptive evidence, not a financial valuation."""
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import median, pstdev, mean
from fastapi import HTTPException
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
import io
from .excel_safety import save_literal_workbook
from .models import City, Category, TouristObject
from .analyst_pages import (all_objects, review_rows, detail_rows, valid_range, season_of,
    SEASONS, ASPECT_SENTIMENTS, all_time_interest_positive_matrix, matrix_quadrant)
from .government import calendar_coverage, pct, summarize
from .dynamics import MONTHS

PAGES=('location-trends','object-seasons','potential')

def investor_data(db,page,city_a=None,city_b=None,category_ids=(),object_ids=(),season='Все',date_from=date(2025,1,1),date_to=date(2025,12,31),topic=None,characteristic=None):
    if page not in PAGES: raise HTTPException(404,'Неизвестный раздел')
    valid_range(date_from,date_to)
    if season not in ['Все']+SEASONS: raise HTTPException(422,'Неизвестный сезон')
    if city_a is not None and city_a==city_b: raise HTTPException(422,'Выберите разные территории')
    for model,ids in ((City,[x for x in (city_a,city_b) if x is not None]),(Category,category_ids),(TouristObject,object_ids)):
        if any(db.get(model,x) is None for x in ids): raise HTTPException(422,'Неизвестное значение фильтра')
    all_rows=all_objects(db,categories=category_ids)
    def select(city): return [o for o in all_rows if (city is None or o['city_id']==city) and (not object_ids or o['object_id'] in object_ids)]
    coverage,minimum,maximum=calendar_coverage(db,date_from,date_to)
    days=Counter(); season_days=Counter()
    for m,d in coverage: days[m.month]+=d;season_days[season_of(m)]+=d
    notes=['Количество оценок — накопленный показатель Яндекс.Карт, не зависит от периода и сезона. Отзывы отражают доступную выборку, не фактическую посещаемость.']
    data={'page':page,'filters':dict(city_a=city_a,city_b=city_b,category_ids=list(category_ids),object_ids=list(object_ids),season=season,date_from=str(date_from),date_to=str(date_to),topic=topic,characteristic=characteristic),'notes':notes}
    if page=='location-trends':
        n_days=(date_to-date_from).days+1
        prev_to=date_from-timedelta(days=1);prev_from=prev_to-timedelta(days=n_days-1)
        comparable=bool(minimum and maximum and minimum<=prev_from and date_to<=maximum)
        def series(city,label):
            objects=select(city);ids=[o['object_id'] for o in objects];reviews=review_rows(db,ids,date_from,date_to)
            before=len(review_rows(db,ids,prev_from,prev_to)) if comparable else None
            monthly=Counter(r['date'].strftime('%Y-%m') for r in reviews)
            themes=defaultdict(set)
            for r in detail_rows(db,ids,date_from,date_to):
                themes[r['topic']].add((r['object_id'],r['review_id']))
            return {'label':label,'name':db.get(City,city).city_name if city is not None else 'Вся область','objects':objects,'ratings':sum(o['rating_count'] for o in objects),'avg_rating':round(mean(o['rating'] for o in objects),2) if objects else None,**summarize(reviews),'previous_reviews':before,'growth':round(100*(len(reviews)-before)/before,2) if before else None,'monthly':[{'month':m.strftime('%Y-%m'),'count':monthly[m.strftime('%Y-%m')] if d else None,'days':d} for m,d in coverage],'themes':[{'name':t,'count':len(v),'percent':pct(len(v),len(reviews))} for t,v in sorted(themes.items())]}
        series_rows=[series(city_a,'А')]+([series(city_b,'Б')] if city_b is not None else [])
        # Materialize zero/unknown theme cells so Excel and the grouped chart use identical values.
        names=sorted({t['name'] for r in series_rows for t in r['themes']})
        for r in series_rows:
            by_name={t['name']:t for t in r['themes']}
            r['themes']=[by_name.get(n,{'name':n,'count':0,'percent':pct(0,r['reviews'])}) for n in names]
        data.update(series=series_rows,previous_from=str(prev_from),previous_to=str(prev_to))
        notes.extend(['Темы: уникальные отзывы с упоминанием темы / все отзывы территории. Сумма долей может превышать 100%.','Рост отзывов сравнивается с непосредственно предшествующим периодом той же длительности. Если нет полного покрытия корпуса или база равна нулю, изменение не рассчитывается.','При выборе всей области и отдельного населённого пункта выборки пересекаются.'])
        return data
    objects=select(city_a);ids=[o['object_id'] for o in objects];reviews=review_rows(db,ids,date_from,date_to)
    by_object=defaultdict(list)
    for r in reviews:by_object[r['object_id']].append(r)
    if page=='object-seasons':
        categories=defaultdict(lambda:{'ratings':0,'reviews':0,'objects':0});rows=[];counts=Counter(r['date'].month for r in reviews)
        total_days=sum(days.values());baseline=len(reviews)/total_days if total_days else 0
        # All twelve calendar months must be covered by at least a continuous year of corpus dates.
        full_year=bool(minimum and maximum and (min(date_to,maximum)-max(date_from,minimum)).days+1>=365 and all(days[m] for m in range(1,13)))
        for o in objects:
            rr=by_object[o['object_id']];selected=sum(season=='Все' or season_of(r['date'])==season for r in rr);sc=Counter(season_of(r['date']) for r in rr);mc=Counter(r['date'].month for r in rr)
            rates=[mc[m]/days[m] for m in range(1,13)] if full_year else []
            cv=pstdev(rates)/mean(rates) if rates and mean(rates)>0 else None
            rows.append({**o,'reviews':selected,'all_reviews':len(rr),'cv':cv,'seasons':[{'season':s,'count':sc[s] if season_days[s] else None,'percent':pct(sc[s],len(rr)) if season_days[s] else None} for s in SEASONS]})
            c=categories[o['category_name']];c['objects']+=1;c['ratings']+=o['rating_count'];c['reviews']+=selected
        matrix=[{k:r[k] for k in ('object_id','object_name','rating_count','all_reviews','cv')} for r in rows if r['cv'] is not None and r['rating_count']>0]
        if matrix:
            mx=median(r['cv'] for r in matrix);my=median(r['rating_count'] for r in matrix)
            for r in matrix:r['sector']=('Сезонные лидеры' if r['cv']>=mx else 'Устойчивые') if r['rating_count']>=my else ('Нестабильные' if r['cv']>=mx else 'Нишевые')
        data.update(objects=rows,categories=[{'name':k,**v} for k,v in sorted(categories.items())],matrix=matrix,full_year=full_year,seasonality=[{'month':MONTHS[m-1],'count':counts[m] if days[m] else None,'days':days[m],'index':round(100*counts[m]/days[m]/baseline,2) if days[m] and baseline else None} for m in range(1,13)])
        notes.extend(['Сезонный фильтр влияет на рейтинги по отзывам, но не на месячный профиль, тепловую карту и матрицу. Индекс = 100 × дневная интенсивность календарного месяца / дневная интенсивность всего периода.','Матрица: по вертикали накопленные оценки, по горизонтали коэффициент вариации дневной интенсивности 12 календарных месяцев (стандартное отклонение / среднее). Необходим охват не менее 365 дней и всех месяцев; объекты без отзывов не классифицируются. Медианы по выбранным объектам с данными.'])
        return data
    by_id={o['object_id']:o for o in objects};aspects=defaultdict(lambda:defaultdict(set));obj_aspects=defaultdict(lambda:defaultdict(set));cat_neg=defaultdict(set)
    for r in detail_rows(db,ids,date_from,date_to):
        if topic and r['topic']!=topic or characteristic and r['characteristic']!=characteristic:continue
        mood=r['sentiment'];name=r['characteristic'] or 'Без характеристики';key=(r['object_id'],r['review_id'])
        if mood not in ASPECT_SENTIMENTS:continue
        aspects[name][mood].add(key);obj_aspects[r['object_id']][name,mood].add(key)
        if mood=='Отрицательная':cat_neg[by_id[r['object_id']]['category_name'],name].add(key)
    aspect_rows=[]
    for name,moods in sorted(aspects.items()):
        pos,neu,neg=(len(moods[m]) for m in ASPECT_SENTIMENTS);total=pos+neu+neg
        aspect_rows.append(dict(name=name,positive=pos,neutral=neu,negative=neg,total=total,frequency=len(set().union(*moods.values())),negative_percent=pct(neg,total)))
    if aspect_rows:
        mx=median(r['negative_percent'] for r in aspect_rows);my=median(r['frequency'] for r in aspect_rows)
        for r in aspect_rows:r['sector']=('Приоритетные проблемы' if r['negative_percent']>=mx else 'Мало негатива') if r['frequency']>=my else ('Локальные проблемы' if r['negative_percent']>=mx else 'Второстепенные')
    matrix=all_time_interest_positive_matrix(db)
    for r in matrix:r['sector']=matrix_quadrant(r,matrix)
    def top(oid,mood):
        candidates=[(name,len(v)) for (name,m),v in obj_aspects[oid].items() if m==mood and v]
        return ', '.join(f'{name} ({n})' for name,n in sorted(candidates,key=lambda x:(-x[1],x[0]))[:3])
    problems=sorted([r for r in aspect_rows if r['negative']],key=lambda r:(-r['negative'],r['name']))
    data.update(matrix=matrix,aspects=aspect_rows,heat_columns=[r['name'] for r in problems],heatmap=[{'name':cat,'values':[len(cat_neg[cat,r['name']]) for r in problems]} for cat in sorted({o['category_name'] for o in objects})],objects=[{**o,**summarize(by_object[o['object_id']]),'strengths':top(o['object_id'],'Положительная'),'problems':top(o['object_id'],'Отрицательная')} for o in objects])
    notes.extend(['Матрица интереса и позитива использует все объекты и все отзывы независимо от фильтров. Остальные визуализации учитывают выбранные объекты и период.','Частота характеристики — уникальные отзывы с её упоминанием; доля негатива — отрицательные наблюдения среди уникальных сочетаний отзыва, характеристики и тональности. Границы секторов — медианы.','Недостатки и преимущества — сигналы для дополнительного исследования, а не оценка финансовой привлекательности или платёжеспособного спроса.'])
    return data


def investor_workbook(data):
    wb=Workbook();ws=wb.active;ws.title='Параметры';ws.append(['Параметр','Значение']);ws.append(['Раздел',data['page']])
    for k,v in data['filters'].items():ws.append([k,', '.join(map(str,v)) if isinstance(v,list) else v])
    for n in data['notes']:ws.append(['Методика',n])
    def add(title,columns,rows):
        s=wb.create_sheet(title);s.append(columns)
        for r in rows:s.append(list(r))
    if data['page']=='location-trends':
        ss=data['series'];ws.append(['Предыдущий период с',data['previous_from']]);ws.append(['Предыдущий период по',data['previous_to']])
        add('Сравнение территорий',['Выборка','Территория','Объекты','Оценки','Отзывы','Предыдущие отзывы','Рост, %','Средний рейтинг','Доля позитива, %'],[(s['label'],s['name'],len(s['objects']),s['ratings'],s['reviews'],s['previous_reviews'],s['growth'],s['avg_rating'],s['positive_percent']) for s in ss])
        add('Динамика',['Выборка','Территория','Месяц','Отзывы','Дни'],[(s['label'],s['name'],r['month'],r['count'],r['days']) for s in ss for r in s['monthly']])
        add('География',['Выборка','Объект','Территория','Широта','Долгота','Оценки'],[(s['label'],o['object_name'],o['city_name'],o['latitude'],o['longitude'],o['rating_count']) for s in ss for o in s['objects']])
        add('Тематики',['Выборка','Тема','Отзывы','Доля, %'],[(s['label'],r['name'],r['count'],r['percent']) for s in ss for r in s['themes']])
    elif data['page']=='object-seasons':
        add('Категории',['Категория','Объекты','Оценки','Отзывы'],[(r['name'],r['objects'],r['ratings'],r['reviews']) for r in data['categories']])
        add('Объекты',['Объект','Территория','Категория','Оценки','Отзывы по фильтру'],[(r['object_name'],r['city_name'],r['category_name'],r['rating_count'],r['reviews']) for r in data['objects']])
        add('Сезонность',['Месяц','Отзывы','Дни','Индекс'],[(r['month'],r['count'],r['days'],r['index']) for r in data['seasonality']])
        add('Объекты и сезоны',['Объект','Сезон','Отзывы','Доля, %'],[(r['object_name'],s['season'],s['count'],s['percent']) for r in data['objects'] for s in r['seasons']])
        add('Матрица сезонности',['Объект','Оценки','Отзывы за период','Коэффициент вариации','Сектор'],[(r['object_name'],r['rating_count'],r['all_reviews'],r['cv'],r['sector']) for r in data['matrix']])
    else:
        add('Характеристики',['Характеристика','Положительные','Нейтральные','Отрицательные','Всего наблюдений','Уникальные отзывы','Доля негатива, %','Сектор'],[(r['name'],r['positive'],r['neutral'],r['negative'],r['total'],r['frequency'],r['negative_percent'],r['sector']) for r in data['aspects']])
        add('Матрица интереса',['Объект','Территория','Оценки','Отзывы','Положительные','Доля позитива, %','Сектор'],[(r['name'],r['city_name'],r['rating_count'],r['reviews'],r['positive'],r['positive_percent'],r['sector']) for r in data['matrix']])
        add('Категории и проблемы',['Категория']+data['heat_columns'],[(r['name'],*r['values']) for r in data['heatmap']])
        add('Направления развития',['Объект','Территория','Оценки','Отзывы','Доля позитива, %','Сильные стороны','Проблемы'],[(r['object_name'],r['city_name'],r['rating_count'],r['reviews'],r['positive_percent'],r['strengths'],r['problems']) for r in data['objects']])
    for s in wb:
        s.freeze_panes='A2';s.auto_filter.ref=s.dimensions
        for c in s[1]:c.font=Font(color='FFFFFF',bold=True);c.fill=PatternFill('solid',fgColor='BE3205')
        for col in s.columns:s.column_dimensions[get_column_letter(col[0].column)].width=min(65,max(15,max(len(str(c.value or '')) for c in col)+2))
        for row in s.iter_rows(min_row=2):
            for c in row:c.alignment=Alignment(wrap_text=True,vertical='top')
    out=io.BytesIO();save_literal_workbook(wb,out);out.seek(0);return out
