# Исправление импорта отзывов (итерация 9)

Исправлена ошибка ForeignKeyViolation: reviews_object_id_fkey.
Причина: SQLAlchemy записывал отзывы до tourist_objects при общем flush.
Теперь после каждого уровня зависимостей выполняется flush внутри одной транзакции.

## Установка
1. Остановите проект: `docker compose down` (без `-v`).
2. Сохраните резервную копию проекта и `.env`.
3. Замените исходники файлами этого архива, сохранив `.env`.
4. Выполните `docker compose up --build -d`.
5. Выполните `docker compose exec backend python -m app.import_data`.

Ожидаемый результат: 24 cities, 6 categories, 50 objects, 50 details, 3 platforms, 4524 reviews.
База данных и учётные записи не удаляются.
Тесты backend: `pytest -q` — 11 пройдены в локальной тестовой среде. Полный PostgreSQL/Docker запуск здесь не проверен.
