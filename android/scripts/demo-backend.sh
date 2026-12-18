#!/usr/bin/env bash
# ROVA demo backend launcher for WSL (Ubuntu). Demo mode only; never use for live/production.
#   demo-backend.sh [start|stop|status|reset|logs]     (default: start)
# start  : starts PostgreSQL if needed, loads $HOME/rova-demo.env, syncs the venv if needed, runs
#          `alembic upgrade head`, seeds once if the database is empty, starts uvicorn + worker (pid files)
#          and waits for /readyz.
# stop   : stops uvicorn + worker.
# status : prints process state and /readyz.
# reset  : `seed --reset --with-maps` (reuses map files already in storage), restarts the worker.
# logs   : tails the API and worker logs (Ctrl+C to exit).
# One-time setup is described in docs/android/DEMO_BACKEND_SETUP.md.
set -euo pipefail

SCRIPT_DIR=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd "$SCRIPT_DIR/../.." && pwd)
BACKEND="$REPO/backend"
ENV_FILE="${ROVA_DEMO_ENV:-$HOME/rova-demo.env}"
LOG_DIR="$HOME/rova-logs"
RUN_DIR="$HOME/rova-run"
API_PID="$RUN_DIR/api.pid"
WORKER_PID="$RUN_DIR/worker.pid"
PORT="${ROVA_DEMO_PORT:-8000}"
BASE="http://127.0.0.1:$PORT"
export PATH="$HOME/.local/bin:$HOME/bin:$PATH"

log() { printf '[demo-backend] %s\n' "$*"; }
die() { printf '[demo-backend] ERROR: %s\n' "$*" >&2; exit 1; }

load_env() {
  [[ -f "$ENV_FILE" ]] || die "$ENV_FILE not found (see docs/android/DEMO_BACKEND_SETUP.md)"
  set -a
  # shellcheck disable=SC1090
  source "$ENV_FILE"
  set +a
  [[ "${ROVA_MODE:-}" == "demo" ]] || die "ROVA_MODE must be demo in $ENV_FILE"
  : "${UV_PROJECT_ENVIRONMENT:=$HOME/rova-backend-venv}"
  export UV_PROJECT_ENVIRONMENT
  VENV="$UV_PROJECT_ENVIRONMENT"
  MAPS_BUILD_DATE="${ROVA_DEMO_MAPS_BUILD_DATE:-20261216}"
  PG_URL="${ROVA_DATABASE_URL/+asyncpg/}"
  mkdir -p "$LOG_DIR" "$RUN_DIR" "${ROVA_LOCAL_STORAGE_DIR:?ROVA_LOCAL_STORAGE_DIR missing}"
}

ensure_postgres() {
  if pg_isready -h localhost -p 5432 -q 2>/dev/null; then return; fi
  log "starting PostgreSQL"
  sudo -n systemctl start postgresql 2>/dev/null || sudo -n pg_ctlcluster 16 main start 2>/dev/null || true
  for _ in $(seq 1 20); do pg_isready -h localhost -p 5432 -q 2>/dev/null && return; sleep 1; done
  die "PostgreSQL is not running. Start it as root: wsl -d Ubuntu -u root -- systemctl start postgresql"
}

ensure_venv() {
  local marker="$VENV/.rova-uv-lock.sha256" want
  want=$(sha256sum "$BACKEND/uv.lock" | cut -d' ' -f1)
  if [[ ! -x "$VENV/bin/uvicorn" || "$(cat "$marker" 2>/dev/null)" != "$want" ]]; then
    log "uv sync (venv: $VENV)"
    (cd "$BACKEND" && uv sync --frozen)
    echo "$want" > "$marker"
  fi
}

migrate() {
  log "alembic upgrade head"
  (cd "$BACKEND" && "$VENV/bin/alembic" upgrade head)
}

pid_alive() {  # pidfile pattern
  local pid
  [[ -f "$1" ]] || return 1
  pid=$(cat "$1")
  [[ -n "$pid" ]] && kill -0 "$pid" 2>/dev/null && tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q -- "$2"
}

