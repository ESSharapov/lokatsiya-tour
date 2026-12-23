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
