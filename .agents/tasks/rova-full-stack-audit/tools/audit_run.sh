#!/usr/bin/env bash
# Audit harness (Phase 0). Runs one command against the audited snapshot with external providers disabled.
#
#   bash audit_run.sh <agent-letter> [--no-db] -- <command...>
#
# /tmp is private to each tool call in this environment, so everything (source export, virtualenv,
# PostgreSQL, data directory) is rebuilt on every invocation and disappears afterwards. Put all the work
# that needs the database into ONE command (or one script) and copy results to TMP/<letter>/ before it exits.
#
# Inside <command>:
#   cwd                     /tmp/rova-audit/<letter>/src/backend  (export of the audited snapshot SHA)
#   python, pytest, alembic, uvicorn from the locked virtualenv
#   ROVA_DATABASE_URL       database rova_audit_<letter> (empty, not migrated)
#   ROVA_TEST_DATABASE_URL  same database (the test suite downgrades and re-migrates it)
#   AUDIT_SRC, AUDIT_TMP    snapshot export root and the persistent TMP directory
# The environment is rebuilt from nothing (env -i): no inherited secrets or ROVA_* values reach the command.
set -euo pipefail

SNAPSHOT=21b66d148f5c474e3d59be78e90ea65ceed542bf
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
TMPDIR_AUDIT="$WT/.agents/tasks/rova-full-stack-audit"
ROOT=/tmp/rova-audit
PY=/root/.pyenv/versions/3.12.13/bin/python3.12

letter="${1:?agent letter}"; shift
need_db=1
[[ "${1:-}" == "--no-db" ]] && { need_db=0; shift; }
[[ "${1:-}" == "--" ]] && shift
[[ $# -gt 0 ]] || { echo "no command given" >&2; exit 2; }

L=$(echo "$letter" | tr '[:upper:]' '[:lower:]')
case "$L" in
  p0) port=55431 ;; b) port=55432 ;; c) port=55433 ;; e) port=55434 ;; f) port=55435 ;;
  g) port=55436 ;; h) port=55437 ;; i) port=55438 ;; r) port=55439 ;; t) port=55440 ;;
  a|d|j|k) port=""; [[ $need_db == 0 ]] || { echo "$L has no database port; use --no-db" >&2; exit 2; } ;;
  *) echo "unknown agent letter: $letter" >&2; exit 2 ;;
esac

AG="$ROOT/$L"
SRC="$AG/src"
mkdir -p "$SRC" "$AG/home" "$TMPDIR_AUDIT/$(echo "$L" | tr '[:lower:]' '[:upper:]')"
chmod 755 "$ROOT" "$AG"

git -C "$WT" archive "$SNAPSHOT" backend contracts deploy android .github docs/backend validation | tar -x -C "$SRC"

(cd "$SRC/backend" && UV_PROJECT_ENVIRONMENT="$ROOT/env" UV_CACHE_DIR="$ROOT/uv-cache" PYTHONDONTWRITEBYTECODE=1 \
  uv sync --frozen --group ingest --python "$PY" >"$AG/uv-sync.log" 2>&1) || { tail -20 "$AG/uv-sync.log" >&2; exit 3; }

PGBIN="$ROOT/pg/bin"
if [[ $need_db == 1 ]]; then
  # PostgreSQL 16 + PostGIS 3.4 (the CI image versions) from conda-forge into /tmp.
  mkdir -p "$ROOT/mamba"
  (cd "$ROOT/mamba" && curl -sSL -m 300 https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba)
  # /root is read-only in this sandbox, so micromamba gets a HOME under /tmp.
  mkdir -p "$ROOT/mamba/home/.conda"
  HOME="$ROOT/mamba/home" MAMBA_ROOT_PREFIX="$ROOT/mamba/root" "$ROOT/mamba/bin/micromamba" create -y -q -p "$ROOT/pg" -c conda-forge \
    --override-channels postgresql=16 postgis=3.4 >"$AG/pg-install.log" 2>&1 || { tail -20 "$AG/pg-install.log" >&2; exit 3; }

  PGDATA="$AG/pgdata"
  mkdir -p "$PGDATA" "$AG/pgrun"
  chown 65534 "$PGDATA" "$AG/pgrun"
  chmod 700 "$PGDATA"
  # PostgreSQL refuses to run as root; changing only the uid works in this sandbox.
  as_pg() { setpriv --reuid=65534 env HOME="$AG/pgrun" LANG=C.UTF-8 "$@"; }
  as_pg "$PGBIN/initdb" -D "$PGDATA" -U rova --auth=trust -E UTF8 >"$AG/initdb.log" 2>&1 || { tail -20 "$AG/initdb.log" >&2; exit 3; }
  as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -l "$AG/pgrun/pg.log" -w -o "-p $port -h 127.0.0.1 -k $AG/pgrun" start >/dev/null \
    || { tail -20 "$AG/pgrun/pg.log" >&2; exit 3; }
  trap 'as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null 2>&1 || true' EXIT
  "$PGBIN/psql" -h 127.0.0.1 -p "$port" -U rova -d postgres -qc "create database rova_audit_$L"
  DBURL="postgresql+asyncpg://rova@127.0.0.1:$port/rova_audit_$L"
else
  DBURL="postgresql+asyncpg://rova@127.0.0.1:9/no_database"
fi

# External providers off: BestTime disabled with empty keys and a dead base URL, Wikidata ingestion off,
# no Play/FCM/S3/Redis settings, and every proxy-aware HTTP client sent to a closed local port.
cd "$SRC/backend"
env -i \
  PATH="$ROOT/env/bin:$PGBIN:/root/.local/bin:/usr/bin:/bin" HOME="$AG/home" LANG=C.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 AUDIT_SRC="$SRC" AUDIT_TMP="$TMPDIR_AUDIT" \
  HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 \
  http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9 \
  NO_PROXY=127.0.0.1,localhost,test,bench,sim no_proxy=127.0.0.1,localhost,test,bench,sim \
  ROVA_DATABASE_URL="$DBURL" ROVA_TEST_DATABASE_URL="$DBURL" \
  ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC= \
  ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false \
  ROVA_WIKIDATA_INGESTION_ENABLED=false ROVA_STORAGE_BACKEND=local \
  "$@"
