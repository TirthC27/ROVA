#!/usr/bin/env bash
# Sandbox/CI helper: start a local PostgreSQL+PostGIS (installed via micromamba under $ROVA_RUNTIME),
# run the given command, then stop the server. Use Docker Compose instead wherever Docker is available.
#
#   scripts/with_local_pg.sh uv run pytest
#
set -euo pipefail
RUNTIME="${ROVA_RUNTIME:-/projects/sandbox/.runtime}"
PGBIN="$RUNTIME/pg/bin"
PGDATA="$RUNTIME/pgdata"
PORT="${ROVA_PG_PORT:-55432}"
RUN_AS=(setpriv --reuid=65534 --regid="$(id -g)" --clear-groups env HOME="$RUNTIME/home")
[[ "$(id -u)" != "0" ]] && RUN_AS=(env)

"${RUN_AS[@]}" "$PGBIN/pg_ctl" -D "$PGDATA" -l "$RUNTIME/pg.log" -w -o "-p $PORT" start >/dev/null
cleanup() { "${RUN_AS[@]}" "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null || true; }
trap cleanup EXIT

for db in rova rova_test; do
  "$PGBIN/psql" -h 127.0.0.1 -p "$PORT" -U rova -d postgres -tAc "select 1 from pg_database where datname='$db'" \
    | grep -q 1 || "$PGBIN/psql" -h 127.0.0.1 -p "$PORT" -U rova -d postgres -qc "create database $db"
done

export ROVA_DATABASE_URL="${ROVA_DATABASE_URL:-postgresql+asyncpg://rova@127.0.0.1:$PORT/rova}"
export ROVA_TEST_DATABASE_URL="${ROVA_TEST_DATABASE_URL:-postgresql+asyncpg://rova@127.0.0.1:$PORT/rova_test}"
export PATH="$PGBIN:$PATH"
"$@"
