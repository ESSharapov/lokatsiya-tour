from datetime import datetime
from sqlalchemy import ForeignKey, String, Integer, Float, Date, DateTime, Text
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

class User(Base):
    __tablename__ = 'users'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    email: Mapped[str] = mapped_column(String(320), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(100))

class Session(Base):
    __tablename__ = 'auth_sessions_v14'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=False))

class City(Base):
    __tablename__ = 'cities'
    city_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    city_name: Mapped[str] = mapped_column(String(200))

class Category(Base):
    __tablename__ = 'object_categories'
    category_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    category_name: Mapped[str] = mapped_column(String(200))

class TouristObject(Base):
    __tablename__ = 'tourist_objects'
    object_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    object_name: Mapped[str] = mapped_column(String(255))
    city_id: Mapped[int] = mapped_column(ForeignKey('cities.city_id'))
    category_id: Mapped[int] = mapped_column(ForeignKey('object_categories.category_id'))
    address: Mapped[str | None] = mapped_column(String(500), nullable=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)

class ObjectDetail(Base):
    __tablename__ = 'object_details'
    object_id: Mapped[int] = mapped_column(ForeignKey('tourist_objects.object_id'), primary_key=True)
    rating: Mapped[float] = mapped_column(Float)
    rating_count: Mapped[int] = mapped_column(Integer)

class Platform(Base):
    __tablename__ = 'platforms'
    platform_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_name: Mapped[str] = mapped_column(String(100))

class Review(Base):
    __tablename__ = 'reviews'
    object_id: Mapped[int] = mapped_column(ForeignKey('tourist_objects.object_id'), primary_key=True)
    review_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    platform_id: Mapped[int] = mapped_column(ForeignKey('platforms.platform_id'))
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)
    published_at: Mapped[datetime | None] = mapped_column(Date, nullable=True)
    text: Mapped[str | None] = mapped_column(Text, nullable=True)
    sentiment: Mapped[str | None] = mapped_column(String(100), nullable=True)

class ReviewDetail(Base):
    __tablename__ = 'review_details'
    review_detail_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    object_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    review_id: Mapped[int] = mapped_column(Integer, nullable=False)
    topic: Mapped[str] = mapped_column(String(255), nullable=False)
    characteristic: Mapped[str | None] = mapped_column(String(255), nullable=True)
    aspect_sentiment: Mapped[str | None] = mapped_column(String(100), nullable=True)
