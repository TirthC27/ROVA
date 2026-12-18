#!/usr/bin/env bash
# Demo/live isolation checks against real databases (no Docker needed with scripts/with_local_pg.sh):
#   1. demo DB is flagged by the leak check          2. a fresh live DB stamps 'live' and is clean
#   3. live API start-up refuses the demo DB          4. demo API start-up refuses the live DB
#   5. the demo seed refuses a live-named DB          6. the demo seed refuses when ROVA_MODE=live
# Usage: DEMO_URL=... LIVE_URL=... scripts/verify_isolation.sh   (LIVE_URL must point at an empty, migrated DB)
set -uo pipefail
fail=0
check() { if [[ "$2" == "$3" ]]; then echo "ok   $1"; else echo "FAIL $1 (got '$2', want '$3')"; fail=1; fi; }
start() {  # run the same start-up guard the API runs in its lifespan
  ROVA_MODE="$1" ROVA_DATABASE_URL="$2" uv run python -c "
import asyncio, sys
from app.core.db import get_sessionmaker, dispose_engine
from app.core.mode import ensure_mode, ModeMismatch
async def m():
    try:
        async with get_sessionmaker()() as s: print(await ensure_mode(s))
    except ModeMismatch as e: print('refused'); print(e, file=sys.stderr)
    finally: await dispose_engine()
asyncio.run(m())" 2>/dev/null
}
ROVA_DATABASE_URL="$DEMO_URL" uv run python scripts/verify_no_demo_data.py >/dev/null; check "leak check flags demo DB" "$?" "1"
check "fresh live DB start-up" "$(start live "$LIVE_URL")" "live"
ROVA_DATABASE_URL="$LIVE_URL" uv run python scripts/verify_no_demo_data.py >/dev/null; check "leak check: live DB clean" "$?" "0"
check "live API refuses demo DB" "$(start live "$DEMO_URL")" "refused"
check "demo API refuses live DB" "$(start demo "$LIVE_URL")" "refused"
ROVA_MODE=demo ROVA_DATABASE_URL="$LIVE_URL" uv run python -m app.demo.seed --reset >/dev/null 2>&1
check "seed refuses live-named DB" "$?" "1"
ROVA_MODE=live ROVA_DATABASE_URL="$DEMO_URL" uv run python -m app.demo.seed --reset >/dev/null 2>&1
check "seed refuses ROVA_MODE=live" "$?" "1"
ROVA_DATABASE_URL="$LIVE_URL" uv run python scripts/verify_no_demo_data.py >/dev/null; check "live DB still clean afterwards" "$?" "0"
exit $fail
