import re
from pydantic import BaseModel, ConfigDict, Field, field_validator
from .config import ROLE_ANALYST

EMAIL_RE = re.compile(r'^[^\s@]+@[^\s@]+\.[^\s@]+$')

class RegisterRequest(BaseModel):
    role: str
    email: str
    password: str

    @field_validator('role')
    @classmethod
    def check_role(cls, value: str) -> str:
        if value != ROLE_ANALYST:
            raise ValueError('Недоступная роль')
        return value

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value: str) -> str:
        email = value.strip().casefold()
        if len(email) > 320 or not EMAIL_RE.fullmatch(email):
            raise ValueError('Некорректный адрес электронной почты')
        return email

    @field_validator('password')
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value:
            raise ValueError('Пароль не может быть пустым')
        return value

class LoginRequest(BaseModel):
    email: str
    password: str

    @field_validator('email')
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().casefold()

class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    email: str
    role: str
