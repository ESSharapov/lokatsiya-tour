"""Import the four CSV tables needed for iteration 2. Usage: python -m app.import_data."""
import csv
from datetime import date
from pathlib import Path
from sqlalchemy import inspect
from .db import Base, SessionLocal, engine
from .models import Category, City, ObjectDetail, TouristObject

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
    return cities, categories, objects, details

def import_all():
    cities, categories, objects, details = parse_data()  # validate before changing DB
    Base.metadata.create_all(bind=engine)
    with SessionLocal.begin() as db:
        # Upsert by primary key; do not touch users/sessions. All changes one transaction.
        for items in (cities, categories, objects, details):
            for item in items:
                existing = db.get(type(item), item.id if hasattr(item,'id') else item.object_id)
                if existing is None:
                    db.add(item)
                else:
                    for attribute in inspect(type(item)).column_attrs:
                        if not any(column.primary_key for column in attribute.columns):
                            setattr(existing, attribute.key, getattr(item, attribute.key))
        db.flush()
    return {'cities': len(cities), 'categories': len(categories), 'objects': len(objects), 'details': len(details)}

if __name__ == '__main__':
    print(import_all())
