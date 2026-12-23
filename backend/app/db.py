import os
from sqlalchemy import create_engine, URL
from sqlalchemy.orm import sessionmaker, DeclarativeBase

DATABASE_URL = os.getenv('DATABASE_URL')
if not DATABASE_URL and os.getenv('POSTGRES_HOST'):
    DATABASE_URL = URL.create('postgresql+psycopg', username=os.getenv('POSTGRES_USER','tour'), password=os.environ['POSTGRES_PASSWORD'], host=os.environ['POSTGRES_HOST'], port=5432, database=os.getenv('POSTGRES_DB','tour'))
if not DATABASE_URL:
    DATABASE_URL = 'sqlite:///./tour.db'
engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args={'check_same_thread': False} if str(DATABASE_URL).startswith('sqlite') else {})
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
class Base(DeclarativeBase):
    pass


def ensure_query_indexes():
    """Idempotent indexes for date filtering, joins and session revocation."""
    from sqlalchemy import Index, text
    from .models import Review, ReviewDetail, Session, TouristObject
    with engine.begin() as conn:
        if conn.dialect.name == 'postgresql':
            conn.execute(text('SELECT pg_advisory_xact_lock(16052026)'))
        for name, columns in (
            ('ix_reviews_published_at_rc27', (Review.published_at,)),
            ('ix_review_details_review_key_rc27', (ReviewDetail.object_id, ReviewDetail.review_id)),
            ('ix_auth_sessions_user_rc27', (Session.user_id,)),
            ('ix_tourist_objects_city_rc27', (TouristObject.city_id,)),
        ):
            table = columns[0].property.columns[0].table
            index = next((i for i in table.indexes if i.name == name), None)
            if index is None:
                index = Index(name, *columns)
            index.create(conn, checkfirst=True)
