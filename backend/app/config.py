import os

DATABASE_URL = os.getenv('DATABASE_URL', 'postgresql+psycopg://tour:tour@localhost:5432/tour')
COOKIE_SECURE = os.getenv('COOKIE_SECURE', 'false').lower() == 'true'
SESSION_DAYS = 7
# Role definitions and navigation live in app.roles.
