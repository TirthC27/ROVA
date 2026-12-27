#!/usr/bin/env bash
# Sprint 4.5 clock fix: a 100-user replay on a controlled simulated clock, with demand-based Quiet Nearby.
#
#   validation/sprint4_5/simulation/run_simulated_replay.sh <run-dir> <A|B> <protected-share>
#
#   A  Profile A (concentrated), plan_A_30d.json      B  Profile B (dispersed), plan_B_30d.json
#   protected-share  0 (shared budget, the current production behaviour), 0.25, 0.5 or 0.75
#
# Quiet Nearby requests send fetch=demand (the Android hero, which opens Quiet Nearby). Mock provider only. The
# harness server clock is moved to each event's planned instant (production code is unchanged). Global daily,
# monthly and per-operation limits are the production values. Cleanup and integrity run afterwards.
set -euo pipefail
RUN="${1:?run dir}"
PROFILE="${2:?A or B}"
SHARE="${3:?protected share}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
case "$PROFILE" in A) SRC="${EVIDENCE:?set EVIDENCE to the validation evidence dir}/i/plan_A_30d.json"; KEY=A_30d ;;
  B) SRC="${EVIDENCE:?set EVIDENCE}/i/plan_B_30d.json"; KEY=B_30d ;; *) echo "profile"; exit 2 ;; esac
OUT="$RUN/evidence/i/${KEY}_sim_share${SHARE}"
PLAN="$OUT/plan_demand.json"
PY="$REPO/backend/.venv/bin/python"
WORK="$RUN/harness"
export HERE OUT PLAN PY WORK SRC SHARE REPO
mkdir -p "$OUT" "$WORK"
"$PY" - <<'PYEOF'
import json, os
plan = json.load(open(os.environ["SRC"]))
for user in plan["users"]:
    for e in user["events"]:
        if e["kind"] == "quiet_nearby_cache":
            e["params"] = {**(e["params"] or {}), "fetch": "demand"}  # Android hero: fetch=demand
json.dump(plan, open(os.environ["PLAN"], "w"))
PYEOF
cd "$REPO/backend"
env -u ROVA_BESTTIME_API_KEY_PRIVATE -u ROVA_BESTTIME_API_KEY_PUBLIC scripts/with_local_pg.sh bash -c '
  set -euo pipefail
  H=("$PY" scripts/sprint4_5_harness.py --workdir "$WORK")
  "${H[@]}" stop
  "${H[@]}" reset
  ROVA_DATABASE_URL="postgresql+asyncpg://rova@127.0.0.1:${ROVA_PG_PORT:-55432}/rova_s45" "$PY" -m alembic upgrade head
  "${H[@]}" start
  trap "\"\${H[@]}\" stop" EXIT
  "$PY" -c "
import json, urllib.request as u
def post(path, body):
    r = u.Request(\"http://127.0.0.1:8765\" + path, data=json.dumps(body).encode(), method=\"POST\",
                  headers={\"Content-Type\": \"application/json\"})
    u.urlopen(r, timeout=30).read()
post(\"/__test__/reset\", {})
post(\"/__test__/settings\", {\"rate_limit_enabled\": False, \"access_token_ttl_seconds\": 40 * 86400,
                             \"besttime_ip_hourly_triggers\": 1000000,
                             \"besttime_quiet_nearby_protected_share\": float(\"$SHARE\")})
"
  "$PY" "$HERE/support.py" accounts --plan "$PLAN" --out "$OUT/accounts.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_before.json"
  "$PY" "$HERE/synthetic_traffic.py" run --plan "$PLAN" --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --provider-mode mock --simulated-clock --out "$OUT/metrics.json"
  "$PY" "$HERE/support.py" snapshot --out "$OUT/snap_after_run.json"
  "$PY" "$HERE/support.py" delta --before "$OUT/snap_before.json" --after "$OUT/snap_after_run.json" \
    --out "$OUT/snapshot_delta.json"
  # BestTime usage rows of this run (simulated timestamps, trigger, status) for the budget analysis.
  psql -h 127.0.0.1 -p "${ROVA_PG_PORT:-55432}" -U rova -d rova_s45 -c "COPY (SELECT created_at, trigger, operation, \
    bucket, status, reserved_credits, charged_credits FROM besttime_usage ORDER BY id) TO STDOUT WITH CSV HEADER" \
    > "$OUT/besttime_usage.csv"
  "$PY" "$HERE/synthetic_traffic.py" cleanup --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --out "$OUT/cleanup.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_cleanup.json"
'
