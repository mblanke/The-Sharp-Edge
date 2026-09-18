#!/usr/bin/env bash
# Back up the two things that are not in git: the database and the photos.
#
# `pgdata` holds every recipe, version, cook, plan and list; `uploads` holds the cover,
# cook and step photos, which exist nowhere else — they are deliberately kept out of
# master.md, cards.pdf and .sharpedge. Losing either is losing the notebook.
#
#   scripts/backup.sh [destination]      # default: ./backups/<utc timestamp>
#
# Verify one with scripts/restore_drill.sh. A backup nobody has restored is a hope.
set -euo pipefail

cd "$(dirname "$0")/.."
DEST="${1:-backups/$(date -u +%Y%m%dT%H%M%SZ)}"
mkdir -p "$DEST"

USER_NAME="${POSTGRES_USER:-sharpedge}"
DB_NAME="${POSTGRES_DB:-sharpedge}"

echo "==> database -> $DEST/db.dump"
# Custom format: pg_restore can then rebuild into an empty database of any name,
# which is what the drill needs.
docker compose exec -T db pg_dump -U "$USER_NAME" -d "$DB_NAME" -Fc > "$DEST/db.dump"

echo "==> photos -> $DEST/uploads.tar"
# Straight from the volume, so this works whether or not the api container is up.
docker compose run --rm --no-deps -T -v "$PWD/$DEST:/backup" api \
  tar -cf /backup/uploads.tar -C /srv/uploads . 2>/dev/null

printf 'taken %s\nschema %s\n' \
  "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  "$(docker compose exec -T db psql -U "$USER_NAME" -d "$DB_NAME" -tAc \
      'select version_num from alembic_version' | tr -d '[:space:]')" > "$DEST/manifest.txt"

du -sh "$DEST"
echo "==> now prove it: scripts/restore_drill.sh $DEST"
