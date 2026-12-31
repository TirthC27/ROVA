#!/bin/bash
# =====================================================================================================
#  ROVA Plan A adapter: EC2 user data for ONE scheduled venue refresh.
#  STATUS: NOT DEPLOYED. Documentation-grade template. Activate only after founder approval and confirmed
#  AWS credits (deploy/aws/README.md, docs/backend/INFRASTRUCTURE_COST_POLICY.md § 2 and § 11).
# =====================================================================================================
# Flow: read SSM parameters -> install uv -> fetch the pinned backend release -> run
# backend/scripts/venue_refresh.sh (the single refresh entry point, also used by systemd/cron in Plan B)
# under a hard time limit -> send the JSON summary and the log tail to CloudWatch Logs -> shutdown.
# The launch template sets InstanceInitiatedShutdownBehavior=terminate, so "shutdown -h now" terminates the
# instance and deletes its root volume (DeleteOnTermination=true).
#
# Safety limits (any one of them ends the instance):
#   1. timeout --signal=INT 6h around venue_refresh.sh (SIGINT lets the importer mark its run failed and keep
#      checkpoints, as in deploy/venue-refresh/rova-venue-refresh.service)
#   2. an OS-level "shutdown -h +380" set at boot
#   3. an external one-time EventBridge Scheduler schedule "terminate if still running" at launch + 390 min
#      (created below when /rova/refresh/guard-role-arn is set)
#   4. the EXIT trap below always calls "shutdown -h now"
#
# Assumptions to verify before activation: the AMI is Amazon Linux 2023 (dnf, python3 and AWS CLI v2
# preinstalled); the uv release assets are named uv-<arch>-unknown-linux-gnu.tar.gz with a .sha256 file.
set -euo pipefail
umask 027

PARAM_PREFIX="/rova/refresh"          # SSM Parameter Store prefix (README "Parameters")
UV_VERSION="__UV_VERSION__"           # pinned at activation; same major/minor as backend/Dockerfile (uv 0.11)
MAX_RUNTIME="6h"
OS_SHUTDOWN_MIN=380
GUARD_MIN=390
LOG_GROUP="/rova/venue-refresh"
GUARD_GROUP="rova-refresh-guard"
APP_DIR=/opt/rova
STATE_DIR=/var/lib/rova
BOOT_LOG=/var/log/rova-refresh-boot.log

exec > >(tee -a "$BOOT_LOG") 2>&1
echo "$(date -u +%FT%TZ) rova refresh instance starting"

shutdown -h "+$OS_SHUTDOWN_MIN" "rova refresh: OS-level runtime limit" || true

# ---- IMDSv2 (the launch template requires tokens; IMDSv1 is disabled) ----
IMDS_TOKEN="$(curl -fsS -X PUT http://169.254.169.254/latest/api/token \
  -H 'X-aws-ec2-metadata-token-ttl-seconds: 21600')"
imds() { curl -fsS -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" "http://169.254.169.254/latest/meta-data/$1"; }
INSTANCE_ID="$(imds instance-id)"
AWS_DEFAULT_REGION="$(imds placement/region)"
export AWS_DEFAULT_REGION
LOG_STREAM="$(date -u +%Y/%m/%d)/$INSTANCE_ID"
RC=99
GUARD_NAME=""

param() {  # param NAME [optional]  -> value of $PARAM_PREFIX/NAME (decrypted)
  local v
  if v="$(aws ssm get-parameter --name "$PARAM_PREFIX/$1" --with-decryption \
            --query Parameter.Value --output text 2>/dev/null)"; then
    printf '%s' "$v"
  elif [[ "${2:-}" == optional ]]; then
    printf ''
  else
    echo "missing required SSM parameter $PARAM_PREFIX/$1" >&2
    return 1
  fi
}

send_logs() {  # best effort: JSON summary lines + the last 500 log lines -> CloudWatch Logs
  local events
  events="$(python3 - "$RC" "$INSTANCE_ID" "$STATE_DIR/log" "$BOOT_LOG" <<'PY'
import glob, json, os, sys, time
rc, instance, log_dir, boot_log = sys.argv[1:]
now = int(time.time() * 1000)
lines = [json.dumps({"event": "rova_refresh_instance", "instance_id": instance, "exit_code": int(rc)})]
jsonl = os.path.join(log_dir, "venue-refresh.jsonl")
if os.path.exists(jsonl):
    lines += [l.rstrip("\n") for l in open(jsonl, errors="replace") if l.strip()][-5:]
logs = sorted(glob.glob(os.path.join(log_dir, "venue-refresh-*.log")))
tail_src = logs[-1] if logs else boot_log
if os.path.exists(tail_src):
    lines += [l.rstrip("\n")[:8000] for l in open(tail_src, errors="replace")][-500:]
events = [{"timestamp": now, "message": m or "-"} for m in lines]
print(json.dumps(events))
PY
)" || return 0
  aws logs create-log-stream --log-group-name "$LOG_GROUP" --log-stream-name "$LOG_STREAM" 2>/dev/null || true
  aws logs put-log-events --log-group-name "$LOG_GROUP" --log-stream-name "$LOG_STREAM" \
    --log-events "$events" >/dev/null || true
}

