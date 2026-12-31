#!/usr/bin/env bash
# Agent R (Phase 5) wrapper around the Phase 0 harness (TMP/tools/audit_run.sh).
# The Phase 0 harness already maps letter r to port 55439 (database rova_audit_r). This wrapper only moves the
# scratch root from /tmp/rova-audit to /tmp/rova-audit/R (R's permitted scratch area). Everything else, including
# the env -i provider-disabling block (BestTime disabled, empty keys, dead base URL), is the unmodified harness.
set -euo pipefail
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
SRC_H="$WT/.agents/tasks/rova-full-stack-audit/tools/audit_run.sh"
mkdir -p /tmp/rova-audit/R
H=/tmp/rova-audit/R/audit_run_r.sh
sed -e 's#^ROOT=/tmp/rova-audit$#ROOT=/tmp/rova-audit/R#' "$SRC_H" > "$H"
# Fail closed if the substitution did not apply or the provider block changed.
grep -q '^ROOT=/tmp/rova-audit/R$' "$H"
grep -q 'r) port=55439' "$H"
grep -q 'ROVA_BESTTIME_ENABLED=false ROVA_BESTTIME_API_KEY_PRIVATE= ROVA_BESTTIME_API_KEY_PUBLIC=' "$H"
grep -q 'ROVA_BESTTIME_BASE_URL=http://127.0.0.1:9/disabled' "$H"
exec bash "$H" "$@"
