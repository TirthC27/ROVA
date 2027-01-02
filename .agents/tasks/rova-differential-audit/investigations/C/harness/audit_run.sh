#!/usr/bin/env bash
# Investigation C audit harness (ROVA_FULL_STACK_DIFFERENTIAL_AUDIT). Adapted COPY of the baseline runner
# .agents/tasks/rova-full-stack-audit/tools/audit_run.sh (the original is not modified).
#
#   bash audit_run.sh <label> [--no-db] -- <command...>
#
# <label> selects the source tree that is exported and executed:
#   main  -> /projects/sandbox/ROVA/.worktrees/diffaudit-c-main  (63bcb0e, backend byte-identical to 21b66d1)
#   pr11  -> .worktrees/diffaudit-c-pr11 (0159176)   pr13 -> diffaudit-c-pr13 (2d9e6a3)
#   pr14  -> .worktrees/diffaudit-c-pr14 (a3d7320)   pr15 -> diffaudit-c-pr15 (68cbe70)
# The tree is exported with `git archive HEAD` from that detached worktree into /tmp; nothing is built or run inside
# any worktree.
#
# Differences from the baseline runner:
#   - one PostgreSQL port only (55443); the data directory lives under scratch/C/pgdata and is deleted on exit;
#   - the virtualenv, uv cache and the PostgreSQL/PostGIS binaries are cached under scratch/C/cache so they survive
#     between tool calls (/tmp does not); scratch/C is deleted when the investigation finishes;
#   - AUDIT_TMP is investigations/C; AUDIT_LABEL and AUDIT_REF_SHA tell the harness which ref it is running.
# Inside <command>:
#   cwd                     /tmp/rova-c/<label>/src/backend
#   ROVA_DATABASE_URL       database rova_audit_c (empty, not migrated); ROVA_TEST_DATABASE_URL the same
#   AUDIT_SRC, AUDIT_TMP, AUDIT_LABEL, AUDIT_REF_SHA
# The environment is rebuilt from nothing (env -i): no inherited secrets or ROVA_* values reach the command.
set -euo pipefail

AUDIT_WT=/projects/sandbox/ROVA/.worktrees/differential-audit
TMPDIR_AUDIT="$AUDIT_WT/.agents/tasks/rova-differential-audit/investigations/C"
SCRATCH="$AUDIT_WT/.agents/tasks/rova-differential-audit/scratch/C"
CACHE="$SCRATCH/cache"
ROOT=/tmp/rova-c
PY=/root/.pyenv/versions/3.12.13/bin/python3.12
port=55443

label="${1:?label: main|pr11|pr13|pr14|pr15}"; shift
need_db=1
[[ "${1:-}" == "--no-db" ]] && { need_db=0; shift; }
[[ "${1:-}" == "--" ]] && shift
[[ $# -gt 0 ]] || { echo "no command given" >&2; exit 2; }
case "$label" in main|pr11|pr13|pr14|pr15) ;; *) echo "unknown label: $label" >&2; exit 2 ;; esac
SRC_WT="/projects/sandbox/ROVA/.worktrees/diffaudit-c-$label"
REF_SHA=$(git -C "$SRC_WT" rev-parse HEAD)

AG="$ROOT/$label"
SRC="$AG/src"
mkdir -p "$SRC" "$AG/home" "$CACHE" "$TMPDIR_AUDIT"
chmod 755 "$ROOT" "$AG"

git -C "$SRC_WT" archive HEAD backend contracts deploy android .github docs/backend validation | tar -x -C "$SRC"

# One virtualenv for every ref: backend/pyproject.toml and backend/uv.lock are identical on main and #11-#15
# (checked with git diff before the first run).
(cd "$SRC/backend" && UV_PROJECT_ENVIRONMENT="$CACHE/env" UV_CACHE_DIR="$CACHE/uv-cache" PYTHONDONTWRITEBYTECODE=1 \
  uv sync --frozen --group ingest --python "$PY" >"$AG/uv-sync.log" 2>&1) || { tail -20 "$AG/uv-sync.log" >&2; exit 3; }

PGBIN="$CACHE/pg/bin"
if [[ $need_db == 1 ]]; then
  if [[ ! -x "$PGBIN/postgres" ]]; then
    # PostgreSQL 16 + PostGIS 3.4 (the CI image versions) from conda-forge, cached under scratch/C.
    mkdir -p "$CACHE/mamba/home/.conda"
    (cd "$CACHE/mamba" && curl -sSL -m 300 https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba)
    HOME="$CACHE/mamba/home" MAMBA_ROOT_PREFIX="$CACHE/mamba/root" "$CACHE/mamba/bin/micromamba" create -y -q -p "$CACHE/pg" \
      -c conda-forge --override-channels postgresql=16 postgis=3.4 >"$AG/pg-install.log" 2>&1 || { tail -20 "$AG/pg-install.log" >&2; exit 3; }
  fi
  PGDATA="$SCRATCH/pgdata"
  rm -rf "$PGDATA"
  mkdir -p "$PGDATA" "$AG/pgrun"
  chown 65534 "$PGDATA" "$AG/pgrun"
  chmod 700 "$PGDATA"
  # PostgreSQL refuses to run as root; changing only the uid works in this sandbox.
  as_pg() { setpriv --reuid=65534 env HOME="$AG/pgrun" LANG=C.UTF-8 "$@"; }
  as_pg "$PGBIN/initdb" -D "$PGDATA" -U rova --auth=trust -E UTF8 >"$AG/initdb.log" 2>&1 || { tail -20 "$AG/initdb.log" >&2; exit 3; }
  as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -l "$AG/pgrun/pg.log" -w -o "-p $port -h 127.0.0.1 -k $AG/pgrun" start >/dev/null \
    || { tail -20 "$AG/pgrun/pg.log" >&2; exit 3; }
  trap 'as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null 2>&1 || true; rm -rf "$PGDATA"' EXIT
  "$PGBIN/psql" -h 127.0.0.1 -p "$port" -U rova -d postgres -qc "create database rova_audit_c"
  DBURL="postgresql+asyncpg://rova@127.0.0.1:$port/rova_audit_c"
else
  DBURL="postgresql+asyncpg://rova@127.0.0.1:9/no_database"
fi

# External providers off: BestTime disabled with empty keys and a dead base URL, Wikidata ingestion off,
# no Play/FCM/S3/Redis settings, and every proxy-aware HTTP client sent to a closed local port.
cd "$SRC/backend"
set +e
env -i \
  PATH="$CACHE/env/bin:$PGBIN:/root/.local/bin:/usr/bin:/bin" HOME="$AG/home" LANG=C.UTF-8 \
  PYTHONDONTWRITEBYTECODE=1 AUDIT_SRC="$SRC" AUDIT_TMP="$TMPDIR_AUDIT" AUDIT_LABEL="$label" AUDIT_REF_SHA="$REF_SHA" \
  HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 \
  http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9 \
  NO_PROXY=127.0.0.1,localhost,test,bench,sim no_proxy=127.0.0.1,localhost,test,bench,sim \
  ROVA_DATABASE_URL="$DBURL" ROVA_TEST_DATABASE_URL="$DBURL" \
  ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC= \
  ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false \
  ROVA_WIKIDATA_INGESTION_ENABLED=false ROVA_STORAGE_BACKEND=local \
  "$@"
rc=$?
set -e
echo "audit_run label=$label ref=$REF_SHA exit=$rc"
exit $rc
