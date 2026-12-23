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

class UserBlock(Base):
    __tablename__ = 'admin_user_blocks'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)

class AdminEvent(Base):
    __tablename__ = 'admin_events'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actor: Mapped[str] = mapped_column(String(320))
    action: Mapped[str] = mapped_column(String(100))
    status: Mapped[str] = mapped_column(String(30))
    detail: Mapped[str] = mapped_column(Text)

class AdminState(Base):
    __tablename__ = 'admin_state'
    key: Mapped[str] = mapped_column(String(100), primary_key=True)
    value: Mapped[str] = mapped_column(Text)

class DataBackup(Base):
    __tablename__ = 'admin_data_backups'
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    actor: Mapped[str] = mapped_column(String(320))
    payload: Mapped[str] = mapped_column(Text)

class PasswordReset(Base):
    __tablename__ = 'admin_password_resets'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id', ondelete='CASCADE'), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime)
