# Архитектура Локация Тур RC27

## Компоненты

```text
Браузер (React / TypeScript / ECharts / MapLibre)
      │ HTTP localhost:5173, cookie tour_session
      ▼
Vite (локальная конфигурация, /api → backend:8000)
      ▼
FastAPI (Python / SQLAlchemy / openpyxl)
      │ SQL, транзакции
      ▼
PostgreSQL 16 (постоянный Docker-том)
```

Приложение разворачивается через Docker Compose: `db`, `backend`, `frontend`. SQLAlchemy поддерживает SQLite для интеграционных тестов. При запуске backend выполняет импорт CSV, создание недостающих таблиц и дополнительных индексов. Автоматический импорт не заменяет данные, управляемые через административный модуль. Базовые карты используют внешний тайловый сервис OpenStreetMap; локальная граница области и координаты объектов доступны из проекта/БД.

## Исходный код

| Модуль | Назначение |
|---|---|
| `backend/app/main.py` | Маршруты, авторизация, сессии, роли, защищённый API, общая справка |
| `backend/app/db.py`, `models.py` | Подключение SQLAlchemy, модель данных, индексы RC27 |
| `backend/app/import_data.py` | Идемпотентный первоначальный импорт CSV |
| `backend/app/dynamics.py`, `analyst_pages.py` | Аналитика первой роли |
| `government.py`, `investor.py`, `researcher.py` | Аналитические агрегаты остальных ролей и Excel |
| `admin.py` | Административный API, проверка и импорт, журнал, копии, сброс паролей |
| `excel_safety.py` | Безопасное сохранение текстовых значений XLSX |
| `frontend/src/main.tsx` | Авторизация, боковая навигация, выбор роли, представления администратора |
| `*Pages.tsx` | Страницы аналитических ролей и административный интерфейс |
| `UnifiedChart.tsx`, `chartPresentation.ts`, `ComparisonCharts.tsx` | Общие визуализации и правила форматирования |
| `MapPanel.tsx`, `TerritoryMap.tsx` | Интерактивные карты |
| `Help.tsx`, `helpContent.ts` | Справочные окна, модальные разделы и словарь |

## Данные

`cities(city_id)` и `object_categories(category_id)` → `tourist_objects(object_id)` → `object_details(object_id)` и `reviews(object_id, review_id)`; `platforms(platform_id)` → `reviews`. Таблица `review_details(review_detail_id)` логически связана с отзывом по двум полям; целостность этой связи валидируется при административной загрузке. В схеме она не оформлена отдельным составным FK. В `users` находятся email, роль и Argon2-хеш. `auth_sessions_v14` хранит хеш случайного токена и срок. `admin_user_blocks`, `admin_password_resets`, `admin_events`, `admin_state`, `admin_data_backups` отвечают за блокировку, коды, журнал, дату импорта и снимки данных.

RC27 добавляет индексы по `reviews.published_at`, `(review_details.object_id, review_id)`, `auth_sessions_v14.user_id`, `tourist_objects.city_id`. Они создаются с `checkfirst` и PostgreSQL advisory lock; не меняют столбцы и первичные ключи. Реальное поведение DDL на существующем PostgreSQL-томе ещё требует приёмочного теста.

## Поток запроса

Сервер проверяет сессию и роль; аналитические модули рассчитывают данные выборки. Excel использует те же серверные агрегаты и дополнительно, в исследовательской роли, сырые записи. Администратор просматривает те же компоненты с собственной сессией, а не меняет роль. Права доступа проверяются в API, независимо от видимости пунктов меню. В административном импорте проверки и запись происходят внутри транзакции; PostgreSQL advisory lock сериализует изменения.

## Эксплуатация

Текущая конфигурация предназначена для локального пилота, не промышленного многопользовательского публичного размещения. Необходимо проверить реальные PostgreSQL, сборку React, тайлы карт, визуальный интерфейс и обновления зависимостей; см. SECURITY_REVIEW.md.
