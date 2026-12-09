#!/usr/bin/env bash
# Daily backup of the database and private files. Run from the repo root on the server:
#   ./deploy/backup.sh
# Keeps 14 days on the server. Copy the newest files off the server regularly.
set -euo pipefail
cd "$(dirname "$0")/.."

COMPOSE="docker compose -f docker-compose.prod.yml"
DEST="${BACKUP_DIR:-$HOME/backups}"
STAMP="$(date +%Y%m%d-%H%M)"
mkdir -p "$DEST"

$COMPOSE exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' | gzip > "$DEST/db-$STAMP.sql.gz"
$COMPOSE exec -T backend tar czf - -C /app/media_private . > "$DEST/media-$STAMP.tar.gz"
find "$DEST" -name '*.gz' -mtime +14 -delete
echo "Backup written to $DEST ($STAMP)"
