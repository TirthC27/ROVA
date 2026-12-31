#!/usr/bin/env bash
# Investigation F runtime harness. Adapted from rova-full-stack-audit/tools/audit_run.sh (same provider lock-down),
# but rooted in scratch/F/rt (persistent between tool calls) with PostgreSQL on port 55446.
# For each ref: export backend/ + contracts/ with git archive (never touching any checkout), uv sync --frozen,
# create an empty database, run the F probes, selected existing suites and the handle corpus check.
# Usage: bash f_run.sh <label>=<sha> [...]
set -uo pipefail

AUDIT_WT=/projects/sandbox/ROVA/.worktrees/differential-audit
F=$AUDIT_WT/.agents/tasks/rova-differential-audit/scratch/F   # harness was run from scratch/F/harness; copy there to re-run
RT=$F/rt
OUT=$F/out
PORT=55446
PY=/root/.pyenv/versions/3.12.13/bin/python3.12
mkdir -p "$RT" "$OUT"

PGBIN="$RT/pg/bin"
if [[ ! -x "$PGBIN/postgres" ]]; then
  mkdir -p "$RT/mamba/home/.conda"
  (cd "$RT/mamba" && curl -sSL -m 300 https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba) \
    || { echo "micromamba download failed"; exit 3; }
  HOME="$RT/mamba/home" MAMBA_ROOT_PREFIX="$RT/mamba/root" "$RT/mamba/bin/micromamba" create -y -q -p "$RT/pg" \
    -c conda-forge --override-channels postgresql=16 postgis=3.4 >"$OUT/pg-install.log" 2>&1 \
    || { tail -20 "$OUT/pg-install.log"; exit 3; }
fi
"$PGBIN/postgres" --version

PGDATA="$RT/pgdata"
rm -rf "$PGDATA" "$RT/pgrun"; mkdir -p "$PGDATA" "$RT/pgrun"
chown 65534 "$PGDATA" "$RT/pgrun"; chmod 700 "$PGDATA"
as_pg() { setpriv --reuid=65534 env HOME="$RT/pgrun" LANG=C.UTF-8 "$@"; }
as_pg "$PGBIN/initdb" -D "$PGDATA" -U rova --auth=trust -E UTF8 >"$OUT/initdb.log" 2>&1 || { tail -20 "$OUT/initdb.log"; exit 3; }
as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -l "$RT/pgrun/pg.log" -w -o "-p $PORT -h 127.0.0.1 -c unix_socket_directories=''" start >/dev/null \
  || { tail -20 "$RT/pgrun/pg.log"; exit 3; }
trap 'as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null 2>&1 || true' EXIT
echo "postgres started on $PORT"

for spec in "$@"; do
  label=${spec%%=*}; sha=${spec#*=}
  SRC="$RT/src-$label"; ENV="$RT/env-$label"
  rm -rf "$SRC"; mkdir -p "$SRC"
  git -C "$AUDIT_WT" archive "$sha" backend contracts | tar -x -C "$SRC"
  cp "$F/harness/test_agentf_probes.py" "$SRC/backend/tests/"
  (cd "$SRC/backend" && UV_PROJECT_ENVIRONMENT="$ENV" UV_CACHE_DIR="$RT/uv-cache" PYTHONDONTWRITEBYTECODE=1 \
    /root/.local/bin/uv sync --frozen --python "$PY" >"$OUT/$label-uv-sync.log" 2>&1) \
    || { echo "$label: uv sync failed"; tail -5 "$OUT/$label-uv-sync.log"; continue; }
  "$PGBIN/psql" -h 127.0.0.1 -p $PORT -U rova -d postgres -qc "create database rova_f_$label"
  DBURL="postgresql+asyncpg://rova@127.0.0.1:$PORT/rova_f_$label"
  run() {  # run <logname> <command...> inside the locked-down environment
    local log=$1; shift
    (cd "$SRC/backend" && env -i \
      PATH="$ENV/bin:$PGBIN:/usr/bin:/bin" HOME="$RT/home" LANG=C.UTF-8 PYTHONDONTWRITEBYTECODE=1 \
      F_OUT="$OUT/probe_results.jsonl" F_REF="$label" \
      HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 \
      http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9 \
      NO_PROXY=127.0.0.1,localhost,test no_proxy=127.0.0.1,localhost,test \
      ROVA_DATABASE_URL="$DBURL" ROVA_TEST_DATABASE_URL="$DBURL" \
      ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC= \
      ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false \
      ROVA_WIKIDATA_INGESTION_ENABLED=false ROVA_STORAGE_BACKEND=local \
      "$@") >"$OUT/$label-$log.log" 2>&1
    local rc=$?
    echo "$label $log rc=$rc :: $(tail -1 "$OUT/$label-$log.log")"
  }
  mkdir -p "$RT/home"
  run handles python "$F/harness/handles_backend.py" "$F/harness/corpus.json" "$label"
  if [[ $label == snapshot ]]; then
    run probes python -m pytest -p no:cacheprovider -q -rA tests/test_agentf_probes.py -k "f01 or f02"
    run suite-creators python -m pytest -p no:cacheprovider -q tests/test_billing_creators.py -k application
  else
    run probes python -m pytest -p no:cacheprovider -q -rA tests/test_agentf_probes.py
    suites="tests/test_billing_creators.py tests/test_engagement.py tests/test_reward_catalogue.py"
    [[ -f "$SRC/backend/tests/test_cursor_validation.py" ]] && suites="$suites tests/test_cursor_validation.py"
    run suites python -m pytest -p no:cacheprovider -q $suites
  fi
done
echo done
