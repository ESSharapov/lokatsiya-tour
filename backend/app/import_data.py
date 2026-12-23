"""Import source CSV tables in foreign-key-safe order. Usage: python -m app.import_data."""
import csv
from datetime import date, datetime
from pathlib import Path
from sqlalchemy import inspect
from .db import Base, SessionLocal, engine
from .models import Category, City, ObjectDetail, TouristObject, Platform, Review

DATA = Path(__file__).resolve().parents[1] / 'data'

def rows(filename: str):
    with (DATA / filename).open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file, delimiter=';'))

def parse_data():
    cities = [City(id=int(r['city_id']), name=r['city_name']) for r in rows('cities.csv')]
    categories = [Category(id=int(r['category_id']), name=r['category_name']) for r in rows('object_category.csv')]
    objects = [TouristObject(id=int(r['object_id']), name=r['object_name'], city_id=int(r['city_id']),
               category_id=int(r['category_id']), address=r['address'], latitude=float(r['latitude']),
               longitude=float(r['longitude']), api_date=date.fromisoformat(r['api_date'])) for r in rows('objects.csv')]
    details = [ObjectDetail(object_id=int(r['object_id']), kcr_count=int(r['kcr_count']),
               auto=int(r['auto']), train=int(r['train']), plane=int(r['plane']),
               rating=float(r['rating'].replace(',', '.')), rating_count=int(r['rating_count']),
               ta_index=float(r['ta_index'].replace(',', '.')), a5a_category=r['a5a_category'])
               for r in rows('object_detail.csv')]
    def unique(values, key, label):
        keys = [key(v) for v in values]
        if len(set(keys)) != len(keys):
            raise ValueError(f'Повторяющийся идентификатор: {label}')
    for items, name in [(cities,'cities'),(categories,'categories'),(objects,'objects'),(details,'details')]:
        unique(items, lambda item:item.id if hasattr(item,'id') else item.object_id, name)
    city_ids = {c.id for c in cities}
    category_ids = {c.id for c in categories}
    object_ids = {o.id for o in objects}
    if any(o.city_id not in city_ids or o.category_id not in category_ids for o in objects):
        raise ValueError('Некорректная ссылка на справочник города/категории')
    if {d.object_id for d in details} != object_ids:
        raise ValueError('Состав object_detail не совпадает с objects')
    platforms = [Platform(id=int(r['platform_id']), name=r['platform_name']) for r in rows('platforms.csv')]
    reviews = [Review(object_id=int(r['object_id']), review_id=int(r['review_id']),
               platform_id=int(r['platform_id']), rating=int(r['review_rating']),
               published_at=datetime.strptime(r['datetime'], '%d.%m.%Y').date(),
               text=r['review_text'], sentiment=r['semantic_type']) for r in rows('reviews.csv')]
    unique(platforms, lambda x: x.id, 'platforms')
    unique(reviews, lambda x: (x.object_id, x.review_id), 'reviews composite key')
    platform_ids = {p.id for p in platforms}
    if any(r.object_id not in object_ids or r.platform_id not in platform_ids for r in reviews):
        raise ValueError('Некорректная ссылка reviews на объекты или платформы')
    return cities, categories, objects, details, platforms, reviews

def import_all():
    cities, categories, objects, details, platforms, reviews = parse_data()  # validate before changing DB
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        # Upsert by primary key; do not touch users/sessions. All changes one transaction.
        for items in (cities, categories, objects, details, platforms, reviews):
            for item in items:
                existing = db.get(type(item), (item.object_id, item.review_id) if isinstance(item, Review) else item.id if hasattr(item,'id') else item.object_id)
                if existing is None:
                    db.add(item)
                else:
                    for attribute in inspect(type(item)).column_attrs:
                        if not any(column.primary_key for column in attribute.columns):
                            setattr(existing, attribute.key, getattr(item, attribute.key))
            # Persist this dependency level before inserting rows that reference it.
            # Without this flush, SQLAlchemy may INSERT reviews before tourist_objects
            # because Review has no mapped relationship to TouristObject.
            db.flush()
    return {'cities': len(cities), 'categories': len(categories), 'objects': len(objects), 'details': len(details), 'platforms': len(platforms), 'reviews': len(reviews)}

if __name__ == '__main__':
    print(import_all())
