#!/usr/bin/env bash
# Investigation D runner. Starts the disposable PostgreSQL 16 / PostGIS 3.4 instance on 127.0.0.1:55444 (data directory
# under scratch/D), runs one command from <worktree>/backend with providers disabled and a scrubbed environment, then
# stops the instance. Usage: drun.sh <main|pr14|pr15> <dbname> -- <command...>
set -euo pipefail
D=/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/scratch/D
ref="${1:?ref}"; db="${2:?db}"; shift 2; [[ "${1:-}" == "--" ]] && shift
WT=/projects/sandbox/ROVA/.worktrees/diffaudit-d-$ref
[[ -d "$WT/backend" ]] || { echo "no worktree $WT" >&2; exit 2; }
PGBIN=$D/pg/bin; PGDATA=$D/pgdata; RUN=$D/pgrun; PORT=55444
as_pg() { setpriv --reuid=65534 env HOME="$RUN" LANG=C.UTF-8 "$@"; }
if [[ ! -f "$PGDATA/PG_VERSION" ]]; then
  mkdir -p "$PGDATA" "$RUN"; chown 65534 "$PGDATA" "$RUN"; chmod 700 "$PGDATA"
  as_pg "$PGBIN/initdb" -D "$PGDATA" -U rova --auth=trust -E UTF8 >"$D/initdb.log" 2>&1
fi
as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -l "$RUN/pg.log" -w -o "-p $PORT -h 127.0.0.1 -c unix_socket_directories=" start >/dev/null
trap 'as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null 2>&1 || true' EXIT
"$PGBIN/psql" -h 127.0.0.1 -p $PORT -U rova -d postgres -qtAc "select 1 from pg_database where datname='$db'" | grep -q 1 \
  || "$PGBIN/psql" -h 127.0.0.1 -p $PORT -U rova -d postgres -qc "create database $db"
DBURL="postgresql+asyncpg://rova@127.0.0.1:$PORT/$db"
mkdir -p "$D/home" "$D/storage"
cd "$WT/backend"
env -i \
  PATH="$D/env/bin:$PGBIN:/root/.local/bin:/usr/bin:/bin" HOME="$D/home" LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
  DSCR="$D" WT="$WT" PGURL="postgresql://rova@127.0.0.1:$PORT/$db" \
  HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 \
  http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9 \
  NO_PROXY=127.0.0.1,localhost,test no_proxy=127.0.0.1,localhost,test \
  ROVA_DATABASE_URL="$DBURL" ROVA_TEST_DATABASE_URL="$DBURL" \
  ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC= \
  ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false \
  ROVA_WIKIDATA_INGESTION_ENABLED=false ROVA_STORAGE_BACKEND=local ROVA_LOCAL_STORAGE_DIR="$D/storage" \
  "$@"
