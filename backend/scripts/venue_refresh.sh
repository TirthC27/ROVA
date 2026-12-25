#!/usr/bin/env bash
# Scheduled OSM venue refresh: the single entry point for every host (cron or systemd timer on a developer
# machine or worker host, EC2 user-data started by a scheduler). Runs from a backend checkout after
# `uv sync --group ingest`. See deploy/venue-refresh/README.md.
#
#   ROVA_DATABASE_URL=... scripts/venue_refresh.sh [scheduled options, e.g. --max-extracts 1 --countries IN]
#
# Environment:
#   ROVA_DATABASE_URL            required
#   ROVA_VENUE_WORK_DIR          downloads, filter checkpoints and the host lock (default ./var/osm)
#   ROVA_VENUE_LOG_DIR           per-run log files and venue-refresh.jsonl (default ./var/log)
#   ROVA_VENUE_REFRESH_RETRIES   extra attempts for failed extracts (default 2); never for resource blocks
#   ROVA_VENUE_REFRESH_BACKOFF_S base backoff before a retry, multiplied by the attempt number (default 300)
#   ROVA_VENUE_REFRESH_CMD       testing only: replaces the CLI prefix
#                                `uv run --group ingest python scripts/venue_ingest.py` (word-split)
#
# Behaviour: one refresh per host at a time (flock on $ROVA_VENUE_WORK_DIR/.refresh.lock; a second invocation
# logs "already running" and exits 0; the pipeline's PostgreSQL advisory lock still guards each extract).
# Runs `venue_ingest.py scheduled` at low CPU and idle I/O priority. Extracts that failed are retried with
# `venue_ingest.py run --update --extract KEY`; the pipeline resumes from the partial download and completed
# filter passes. Writes venue-refresh-<UTC time>-<pid>.log and appends one JSON summary line to
# venue-refresh.jsonl. Log and result files older than 30 days are deleted.
# Exit codes: 0 nothing failed (including "nothing due" and "already running"), 1 an extract failed after all
# retries or the CLI failed, 3 only resource blocks (disk/memory), 130 interrupted by a signal.
set -euo pipefail

cd "$(dirname "${BASH_SOURCE[0]}")/.."  # backend/
: "${ROVA_DATABASE_URL:?ROVA_DATABASE_URL is required}"
WORK_DIR="${ROVA_VENUE_WORK_DIR:-./var/osm}"
LOG_DIR="${ROVA_VENUE_LOG_DIR:-./var/log}"
RETRIES="${ROVA_VENUE_REFRESH_RETRIES:-2}"
BACKOFF_S="${ROVA_VENUE_REFRESH_BACKOFF_S:-300}"
export ROVA_VENUE_WORK_DIR="$WORK_DIR"
export PYTHONUNBUFFERED=1  # progress lines reach the log file while the import runs
mkdir -p "$WORK_DIR" "$LOG_DIR"

ID="$(date -u +%Y%m%dT%H%M%SZ)-$$"
LOG="$LOG_DIR/venue-refresh-$ID.log"
JSONL="$LOG_DIR/venue-refresh.jsonl"
START="$(date -u +%FT%TZ)"
START_S="$(date +%s)"
log() { printf '%s venue-refresh[%s] %s\n' "$(date -u +%FT%TZ)" "$$" "$*" | tee -a "$LOG" >&2; }

if command -v python3 >/dev/null 2>&1; then PY=(python3); else PY=(uv run --no-project python); fi
RESULTS=()  # result files of all attempts, in order

summary() {  # $1 exit code, $2 status
  "${PY[@]}" - "$1" "$2" "$START" "$(date -u +%FT%TZ)" "$(( $(date +%s) - START_S ))" "$LOG" \
    "${RESULTS[@]+"${RESULTS[@]}"}" >>"$JSONL" <<'PY'
import json, socket, sys
rc, status, start, end, dur, log, *files = sys.argv[1:]
plan, extracts, attempts = {}, {}, 0
for path in files:
    try:
        res = json.loads(open(path).read())
    except (OSError, ValueError):
        continue
    attempts += 1
    if res.get("command") == "scheduled":
        plan = {k: res.get(k) for k in ("due", "selected", "deferred")}
    for r in res.get("results", []):
        e = extracts.setdefault(r["extract"], {"attempts": 0, "elapsed_s": 0.0, "run_ids": []})
        e["attempts"] += 1
        e["elapsed_s"] = round(e["elapsed_s"] + (r.get("elapsed_s") or 0), 1)
        if r.get("run_id") is not None:
            e["run_ids"].append(r["run_id"])
        e.update({k: v for k, v in r.items() if k not in ("extract", "elapsed_s", "run_id", "started_at")})
count = lambda *s: sum(1 for e in extracts.values() if e["status"] in s)  # noqa: E731
print(json.dumps({
    "event": "venue_refresh", "host": socket.gethostname(), "start": start, "end": end,
    "duration_s": int(dur), "exit_code": int(rc), "status": status, "cli_attempts": attempts,
    **plan, "done": count("succeeded", "skipped"), "succeeded": count("succeeded"), "skipped": count("skipped"),
    "failed": count("failed"), "blocked": count("blocked"), "extracts": extracts, "log": log,
}, default=str))
PY
}

find "$LOG_DIR" -maxdepth 1 -type f \( -name 'venue-refresh-*.log' -o -name 'venue-refresh-*.json' \) \
  -mtime +30 -delete 2>/dev/null || true

