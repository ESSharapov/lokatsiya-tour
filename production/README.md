# Локация Тур 1.0.0 Production — закрытый пилот Beget

**Не открывать для всех пользователей до аудита.** Caddy выпускает HTTPS-сертификат и ограничивает доступ по IP; Nginx раздаёт статический React и проксирует API с rate limiting. Только порты 80/443 доступны извне; БД и API не публикуются. VPS: 2 vCPU / 4 ГБ / 40 ГБ, Docker Compose v2.

## Установка

1. В Beget создайте VPS с Docker; настройте SSH-ключ, обновления ОС, доступ к SSH только с доверенных адресов и сетевые правила для 80/443. Не публикуйте порты 8000, 5173, 5432. Не полагайтесь только на UFW для опубликованных Docker-портов.
2. Создайте DNS A-запись домена на IPv4 VPS. Удалите неверные AAAA-записи. В PowerShell загрузите архив: `scp lokatsiya-tour-1.0.0-production.zip root@IP_СЕРВЕРА:/opt/`.
3. На VPS:

```bash
cd /opt
unzip lokatsiya-tour-1.0.0-production.zip
cd lokatsiya-tour-1.0.0-production
umask 077
cp .env.example .env
chmod 600 .env
nano .env
```

TOUR_DOMAIN — ваш настоящий домен без https://; PILOT_ALLOWED_IPS — публичный IP компьютера, с которого вы открываете сайт (не IP VPS); разрешены несколько IP/CIDR через пробел. Не задавайте 0.0.0.0/0 или ::/0. При смене IP обновите `.env` и пересоздайте gateway. POSTGRES_PASSWORD — случайный длинный пароль (например, `openssl rand -hex 32`); ADMIN_EMAIL и ADMIN_PASSWORD — отдельные значения, пароль от 12 символов. Не отправляйте .env и секреты в чат. Новый том создаётся отдельно от Local.

```bash
docker compose config --quiet
docker compose up --build -d
docker compose ps -a
docker compose logs --tail=80 backend frontend gateway
```

Откройте https://ВАШ_ДОМЕН с разрешённого IP. Caddy требует корректный DNS и доступные извне 80/443 для сертификата. Проверьте с другого IP ответ 403 и перенаправление HTTP на HTTPS. При необходимости `docker compose exec gateway caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile`.

## Резервные копии

`bash scripts/backup.sh` создаёт полный pg_dump с аккаунтами в /var/backups/lokatsiya-tour (права 700/600, хранение 14 дней). Проверка списка объектов архива не заменяет пробное восстановление. Для ежедневного запуска от root используйте `crontab -e` и строку:

```
15 3 * * * /bin/bash /opt/lokatsiya-tour-1.0.0-production/scripts/backup.sh >> /var/log/lokatsiya-tour-backup.log 2>&1
```

Копии содержат чувствительные данные: шифруйте отдельную внешнюю копию, не размещайте в web-root. Перед переносом Local выполните полный pg_dump из старого контейнера. В Windows PowerShell используйте `docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/tour.dump'`, затем `docker compose cp db:/tmp/tour.dump ./tour.dump` (не перенаправляйте двоичный поток в старом PowerShell). На VPS восстановление сначала в отдельную тестовую базу; после проверки остановите backend и выполните согласованное восстановление с резервной копией. Не используйте `down -v`. Подробности в ADMIN_GUIDE.md (исторический RC27).

## Перед публичным доступом

Запустите `bash scripts/audit.sh`, устраните замечания, отдельно просканируйте образы и ОС; выполните тесты PostgreSQL, браузерную приёмку и нагрузочную проверку. Не отключайте IP-ограничение до завершения этих проверок. Ограничения запросов по IP не являются полной защитой от распределённых атак. Настройте мониторинг, внешние резервные копии, правила обработки персональных данных и правомерность использования исходного контента. Карты используют внешний OSM-сервис: проверьте условия и допустимую нагрузку. Старые отчёты RC27 сохранены без переписывания истории; RELEASE_TESTS.md содержит фактические результаты новой сборки. Публичный релиз ещё не аттестован.
