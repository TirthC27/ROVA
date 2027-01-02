#!/usr/bin/env bash
# Restore the canonical venue catalogue baseline (docs/backend/DATABASE_RESTORE.md) into an empty database and verify it.
#
#   scripts/with_local_pg.sh scripts/restore_catalogue.sh /path/rova_catalogue_2026-12-26.dump [db_name]
#
# Needs psql/pg_restore 16 on PATH and a superuser connection (pg_restore --disable-triggers). Refuses a non-empty target.
set -euo pipefail
DUMP="${1:?dump file}"; DB="${2:-rova}"
HERE="$(cd "$(dirname "$0")" && pwd)"; BASE="$HERE/../../docs/backend/venues/catalogue_baseline"
HOST="${PGHOST:-127.0.0.1}"; PORT="${ROVA_PG_PORT:-55432}"; USER_="${PGUSER:-rova}"
PSQL=(psql -h "$HOST" -p "$PORT" -U "$USER_" -v ON_ERROR_STOP=1)
# The expected sha256 is the committed <dump name>.sha256 of the canonical baseline (older ones: $BASE/history/).
SHAFILE="$BASE/$(basename "$DUMP").sha256"
[[ -f "$SHAFILE" ]] || { echo "no committed checksum $SHAFILE: not the canonical baseline" >&2; exit 2; }
expected="$(awk '{print $1}' "$SHAFILE")"
actual="$(sha256sum "$DUMP" | awk '{print $1}')"
[[ "$expected" == "$actual" ]] || { echo "checksum mismatch: $actual" >&2; exit 2; }
echo "checksum ok"
"${PSQL[@]}" -d postgres -tAc "select 1 from pg_database where datname='$DB'" | grep -q 1 || "${PSQL[@]}" -d postgres -qc "create database $DB"
n="$("${PSQL[@]}" -d "$DB" -tAc "select coalesce((select count(*) from destinations), 0)" 2>/dev/null || echo 0)"
[[ "$n" == "0" ]] || { echo "target $DB already has $n destinations; restore only into an empty database" >&2; exit 3; }
t0=$SECONDS
migrate() { (cd "$HERE/.." && ROVA_DATABASE_URL="postgresql+asyncpg://$USER_@$HOST:$PORT/$DB" uv run alembic upgrade "$1"); }
# Load and verify at the schema the baseline checksums were taken at; later migrations run on the restored rows
# (rd04 makes imported, unreviewed hours unknown, T07/FINDING-1006).
migrate 0017
pg_restore -h "$HOST" -p "$PORT" -U "$USER_" -d "$DB" --data-only --single-transaction --disable-triggers "$DUMP"
"${PSQL[@]}" -d "$DB" -qAt \
  -c "SELECT setval(pg_get_serial_sequence('venue_ingestion_runs','id'), (SELECT max(id) FROM venue_ingestion_runs))" \
  -c "SELECT setval(pg_get_serial_sequence('timezone_areas','id'), (SELECT max(id) FROM timezone_areas))" >/dev/null
"${PSQL[@]}" -d "$DB" -qc "VACUUM ANALYZE"
"${PSQL[@]}" -d "$DB" -qAt -f "$BASE/verify_catalogue.sql" | sort > "/tmp/restore_check_$DB.txt"
if diff <(sort "$BASE/source_checksums.txt") "/tmp/restore_check_$DB.txt"; then
  echo "catalogue identical to the baseline ($((SECONDS - t0)) s)"
else
  echo "catalogue differs from the baseline" >&2; exit 4
fi
migrate head
