"""Idempotent CSV import. Flush parents before children to satisfy FK constraints."""
import csv
from datetime import datetime
from pathlib import Path
from sqlalchemy import select, func, text
from .db import Base, engine, SessionLocal
from .models import City, Category, TouristObject, ObjectDetail, Platform, Review, ReviewDetail, AdminState

DIR = Path(__file__).resolve().parent.parent / 'data'

def rows(name):
    with (DIR / name).open(encoding='utf-8-sig', newline='') as f:
        yield from csv.DictReader(f, delimiter=';')

def upsert(db, cls, pk, values):
    old = db.get(cls, pk)
    if old is None:
        db.add(cls(**values))
    else:
        for k, v in values.items():
            setattr(old, k, v)

def import_all():
    Base.metadata.create_all(engine)
    counts = {}
    with SessionLocal.begin() as db:
        # Serialize first-run imports in PostgreSQL: prevents two backend instances
        # from inserting the same IDs concurrently. Never drop user tables.
        if db.bind.dialect.name == 'postgresql':
            db.execute(text('SELECT pg_advisory_xact_lock(16052026)'))
        if db.get(AdminState, "data_updated_at"):
            return {cls.__tablename__: db.scalar(select(func.count()).select_from(cls)) for cls in (City,Category,Platform,TouristObject,ObjectDetail,Review,ReviewDetail)}
        expected = ((City,24),(Category,6),(Platform,3),(TouristObject,50),
                    (ObjectDetail,50),(Review,4524),(ReviewDetail,13544))
        if all(db.scalar(select(func.count()).select_from(cls)) == n for cls,n in expected):
            return {cls.__tablename__: n for cls,n in expected}
        for filename, cls, pkname, cols in [
            ('cities.csv', City, 'city_id', ('city_id', 'city_name')),
            ('object_category.csv', Category, 'category_id', ('category_id', 'category_name')),
            ('platforms.csv', Platform, 'platform_id', ('platform_id', 'platform_name')),
        ]:
            items = list(rows(filename))
            for row in items:
                val = {c: int(row[c]) if c.endswith('_id') else row[c] for c in cols}
                upsert(db, cls, val[pkname], val)
            db.flush()
            counts[cls.__tablename__] = len(items)
        objs = list(rows('objects.csv'))
        for row in objs:
            val = dict(object_id=int(row['object_id']), object_name=row['object_name'], city_id=int(row['city_id']), category_id=int(row['category_id']), address=row['address'], latitude=float(row['latitude'].replace(',','.')), longitude=float(row['longitude'].replace(',','.')))
            upsert(db, TouristObject, val['object_id'], val)
        db.flush()
        counts['tourist_objects'] = len(objs)
        details = list(rows('object_detail.csv'))
        for row in details:
            val = dict(object_id=int(row['object_id']), rating=float(row['rating'].replace(',','.')), rating_count=int(row['rating_count']))
            upsert(db, ObjectDetail, val['object_id'], val)
        db.flush()
        counts['object_details'] = len(details)
        revs = list(rows('reviews.csv'))
        # Composite PK: review_id is only unique within object_id.
        for row in revs:
            key = (int(row['object_id']), int(row['review_id']))
            date_text = row.get('datetime','').strip()
            val = dict(object_id=key[0], review_id=key[1], platform_id=int(row['platform_id']), rating=int(row['review_rating']) if row.get('review_rating') else None, published_at=datetime.strptime(date_text,'%d.%m.%Y').date() if date_text else None, text=row.get('review_text'), sentiment=row.get('semantic_type'))
            upsert(db, Review, key, val)
        db.flush()
        counts['reviews'] = len(revs)
        details = list(rows('review_detail.csv'))
        for row in details:
            val = dict(review_detail_id=int(row['review_detail_id']), object_id=int(row['object_id']),
                       review_id=int(row['review_id']), topic=row['topic'],
                       characteristic=row.get('characteristic'), aspect_sentiment=row.get('aspect_sentiment'))
            upsert(db, ReviewDetail, val['review_detail_id'], val)
        db.flush()
        counts['review_details'] = len(details)
        db.add(AdminState(key='data_updated_at',value=datetime.utcnow().isoformat()+'Z'))
    return counts

if __name__ == '__main__':
    print(import_all())
