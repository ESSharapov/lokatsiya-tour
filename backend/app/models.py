from datetime import date, datetime
from sqlalchemy import Date, DateTime, Float, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from .db import Base

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sessions: Mapped[list['Session']] = relationship(back_populates='user', cascade='all, delete-orphan')

class Session(Base):
    __tablename__ = 'sessions'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False), nullable=False)
    user: Mapped[User] = relationship(back_populates='sessions')

class City(Base):
    __tablename__ = 'cities'
    id: Mapped[int] = mapped_column('city_id', Integer, primary_key=True)
    name: Mapped[str] = mapped_column('city_name', String(200), nullable=False)

class Category(Base):
    __tablename__ = 'object_categories'
    id: Mapped[int] = mapped_column('category_id', Integer, primary_key=True)
    name: Mapped[str] = mapped_column('category_name', String(200), nullable=False)

class TouristObject(Base):
    __tablename__ = 'tourist_objects'
    id: Mapped[int] = mapped_column('object_id', Integer, primary_key=True)
    name: Mapped[str] = mapped_column('object_name', String(300), nullable=False)
    city_id: Mapped[int] = mapped_column(ForeignKey('cities.city_id'), nullable=False, index=True)
    category_id: Mapped[int] = mapped_column(ForeignKey('object_categories.category_id'), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(700), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    api_date: Mapped[date] = mapped_column(Date, nullable=False)
    city: Mapped[City] = relationship()
    category: Mapped[Category] = relationship()
    detail: Mapped['ObjectDetail'] = relationship(back_populates='object', uselist=False)

class ObjectDetail(Base):
    __tablename__ = 'object_details'
    object_id: Mapped[int] = mapped_column(ForeignKey('tourist_objects.object_id'), primary_key=True)
    kcr_count: Mapped[int] = mapped_column(Integer, nullable=False)
    auto: Mapped[int] = mapped_column(Integer, nullable=False)
    train: Mapped[int] = mapped_column(Integer, nullable=False)
    plane: Mapped[int] = mapped_column(Integer, nullable=False)
    rating: Mapped[float] = mapped_column(Float, nullable=False)
    rating_count: Mapped[int] = mapped_column(Integer, nullable=False)
    ta_index: Mapped[float] = mapped_column(Float, nullable=False)
    a5a_category: Mapped[str] = mapped_column(String(20), nullable=False)
    object: Mapped[TouristObject] = relationship(back_populates='detail')


class Platform(Base):
    __tablename__ = 'platforms'
    id: Mapped[int] = mapped_column('platform_id', Integer, primary_key=True)
    name: Mapped[str] = mapped_column('platform_name', String(100), nullable=False)

class Review(Base):
    __tablename__ = 'reviews'
    # review_id is only unique WITHIN its object.
    object_id: Mapped[int] = mapped_column(ForeignKey('tourist_objects.object_id'), primary_key=True)
    review_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey('platforms.platform_id'), index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)
    published_at: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    text: Mapped[str] = mapped_column(String(10000), nullable=False, default='')
    sentiment: Mapped[str] = mapped_column(String(60), nullable=False, default='')
