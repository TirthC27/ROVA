#!/usr/bin/env bash
# Agent J wrapper around the Phase 0 harness (TMP/tools/audit_run.sh), which has no database port for J.
# It copies the harness to /tmp/rova-audit/J, gives letter j the unused port 55441, moves the scratch root to
# /tmp/rova-audit/J (J's permitted scratch area) and drops the creation of TMP/J (outside J's write scope).
# Everything else, including the env -i provider-disabling block, is the unmodified Phase 0 harness.
set -euo pipefail
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
SRC_H="$WT/.agents/tasks/rova-full-stack-audit/tools/audit_run.sh"
mkdir -p /tmp/rova-audit/J
H=/tmp/rova-audit/J/audit_run_j.sh
sed -e 's#^ROOT=/tmp/rova-audit$#ROOT=/tmp/rova-audit/J#' \
    -e 's#  a|d|j|k) port=""#  j) port=55441 ;;\n  a|d|k) port=""#' \
    -e 's#mkdir -p "$SRC" "$AG/home" "$TMPDIR_AUDIT/$(echo "$L" | tr '"'"'\[:lower:\]'"'"' '"'"'\[:upper:\]'"'"')"#mkdir -p "$SRC" "$AG/home"#' \
    "$SRC_H" > "$H"
# Fail closed if any substitution did not apply.
grep -q '^ROOT=/tmp/rova-audit/J$' "$H"
grep -q 'j) port=55441' "$H"
! grep -q 'TMPDIR_AUDIT/\$(echo' "$H"
grep -q 'ROVA_BESTTIME_ENABLED=false' "$H"
exec bash "$H" "$@"
