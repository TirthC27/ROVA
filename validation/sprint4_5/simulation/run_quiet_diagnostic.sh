#!/usr/bin/env bash
# Sprint 4.5 DEF-06: one Stage I replay with the Quiet Nearby funnel measured before cleanup.
#
#   validation/sprint4_5/simulation/run_quiet_diagnostic.sh <run-dir> <variant>
#
#   variant as_planned     the plan exactly as generated (the validation run)
#   variant budget_unlimited  same plan; BestTime forecast daily, monthly and total limits raised to 1,000,000
#                          (sensitivity only: isolates the budget)
#   variant hero_demand    same plan; every Quiet Nearby request carries fetch=demand (the S4-D1 hero assumption)
#   variant unlimited_hero hero_demand plus the unlimited budget: tests whether the ranking can produce verified
#                          alternatives when paid enrichment is allowed (sensitivity only)
#
# Same harness and steps as run_stage_i.sh (A_concentrated, 30 days, mock provider only, database rova_s45),
# except that the funnel runs before cleanup. Run from anywhere; needs backend/.venv in place. Everything written
# goes under <run-dir>, which must be outside the repository (accounts.json holds tokens; mode 0600).
set -euo pipefail

RUN="${1:?run dir}"
VARIANT="${2:?variant: as_planned | budget_unlimited | hero_demand | unlimited_hero}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SRC_PLAN="${SRC_PLAN:?set SRC_PLAN to the validation plan_A_30d.json}"
OUT="$RUN/evidence/i/A_30d"
PLAN="$RUN/evidence/i/plan_A_30d.json"
PY="$REPO/backend/.venv/bin/python"
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
WORK="$RUN/harness"
export HERE OUT PLAN PY VARIANT SRC_PLAN WORK REPO
mkdir -p "$WORK"
mkdir -p "$OUT"

"$PY" - <<'EOF'
import json, os
plan = json.load(open(os.environ["SRC_PLAN"]))
if os.environ["VARIANT"] in ("hero_demand", "unlimited_hero"):
    for user in plan["users"]:
        for e in user["events"]:
            if e["kind"] == "quiet_nearby_cache":
                e["params"] = {**(e["params"] or {}), "fetch": "demand"}
json.dump(plan, open(os.environ["PLAN"], "w"))
EOF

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
  LIMITS=""
  if [[ "$VARIANT" == "budget_unlimited" || "$VARIANT" == "unlimited_hero" ]]; then
    LIMITS=", \"besttime_forecast_daily_limit\": 1000000, \"besttime_forecast_monthly_limit\": 1000000, \"besttime_total_monthly_limit\": 1000000"
  fi
  "$PY" -c "
import json, urllib.request as u
def post(path, body):
    r = u.Request(\"http://127.0.0.1:8765\" + path, data=json.dumps(body).encode(), method=\"POST\",
                  headers={\"Content-Type\": \"application/json\"})
    u.urlopen(r, timeout=30).read()
post(\"/__test__/reset\", {})
post(\"/__test__/settings\", {\"rate_limit_enabled\": False, \"access_token_ttl_seconds\": 14400,
                             \"besttime_ip_hourly_triggers\": 1000000$LIMITS})
"
  "$PY" "$HERE/support.py" accounts --plan "$PLAN" --out "$OUT/accounts.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_before.json"
  "$PY" "$HERE/synthetic_traffic.py" run --plan "$PLAN" --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --provider-mode mock --workers 4 --out "$OUT/metrics.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_after_run.json"
  "$PY" "$HERE/support.py" delta --before "$OUT/snap_before.json" --after "$OUT/snap_after_run.json" \
    --out "$OUT/snapshot_delta.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_run.json"
  # Funnel on the database the API just wrote (rova_s45). Read-only; the canonical rova database is not touched.
  PYTHONPATH="$REPO/backend" ROVA_DATABASE_URL="postgresql+asyncpg://rova@127.0.0.1:${ROVA_PG_PORT:-55432}/rova_s45" \
    "$PY" "$HERE/quiet_funnel.py" --plan "$PLAN" --out "$OUT/quiet_funnel.json"
  "$PY" "$HERE/synthetic_traffic.py" cleanup --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --out "$OUT/cleanup.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_cleanup.json"
'
