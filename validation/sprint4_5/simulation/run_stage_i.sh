#!/usr/bin/env bash
# Sprint 4.5 Stage I: one profile and period, end to end, on the disposable harness.
#
#   validation/sprint4_5/simulation/run_stage_i.sh <A_concentrated|B_dispersed> <7|30> <run-dir>
#
# Run from the repository root with backend/.venv in place. The database is the harness database rova_s45
# (recreated from the canonical template `rova`, which is never written). Mock provider only; the BestTime key
# variables are unset for the whole run. Everything outside the repository goes to <run-dir>.
# Output: <run-dir>/evidence/i/<X>_<N>d/ (accounts.json holds tokens: mode 0600, never committed).
set -euo pipefail

PROFILE="${1:?profile}"
DAYS="${2:?days}"
RUN="${3:?run dir}"
KEY="${PROFILE:0:1}_${DAYS}d"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
OUT="$RUN/evidence/i/$KEY"
PLAN="$RUN/evidence/i/plan_$KEY.json"
PY="$REPO/backend/.venv/bin/python"
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
WORK="$RUN/harness"
export HERE OUT PLAN PY WORK
mkdir -p "$WORK"
mkdir -p "$OUT"

cd "$REPO/backend"
env -u ROVA_BESTTIME_API_KEY_PRIVATE -u ROVA_BESTTIME_API_KEY_PUBLIC scripts/with_local_pg.sh bash -c '
  set -euo pipefail
  H=("$PY" scripts/sprint4_5_harness.py --workdir "$WORK")
  "${H[@]}" stop
  "${H[@]}" reset
  # The clone is recreated from the template at head 0013; bring it to the head of this checkout (disposable clone only).
  ROVA_DATABASE_URL="postgresql+asyncpg://rova@127.0.0.1:${ROVA_PG_PORT:-55432}/rova_s45" "$PY" -m alembic upgrade head
  "${H[@]}" start
  trap "\"\${H[@]}\" stop" EXIT
  # Clear per-process limits and the clock, then set the compressed-replay settings (README limitations).
  "$PY" -c "
import json, urllib.request as u
def post(path, body):
    r = u.Request(\"http://127.0.0.1:8765\" + path, data=json.dumps(body).encode(), method=\"POST\",
                  headers={\"Content-Type\": \"application/json\"})
    u.urlopen(r, timeout=30).read()
post(\"/__test__/reset\", {})
post(\"/__test__/settings\", {\"rate_limit_enabled\": False, \"access_token_ttl_seconds\": 14400,
                             \"besttime_ip_hourly_triggers\": 1000000})
"
  "$PY" "$HERE/support.py" accounts --plan "$PLAN" --out "$OUT/accounts.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_before.json"
  "$PY" "$HERE/synthetic_traffic.py" run --plan "$PLAN" --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --provider-mode mock --workers 4 --out "$OUT/metrics.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_after_run.json"
  "$PY" "$HERE/support.py" delta --before "$OUT/snap_before.json" --after "$OUT/snap_after_run.json" \
    --out "$OUT/snapshot_delta.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_run.json"
  "$PY" "$HERE/synthetic_traffic.py" cleanup --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --out "$OUT/cleanup.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_cleanup.json"
'
