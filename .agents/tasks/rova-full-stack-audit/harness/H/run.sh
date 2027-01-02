#!/usr/bin/env bash
# Agent H harness runner. Invoke ONLY through the audit harness, which exports the snapshot, disables every external
# provider and creates the disposable database rova_audit_h on 127.0.0.1:55437:
#   bash TMP/tools/audit_run.sh H -- bash TMP/harness/H/run.sh [pytest -k expression]
# Runs in /tmp/rova-audit/h/src/backend. Results go to TMP/H/. The database is dropped at the end.
set -uo pipefail
OUT="$AUDIT_TMP/H"
mkdir -p "$OUT"
rm -f "$OUT/measurements.jsonl"
cp "$AUDIT_TMP/harness/H/test_agenth_perf.py" tests/besttime/test_agenth_perf.py
python -m pytest -p no:cacheprovider -q tests/besttime/test_agenth_perf.py ${1:+-k "$1"} \
  --junitxml="$OUT/harness_junit.xml" >"$OUT/harness.log" 2>&1
rc=$?
tail -5 "$OUT/harness.log"
psql -h 127.0.0.1 -p 55437 -U rova -d postgres -qc "drop database if exists rova_audit_h" && echo "rova_audit_h dropped"
exit $rc
