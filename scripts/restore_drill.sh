#!/usr/bin/env bash
# Restore a backup into a scratch database and check that it is actually usable.
#
# The point is not that pg_restore exits 0. It is that the two halves still agree:
# every photo the database points at has to be in the uploads tar. A backup taken
# while the API was mid-write, or a tar taken from the wrong volume, restores cleanly
# and is missing the covers — and nobody finds out until the day it matters.
#
#   scripts/restore_drill.sh backups/20260918T120000Z
#
# Touches nothing the app uses: its own container, its own port, removed on exit.
set -euo pipefail

cd "$(dirname "$0")/.."
BACKUP="${1:?usage: scripts/restore_drill.sh <backup directory>}"
[ -f "$BACKUP/db.dump" ]     || { echo "no db.dump in $BACKUP" >&2; exit 1; }
[ -f "$BACKUP/uploads.tar" ] || { echo "no uploads.tar in $BACKUP" >&2; exit 1; }

CONTAINER="sharpedge-restore-drill-$$"
SCRATCH="$(mktemp -d)"
cleanup() { docker rm -f "$CONTAINER" >/dev/null 2>&1 || true; rm -rf "$SCRATCH"; }
trap cleanup EXIT

echo "==> scratch database"
docker run -d --name "$CONTAINER" \
  -e POSTGRES_USER=drill -e POSTGRES_PASSWORD=drill -e POSTGRES_DB=drill \
  pgvector/pgvector:pg16 >/dev/null
for _ in $(seq 1 30); do
  docker exec "$CONTAINER" pg_isready -U drill -d drill >/dev/null 2>&1 && break
  sleep 1
done

echo "==> restore"
docker exec -i "$CONTAINER" pg_restore -U drill -d drill --no-owner < "$BACKUP/db.dump" >/dev/null

q() { docker exec "$CONTAINER" psql -U drill -d drill -tAc "$1" | tr -d '\r'; }

RECIPES=$(q 'select count(*) from recipe')
VERSIONS=$(q 'select count(*) from recipe_version')
SCHEMA=$(q 'select version_num from alembic_version')
echo "    $RECIPES recipes, $VERSIONS versions, schema $SCHEMA"
[ "$RECIPES" -gt 0 ]  || { echo "FAIL: the notebook came back empty" >&2; exit 1; }
[ "$VERSIONS" -gt 0 ] || { echo "FAIL: no versions — the history did not survive" >&2; exit 1; }

echo "==> photos"
tar -xf "$BACKUP/uploads.tar" -C "$SCRATCH"
# The photo columns arrive with migration 0011. A backup of an older schema has nothing
# to cross-check, and the drill says so rather than failing on a column that does not
# exist — the notebook it just restored is still the proof that matters.
if [ "$(q "select to_regclass('public.step_photo') is not null")" != "t" ]; then
  echo "    schema $SCHEMA predates photos (0011); nothing to cross-check"
else
  MISSING=0
  # Every path the database points at, from all three photo columns.
  while IFS= read -r path; do
    [ -z "$path" ] && continue
    if [ ! -f "$SCRATCH/$path" ]; then
      echo "    MISSING $path" >&2
      MISSING=$((MISSING + 1))
    fi
  done <<EOF
$(q "select cover_path from recipe where cover_path is not null
     union all select photo_path from cook_session where photo_path is not null
     union all select path from step_photo")
EOF

  REFERENCED=$(q "select count(*) from (
      select cover_path as p from recipe where cover_path is not null
      union all select photo_path from cook_session where photo_path is not null
      union all select path from step_photo) x")
  echo "    $REFERENCED referenced, $MISSING missing"
  [ "$MISSING" -eq 0 ] || { echo "FAIL: the database points at photos the backup does not have" >&2; exit 1; }
fi

echo "==> restore drill passed"