exec 9>"$WORK_DIR/.refresh.lock"
if ! flock -n 9; then
  log "already running (lock held on $WORK_DIR/.refresh.lock); nothing to do"
  summary 0 already_running
  exit 0
fi

PRIO=()
cur_nice="$(nice)"
if (( cur_nice < 10 )); then PRIO+=(nice -n "$(( 10 - cur_nice ))"); fi
if command -v ionice >/dev/null 2>&1 && ionice -c3 true 2>/dev/null; then PRIO+=(ionice -c3); fi
if [[ -n "${ROVA_VENUE_REFRESH_CMD:-}" ]]; then
  read -r -a CLI <<<"$ROVA_VENUE_REFRESH_CMD"
else
  CLI=(uv run --group ingest python scripts/venue_ingest.py)
fi

# Options forwarded to retries (`run --update --extract KEY`): everything except selection options.
RETRY_OPTS=()
skip=0
for arg in "$@"; do
  if (( skip )); then skip=0; continue; fi
  case "$arg" in
    --max-extracts|--countries) skip=1 ;;
    --max-extracts=*|--countries=*) ;;
    *) RETRY_OPTS+=("$arg") ;;
  esac
done

INTERRUPTED=0
trap 'INTERRUPTED=1' INT TERM
n=0
invoke() {  # run the CLI once; sets RC and appends the result file
  n=$(( n + 1 ))
  local res="$LOG_DIR/venue-refresh-$ID.attempt$n.json"
  rm -f "$res"
  log "attempt $n: ${CLI[*]} $*"
  set +e
  "${PRIO[@]+"${PRIO[@]}"}" "${CLI[@]}" "$@" --result-file "$res" >>"$LOG" 2>&1 </dev/null
  RC=$?
  set -e
  [[ -f "$res" ]] && RESULTS+=("$res")
  log "attempt $n: exit $RC"
  LAST_RESULT="$res"
}
statuses() {  # "<key> <status>" per extract in a result file
  [[ -f "$1" ]] || return 0
  "${PY[@]}" -c 'import json,sys; [print(r["extract"], r["status"]) for r in json.load(open(sys.argv[1]))["results"]]' "$1"
}

log "start: work dir $WORK_DIR, log dir $LOG_DIR, retries $RETRIES, priority '${PRIO[*]:-none}'"
invoke scheduled "$@"
if (( INTERRUPTED )); then log "interrupted by signal"; summary 130 interrupted; exit 130; fi
if [[ ! -f "$LAST_RESULT" ]]; then
  # The CLI stopped before choosing extracts (argument error, database unreachable, crash): retry as a whole
  # unless it was a usage error.
  attempt=0
  while [[ ! -f "$LAST_RESULT" && $RC -ne 2 && $attempt -lt $RETRIES ]]; do
    attempt=$(( attempt + 1 ))
    log "no result (exit $RC); retry $attempt/$RETRIES in $(( BACKOFF_S * attempt ))s"
    sleep "$(( BACKOFF_S * attempt ))" || true
    if (( INTERRUPTED )); then log "interrupted by signal"; summary 130 interrupted; exit 130; fi
    invoke scheduled "$@"
    if (( INTERRUPTED )); then log "interrupted by signal"; summary 130 interrupted; exit 130; fi
  done
  if [[ ! -f "$LAST_RESULT" ]]; then log "scheduled command failed without a result (exit $RC)"; summary 1 error; exit 1; fi
fi
NOTHING_DUE=0
if grep -q '"due": \[\]' "$LAST_RESULT"; then NOTHING_DUE=1; log "nothing due"; fi

declare -A FINAL=()
while read -r key st; do FINAL[$key]=$st; done < <(statuses "$LAST_RESULT")
attempt=0
while (( attempt < RETRIES )); do
  failed=()
  for key in "${!FINAL[@]}"; do [[ ${FINAL[$key]} == failed ]] && failed+=("$key"); done
  (( ${#failed[@]} )) || break
  attempt=$(( attempt + 1 ))
  log "retry $attempt/$RETRIES for ${failed[*]} in $(( BACKOFF_S * attempt ))s (resumes from checkpoints)"
  sleep "$(( BACKOFF_S * attempt ))" || true
  if (( INTERRUPTED )); then log "interrupted by signal"; summary 130 interrupted; exit 130; fi
  for key in "${failed[@]}"; do
    invoke run --update --extract "$key" "${RETRY_OPTS[@]+"${RETRY_OPTS[@]}"}"
    if (( INTERRUPTED )); then log "interrupted by signal"; summary 130 interrupted; exit 130; fi
    st="$(statuses "$LAST_RESULT" | awk -v k="$key" '$1 == k {print $2}')"
    FINAL[$key]="${st:-failed}"
  done
done

rc=0
status=ok
for key in "${!FINAL[@]}"; do
  log "final: $key ${FINAL[$key]}"
  if [[ ${FINAL[$key]} == failed ]]; then rc=1; status=failed;
  elif [[ ${FINAL[$key]} == blocked && $rc -eq 0 ]]; then rc=3; status=blocked; fi
done
if (( ${#FINAL[@]} == 0 )); then
  if (( NOTHING_DUE )); then status=nothing_due; else status=none_selected; fi
fi
summary "$rc" "$status"
log "end: exit $rc ($status)"
exit "$rc"
