# Локация Тур 1.0.0 Local

Windows / Docker Desktop. Остановите RC27 командой `docker compose down` в старой папке (без `-v`). Распакуйте этот архив, перенесите прежний `.env` без изменения пароля БД или имени тома. При новой установке скопируйте `.env.example` в `.env` и задайте надёжный пароль PostgreSQL и параметры администратора (пароль от 12 символов). Затем:

```powershell
docker compose up --build -d
docker compose ps -a
docker compose logs backend --tail=50
```

Откройте http://localhost:5173. PostgreSQL-том по умолчанию тот же, что в RC27. Не удаляйте старый том. Для перехода с Local на Production используйте полный pg_dump, не копирование файлов тома. Документы RC27 оставлены для истории; RELEASE_NOTES.md и RELEASE_TESTS.md описывают текущий релиз. Не открывайте локальные порты в Интернет.