finish() {
  set +e
  echo "$(date -u +%FT%TZ) rova refresh finished with exit code $RC; shutting down"
  rm -f /run/rova/refresh.env
  send_logs
  if [[ -n "$GUARD_NAME" ]]; then
    aws scheduler delete-schedule --name "$GUARD_NAME" --group-name "$GUARD_GROUP" >/dev/null 2>&1
  fi
  shutdown -h now "rova refresh complete"
}
trap finish EXIT

# ---- external guard: one-time schedule that terminates this instance if it is still running ----
GUARD_ROLE_ARN="$(param guard-role-arn optional)"
if [[ -n "$GUARD_ROLE_ARN" ]]; then
  GUARD_NAME="guard-$INSTANCE_ID"
  GUARD_AT="$(date -u -d "+$GUARD_MIN minutes" +%Y-%m-%dT%H:%M:%S)"
  TARGET="$(python3 -c 'import json,sys; print(json.dumps({"Arn": "arn:aws:scheduler:::aws-sdk:ec2:terminateInstances", "RoleArn": sys.argv[1], "Input": json.dumps({"InstanceIds": [sys.argv[2]]})}))' \
    "$GUARD_ROLE_ARN" "$INSTANCE_ID")"
  aws scheduler create-schedule --name "$GUARD_NAME" --group-name "$GUARD_GROUP" \
    --schedule-expression "at($GUARD_AT)" --schedule-expression-timezone UTC \
    --flexible-time-window Mode=OFF --action-after-completion DELETE --target "$TARGET" >/dev/null \
    || { echo "guard schedule could not be created; relying on the OS limit and timeout"; GUARD_NAME=""; }
fi

# ---- prerequisites (no PostgreSQL client is needed: the importer uses asyncpg) ----
dnf -y -q install git tar gzip util-linux >/dev/null
id rova >/dev/null 2>&1 || useradd --system --home-dir "$STATE_DIR" --shell /sbin/nologin rova
install -d -o rova -g rova -m 0750 "$STATE_DIR" "$STATE_DIR/osm" "$STATE_DIR/log" "$STATE_DIR/uv" "$APP_DIR"
install -d -o rova -g rova -m 0700 /run/rova

ARCH="$(uname -m)"                    # aarch64 (Graviton) or x86_64
UV_TGZ="uv-$ARCH-unknown-linux-gnu.tar.gz"
TMPD="$(mktemp -d)"
curl -fsSLo "$TMPD/uv.tgz" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/$UV_TGZ"
curl -fsSLo "$TMPD/uv.sha256" "https://github.com/astral-sh/uv/releases/download/$UV_VERSION/$UV_TGZ.sha256"
(cd "$TMPD" && echo "$(cut -d' ' -f1 uv.sha256)  uv.tgz" | sha256sum -c -)
tar -xzf "$TMPD/uv.tgz" -C "$TMPD"
install -m 0755 "$TMPD/uv-$ARCH-unknown-linux-gnu/uv" /usr/local/bin/uv
rm -rf "$TMPD"

