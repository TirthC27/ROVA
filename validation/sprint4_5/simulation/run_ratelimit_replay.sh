#!/usr/bin/env bash
# Sprint 4.5 E-06: Stage I replay (Profile A, 30 days) with rate limits ON and one source address per synthetic user.
#
#   validation/sprint4_5/simulation/run_ratelimit_replay.sh <run-dir>
#
# The harness server trusts 127.0.0.1 as the reverse proxy (FORWARDED_ALLOW_IPS=127.0.0.1), so each user's
# X-Forwarded-For address counts against its own per-IP limit. Mock provider only. Cleanup and integrity run after.
set -euo pipefail
RUN="${1:?run dir}"
HERE="$(cd "$(dirname "$0")" && pwd)"
REPO="$(cd "$HERE/../../.." && pwd)"
SRC_PLAN="${SRC_PLAN:?set SRC_PLAN to the validation plan_A_30d.json}"
OUT="$RUN/evidence/i/A_30d_ratelimit"
PLAN="$RUN/evidence/i/plan_A_30d.json"
PY="$REPO/backend/.venv/bin/python"
WORK="$RUN/harness"
export HERE OUT PLAN PY WORK SRC_PLAN REPO
mkdir -p "$OUT" "$WORK"
cp "$SRC_PLAN" "$PLAN"
cd "$REPO/backend"
env -u ROVA_BESTTIME_API_KEY_PRIVATE -u ROVA_BESTTIME_API_KEY_PUBLIC scripts/with_local_pg.sh bash -c '
  set -euo pipefail
  H=("$PY" scripts/sprint4_5_harness.py --workdir "$WORK")
  "${H[@]}" stop
  "${H[@]}" reset
  ROVA_DATABASE_URL="postgresql+asyncpg://rova@127.0.0.1:${ROVA_PG_PORT:-55432}/rova_s45" "$PY" -m alembic upgrade head
  "${H[@]}" start --forwarded-allow-ips 127.0.0.1
  trap "\"\${H[@]}\" stop" EXIT
  "$PY" -c "
import json, urllib.request as u
def post(path, body):
    r = u.Request(\"http://127.0.0.1:8765\" + path, data=json.dumps(body).encode(), method=\"POST\",
                  headers={\"Content-Type\": \"application/json\"})
    u.urlopen(r, timeout=30).read()
post(\"/__test__/reset\", {})
post(\"/__test__/settings\", {\"rate_limit_enabled\": True, \"access_token_ttl_seconds\": 14400})
"
  "$PY" "$HERE/support.py" accounts --plan "$PLAN" --out "$OUT/accounts.json" --spread-sources
  "$PY" "$HERE/synthetic_traffic.py" run --plan "$PLAN" --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --provider-mode mock --workers 4 --spread-sources --out "$OUT/metrics.json"
  "$PY" "$HERE/synthetic_traffic.py" cleanup --base-url http://127.0.0.1:8765 \
    --accounts "$OUT/accounts.json" --out "$OUT/cleanup.json"
  "$PY" "$HERE/support.py" integrity --out "$OUT/integrity_after_cleanup.json"
'
