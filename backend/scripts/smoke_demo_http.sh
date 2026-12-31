#!/usr/bin/env bash
# HTTP smoke test of a demo backend: starts uvicorn (unless SMOKE_BASE_URL points at a running one), then checks
# readiness, environment, contract hash, demo sign-in, simulated Trip Pass purchases and a ranged map download.
#   ROVA_MODE=demo ROVA_DATABASE_URL=... (+ secrets) scripts/smoke_demo_http.sh
set -uo pipefail
PORT="${SMOKE_PORT:-8000}"
BASE="${SMOKE_BASE_URL:-}"
PID=""
if [[ -z "$BASE" ]]; then
  BASE="http://127.0.0.1:${PORT}"
  uv run uvicorn app.main:app --host 127.0.0.1 --port "$PORT" >"${SMOKE_LOG:-/tmp/rova-smoke.log}" 2>&1 &
  PID=$!
  trap '[[ -n "$PID" ]] && kill "$PID" 2>/dev/null' EXIT
  for _ in $(seq 1 40); do curl -sf "$BASE/readyz" >/dev/null && break; sleep 1; done
fi
fail=0
check() { if [[ "$2" == "$3" ]]; then echo "ok   $1"; else echo "FAIL $1 (got '$2', want '$3')"; fail=1; fi; }
json() { python3 -c "import json,sys; d=json.load(sys.stdin); print($1)"; }

check "readyz mode" "$(curl -s "$BASE/readyz" | json 'd.get("mode")')" "demo"
check "environment simulated" "$(curl -s "$BASE/api/v1/environment" | json 'd["simulated_data"]')" "True"
want=$(cut -d' ' -f1 "$(dirname "$0")/../../contracts/openapi.sha256")
got=$(curl -s "$BASE/api/v1/openapi.json" | uv run python -c "
import json,sys,yaml,hashlib
spec=json.load(sys.stdin)
hdr=('# ROVA canonical API contract. GENERATED from backend/ by scripts/export_openapi.py.\n'
     '# Do not edit by hand. Owner: Kiro Cloud. Consumers pin \`info.version\` + contracts/openapi.sha256.\n')
print(hashlib.sha256((hdr+yaml.safe_dump(spec, sort_keys=False, allow_unicode=True, width=120)).encode()).hexdigest())" 2>/dev/null)
check "served contract == contracts/openapi.yaml" "$got" "$want"
TOK=$(curl -s -X POST "$BASE/api/v1/auth/demo" -H 'content-type: application/json' -d '{"account":"traveller"}' | json 'd["access_token"]')
check "demo sign-in" "$([[ -n "$TOK" ]] && echo yes)" "yes"
H="Authorization: Bearer $TOK"
check "demo traveller location authorized" "$(curl -s "$BASE/api/v1/me/location-authorization" -H "$H" | json 'd["status"]')" "granted"
NOW=$(date -u +%Y-%m-%dT%H:%M:%SZ)
check "coordinate observations off by default" "$(curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/v1/crowds/observations" -H "$H" \
  -H 'content-type: application/json' -d "{\"observations\":[{\"lat\":15.0469,\"lon\":73.975,\"accuracy_m\":10,\"observed_at\":\"$NOW\"}]}")" "503"
ACCT=$(curl -s "$BASE/api/v1/plans?market=IN" -H "$H" | json 'd["billing_account_id"]')
buy() { curl -s -o /dev/null -w '%{http_code}' -X POST "$BASE/api/v1/billing/verify" -H "$H" -H 'content-type: application/json' \
  -d "{\"provider\":\"demo\",\"kind\":\"trip_pass\",\"product_id\":\"demo.trip_pass_in_day\",\"purchase_token\":\"demo:$ACCT:demo.trip_pass_in_day:$1:smoke$1x$RANDOM$RANDOM\"}"; }
check "trip pass 0 days rejected" "$(buy 0)" "422"
check "trip pass 2 days rejected" "$(buy 2)" "422"
check "trip pass 14 days granted" "$(buy 14)" "200"
R=$(curl -s "$BASE/api/v1/maps/regions?q=south" | json 'd["items"][0]["id"]')
U=$(curl -s "$BASE/api/v1/maps/regions/$R/manifest" -H "$H" | json '[a["url"] for a in d["assets"] if a["role"]=="tiles"][0]')
check "ranged map download" "$(curl -s -o /dev/null -w '%{http_code}:%{size_download}' -H 'Range: bytes=0-1023' "$U")" "206:1024"
exit $fail
