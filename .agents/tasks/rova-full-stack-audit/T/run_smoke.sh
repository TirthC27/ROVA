# Invocation glue for the repository's backend/scripts/smoke_demo_http.sh (TEST-5002). Run only as:
#   bash TMP/tools/audit_run.sh T -- bash "$TMP/T/run_smoke.sh"
# Demo mode, disposable database rova_audit_t, server on 127.0.0.1 only, per-run keys that are never printed.
set -uo pipefail
W=/tmp/rova-audit/t/work
mkdir -p "$W/storage"
export ROVA_MODE=demo ROVA_ENVIRONMENT=development ROVA_API_BASE_URL=http://127.0.0.1:18440
export ROVA_LOCAL_STORAGE_DIR="$W/storage" ROVA_MEDIA_AUTO_APPROVE=true
rand() { python -c 'import secrets; print(secrets.token_hex(32))'; }
export ROVA_JWT_SIGNING_KEY="$(rand)" ROVA_CONTRIBUTOR_HASH_SECRET="$(rand)" ROVA_DOWNLOAD_SIGNING_KEY="$(rand)"
export ROVA_ENTITLEMENT_SIGNING_KEY_PEM="$(python -c '
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from cryptography.hazmat.primitives import serialization as s
print(Ed25519PrivateKey.generate().private_bytes(s.Encoding.PEM, s.PrivateFormat.PKCS8, s.NoEncryption()).decode())')"
alembic upgrade head >"$W/alembic.log" 2>&1 || { tail -20 "$W/alembic.log"; exit 3; }
python -m app.demo.seed --reset --allow-any-db >"$W/seed.log" 2>&1 || { tail -20 "$W/seed.log"; exit 3; }
echo "seed ok"
uvicorn app.main:app --host 127.0.0.1 --port 18440 --log-level warning --no-access-log >"$W/api.log" 2>&1 &
PID=$!
for _ in $(seq 1 60); do curl -sf http://127.0.0.1:18440/readyz >/dev/null && break; sleep 1; done
UV_NO_SYNC=1 UV_OFFLINE=1 UV_PROJECT_ENVIRONMENT=/tmp/rova-audit/env UV_CACHE_DIR=/tmp/rova-audit/uv-cache \
  SMOKE_BASE_URL=http://127.0.0.1:18440 bash scripts/smoke_demo_http.sh
echo "smoke exit=$?"
kill "$PID"; wait "$PID" 2>/dev/null
psql -h 127.0.0.1 -p 55440 -U rova -d postgres -qc "drop database rova_audit_t with (force)" && echo "database dropped"
