#!/usr/bin/env bash
# Investigation B runner (adapted from the baseline tools/audit_run.sh).
#   bash run_ref.sh <label> <sha>
# Creates (or reuses) the detached worktree /projects/sandbox/ROVA/.worktrees/diffaudit-b-<label> at <sha>,
# syncs the locked virtualenv, starts a disposable PostgreSQL 16 + PostGIS 3.4 on 127.0.0.1:55442 with its data
# directory under scratch/B/, runs the CI-equivalent backend checks with external providers disabled, stops the
# server and deletes the data directory. No application file is modified. Logs go to scratch/B/runs/<label>/.
set -uo pipefail

label="${1:?label}"; sha="${2:?sha}"
REPO=/projects/sandbox/ROVA/.worktrees/differential-audit
S=/projects/sandbox/ROVA/.worktrees/differential-audit/.agents/tasks/rova-differential-audit/scratch/B
WT=/projects/sandbox/ROVA/.worktrees/diffaudit-b-$label
PY=/root/.pyenv/versions/3.12.13/bin/python3.12
PORT=55442
OUT="$S/runs/$label/probes"
mkdir -p "$OUT"

if [[ ! -d "$WT" ]]; then
  git -C "$REPO" worktree add --detach "$WT" "$sha" >"$OUT/worktree.log" 2>&1 || { cat "$OUT/worktree.log"; exit 3; }
fi
[[ "$(git -C "$WT" rev-parse HEAD)" == "$(git -C "$REPO" rev-parse "$sha")" ]] || { echo "worktree HEAD mismatch"; exit 3; }
echo "worktree HEAD $(git -C "$WT" rev-parse HEAD)" >"$OUT/head.txt"

# PostgreSQL 16 + PostGIS 3.4 from conda-forge (installed once under scratch/B/pg).
PG="$S/pg"; PGBIN="$PG/bin"
if [[ ! -x "$PGBIN/postgres" ]]; then
  mkdir -p "$S/mamba/home/.conda"
  (cd "$S/mamba" && curl -sSL -m 300 https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba)
  HOME="$S/mamba/home" MAMBA_ROOT_PREFIX="$S/mamba/root" "$S/mamba/bin/micromamba" create -y -q -p "$PG" -c conda-forge \
    --override-channels postgresql=16 postgis=3.4 >"$S/pg-install.log" 2>&1 || { tail -20 "$S/pg-install.log"; exit 3; }
fi

# Locked virtualenv (shared by all labels, re-synced to each ref's uv.lock).
(cd "$WT/backend" && UV_PROJECT_ENVIRONMENT="$S/env" UV_CACHE_DIR="$S/uv-cache" PYTHONDONTWRITEBYTECODE=1 \
  uv sync --frozen --group ingest --python "$PY" >"$OUT/uv-sync.log" 2>&1) || { tail -20 "$OUT/uv-sync.log"; exit 3; }

PGDATA="$S/pgdata-$label"; PGRUN="$S/pgrun-$label"
SOCK=$(mktemp -d /tmp/pgb.XXXXXX)
rm -rf "$PGDATA" "$PGRUN"; mkdir -p "$PGDATA" "$PGRUN"
chown 65534 "$PGDATA" "$PGRUN" "$SOCK"; chmod 700 "$PGDATA"
as_pg() { setpriv --reuid=65534 env HOME="$PGRUN" LANG=C.UTF-8 "$@"; }
as_pg "$PGBIN/initdb" -D "$PGDATA" -U rova --auth=trust -E UTF8 >"$OUT/initdb.log" 2>&1 || { tail -20 "$OUT/initdb.log"; exit 3; }
as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -l "$PGRUN/pg.log" -w -o "-p $PORT -h 127.0.0.1 -k $SOCK" start >/dev/null || { tail -20 "$PGRUN/pg.log"; exit 3; }
cleanup() {
  as_pg "$PGBIN/pg_ctl" -D "$PGDATA" -m fast -w stop >/dev/null 2>&1 || true
  cp "$PGRUN/pg.log" "$OUT/pg.log" 2>/dev/null || true
  rm -rf "$PGDATA" "$PGRUN"
  echo "postgres stopped; data directory removed" >>"$OUT/summary.txt"
}
trap cleanup EXIT
"$PGBIN/psql" -h 127.0.0.1 -p $PORT -U rova -d postgres -qc "create database rova_audit_b" || exit 3
DBURL="postgresql+asyncpg://rova@127.0.0.1:$PORT/rova_audit_b"

# External providers off (same set as the baseline harness), proxies sent to a closed port, env rebuilt with env -i.
run() {
  local name="$1"; shift
  local start end rc
  start=$(date +%s)
  ( cd "$WT/backend" && env -i \
    PATH="$S/env/bin:$PGBIN:/root/.local/bin:/usr/bin:/bin" HOME="$S/home" LANG=C.UTF-8 \
    PYTHONDONTWRITEBYTECODE=1 AUDIT_TMP="$OUT" UV_PROJECT_ENVIRONMENT="$S/env" UV_CACHE_DIR="$S/uv-cache" \
    HTTP_PROXY=http://127.0.0.1:9 HTTPS_PROXY=http://127.0.0.1:9 ALL_PROXY=http://127.0.0.1:9 \
    http_proxy=http://127.0.0.1:9 https_proxy=http://127.0.0.1:9 all_proxy=http://127.0.0.1:9 \
    NO_PROXY=127.0.0.1,localhost,test,bench,sim no_proxy=127.0.0.1,localhost,test,bench,sim \
    ROVA_DATABASE_URL="$DBURL" ROVA_TEST_DATABASE_URL="$DBURL" \
    ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC= \
    ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED=false \
    ROVA_WIKIDATA_INGESTION_ENABLED=false ROVA_STORAGE_BACKEND=local \
    "$@" ) >"$OUT/$name.log" 2>&1
  rc=$?
  end=$(date +%s)
  echo "$name rc=$rc seconds=$((end-start))" >>"$OUT/summary.txt"
}
mkdir -p "$S/home"
: >"$OUT/summary.txt"
# Probe files are copied into the disposable worktree's tests/ directory (so the repository fixtures apply) and
# removed again before the script exits.
cp "$S/probes/test_agentb_probes.py" "$WT/backend/tests/test_zz_auditb_probes.py"
cp "$S/probes/test_agenti_probes.py" "$WT/backend/tests/test_zz_auditi_probes.py"
trap 'rm -f "$WT/backend/tests/test_zz_auditb_probes.py" "$WT/backend/tests/test_zz_auditi_probes.py"; cleanup' EXIT
run probes_b pytest -p no:cacheprovider -q -rfE --junitxml="$OUT/probes_b_junit.xml" tests/test_zz_auditb_probes.py
run probes_i pytest -p no:cacheprovider -q -rfE --junitxml="$OUT/probes_i_junit.xml" tests/test_zz_auditi_probes.py
DBURL="postgresql+asyncpg://rova@127.0.0.1:9/no_database"
run nodb python "$S/probes/nodb_probes.py"
run xff python "$S/probes/xff_probe.py"
cat "$OUT/summary.txt"
