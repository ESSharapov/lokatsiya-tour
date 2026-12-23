#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
backup_dir="${BACKUP_DIR:-/var/backups/lokatsiya-tour}"
mkdir -p "$backup_dir"
chmod 700 "$backup_dir"
file="$backup_dir/tour-$(date -u +%Y%m%dT%H%M%SZ).dump"
tmp=$(mktemp "$backup_dir/.tour.XXXXXXXX")
trap 'rm -f "$tmp"' EXIT
docker compose exec -T db sh -c 'PGPASSWORD="$POSTGRES_PASSWORD" pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc' > "$tmp"
test -s "$tmp"
docker compose exec -T db pg_restore -l < "$tmp" > /dev/null
mv "$tmp" "$file"
find "$backup_dir" -maxdepth 1 -type f -name 'tour-*.dump' -mtime +14 -delete
printf '%s\n' "$file"