# ---- backend source: a pinned release, verified ----
SOURCE_MODE="$(param source-mode)"    # "git" or "s3"
case "$SOURCE_MODE" in
  git)
    REPO_URL="$(param repo-url)"                  # https://github.com/<owner>/<repo>.git
    RELEASE_TAG="$(param release-tag)"
    RELEASE_COMMIT="$(param release-commit)"      # full SHA the tag must resolve to
    GIT_TOKEN="$(param git-token optional)"       # fine-grained token, contents:read on this repository only
    if [[ -n "$GIT_TOKEN" ]]; then
      AUTH="$(printf 'x-access-token:%s' "$GIT_TOKEN" | base64 -w0)"
      GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0="http.https://github.com/.extraheader" \
        GIT_CONFIG_VALUE_0="AUTHORIZATION: basic $AUTH" \
        git clone --quiet --depth 1 --branch "$RELEASE_TAG" "$REPO_URL" "$APP_DIR/src"
      unset AUTH GIT_TOKEN
    else
      git clone --quiet --depth 1 --branch "$RELEASE_TAG" "$REPO_URL" "$APP_DIR/src"
    fi
    HEAD="$(git -C "$APP_DIR/src" rev-parse HEAD)"
    [[ "$HEAD" == "$RELEASE_COMMIT" ]] || { echo "release tag resolves to $HEAD, expected $RELEASE_COMMIT"; exit 1; }
    ;;
  s3)
    ARTIFACT_URI="$(param artifact-uri)"          # s3://<bucket>/rova-backend-<tag>.tar.gz (contains backend/)
    ARTIFACT_SHA256="$(param artifact-sha256)"
    aws s3 cp --only-show-errors "$ARTIFACT_URI" "$APP_DIR/artifact.tar.gz"
    echo "$ARTIFACT_SHA256  $APP_DIR/artifact.tar.gz" | sha256sum -c -
    install -d "$APP_DIR/src"
    tar -xzf "$APP_DIR/artifact.tar.gz" -C "$APP_DIR/src"
    rm -f "$APP_DIR/artifact.tar.gz"
    ;;
  *) echo "unknown source-mode '$SOURCE_MODE'"; exit 1 ;;
esac
chown -R rova:rova "$APP_DIR"

# ---- environment for venue_refresh.sh (secret only in a 0600 file, never on a command line) ----
DB_URL="$(param database-url)"                    # SecureString
{
  printf 'ROVA_DATABASE_URL=%q\n' "$DB_URL"
  printf 'ROVA_VENUE_WORK_DIR=%q\n' "$STATE_DIR/osm"
  printf 'ROVA_VENUE_LOG_DIR=%q\n' "$STATE_DIR/log"
  printf 'UV_CACHE_DIR=%q\n' "$STATE_DIR/uv/cache"
  printf 'UV_PYTHON_INSTALL_DIR=%q\n' "$STATE_DIR/uv/python"
  printf 'HOME=%q\n' "$STATE_DIR"
} > /run/rova/refresh.env
unset DB_URL
chown rova:rova /run/rova/refresh.env
chmod 0600 /run/rova/refresh.env
EXTRA_ARGS="$(param refresh-args optional)"       # e.g. "--max-extracts 3"; empty = all due extracts
[[ "$EXTRA_ARGS" =~ ^[A-Za-z0-9\ ,=_-]*$ ]] || { echo "refresh-args contains unsupported characters"; exit 1; }

# ---- the refresh: the same entry point as every other host ----
set +e
runuser -u rova -- bash -c '
  set -euo pipefail
  set -a; . /run/rova/refresh.env; set +a
  cd /opt/rova/src/backend
  uv sync --frozen --group ingest   # the same environment `uv run --group ingest` in venue_refresh.sh expects
  # shellcheck disable=SC2086
  exec timeout --signal=INT --kill-after=10m '"$MAX_RUNTIME"' scripts/venue_refresh.sh '"$EXTRA_ARGS"'
'
RC=$?
set -e
echo "$(date -u +%FT%TZ) venue_refresh.sh exit code $RC (0 ok/nothing due, 1 failed, 3 resource block, 124 timeout, 130 interrupted)"
exit 0   # the EXIT trap uploads logs and shuts down