start_api() {
  if pid_alive "$API_PID" "app.main:app"; then log "api already running (pid $(cat "$API_PID"))"; return; fi
  if curl -s -o /dev/null --max-time 2 "$BASE/readyz"; then
    die "port $PORT is already serving something not started by this script; stop it first"
  fi
  log "starting api on 0.0.0.0:$PORT (log $LOG_DIR/api.log)"
  cd "$BACKEND"
  setsid nohup "$VENV/bin/uvicorn" app.main:app --host 0.0.0.0 --port "$PORT" >>"$LOG_DIR/api.log" 2>&1 < /dev/null &
  echo $! > "$API_PID"
  cd - >/dev/null
}

start_worker() {
  if pid_alive "$WORKER_PID" "app.workers.run"; then log "worker already running (pid $(cat "$WORKER_PID"))"; return; fi
  log "starting worker (log $LOG_DIR/worker.log)"
  cd "$BACKEND"
  setsid nohup "$VENV/bin/python" -m app.workers.run >>"$LOG_DIR/worker.log" 2>&1 < /dev/null &
  echo $! > "$WORKER_PID"
  cd - >/dev/null
}

stop_one() {  # name pidfile pattern
  if pid_alive "$2" "$3"; then
    local pid; pid=$(cat "$2")
    log "stopping $1 (pid $pid)"
    kill "$pid" 2>/dev/null || true
    for _ in $(seq 1 15); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
    kill -9 "$pid" 2>/dev/null || true
  else
    log "$1 not running"
  fi
  rm -f "$2"
}

wait_ready() {
  for _ in $(seq 1 60); do
    if curl -sf --max-time 2 "$BASE/readyz" >/dev/null; then return 0; fi
    pid_alive "$API_PID" "app.main:app" || die "api exited during start-up; see $LOG_DIR/api.log"
    sleep 1
  done
  die "api not ready after 60 s; see $LOG_DIR/api.log"
}

seed() {
  log "seed --reset --with-maps --build-date $MAPS_BUILD_DATE (log $LOG_DIR/seed.log)"
  (cd "$BACKEND" && "$VENV/bin/python" -m app.demo.seed --reset --with-maps --build-date "$MAPS_BUILD_DATE") \
    2> >(tee -a "$LOG_DIR/seed.log" >&2) | tee -a "$LOG_DIR/seed.log"
}

seeded() {
  [[ "$(psql "$PG_URL" -tAc "select count(*) from users" 2>/dev/null || echo 0)" -gt 0 ]]
}

status() {
  if pid_alive "$API_PID" "app.main:app"; then log "api     running (pid $(cat "$API_PID"))"; else log "api     stopped"; fi
  if pid_alive "$WORKER_PID" "app.workers.run"; then log "worker  running (pid $(cat "$WORKER_PID"))"; else log "worker  stopped"; fi
  if pg_isready -h localhost -p 5432 -q 2>/dev/null; then log "postgres ready"; else log "postgres not running"; fi
  log "readyz: $(curl -s --max-time 3 "$BASE/readyz" || echo unreachable)"
  log "base url for the app: ${ROVA_API_BASE_URL:-unset} (adb reverse tcp:$PORT tcp:$PORT)"
}

cmd="${1:-start}"
case "$cmd" in
  start)
    load_env; ensure_postgres; ensure_venv; migrate
    if ! seeded; then log "database is empty: running first seed"; seed; fi
    start_api; start_worker; wait_ready; status ;;
  stop)
    load_env; stop_one worker "$WORKER_PID" "app.workers.run"; stop_one api "$API_PID" "app.main:app" ;;
  status)
    load_env; status ;;
  reset)
    load_env; ensure_postgres; ensure_venv; migrate
    stop_one worker "$WORKER_PID" "app.workers.run"
    seed
    start_api; start_worker; wait_ready
    log "demo data reset: existing app sessions are now invalid (sign in again)"
    status ;;
  logs)
    load_env; touch "$LOG_DIR/api.log" "$LOG_DIR/worker.log"; tail -n 50 -F "$LOG_DIR/api.log" "$LOG_DIR/worker.log" ;;
  *)
    echo "usage: $0 [start|stop|status|reset|logs]" >&2; exit 2 ;;
esac
