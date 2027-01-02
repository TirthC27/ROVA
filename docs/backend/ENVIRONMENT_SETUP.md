# Backend environment setup

## Requirements

* Python 3.12 and [uv](https://docs.astral.sh/uv/). Dependencies are pinned in `backend/pyproject.toml`; the
  full graph is locked with hashes in `backend/uv.lock`.
* PostgreSQL 16 with PostGIS 3.4 and `pg_trgm`. SQLite is not supported, and tests require PostGIS.
* Optional: Redis 7 (shared rate limiting when running more than one API instance).

## Demo vs live

There are two separate environments with separate databases. See **docs/DEMO_AND_LIVE_MODES.md** for launch,
reset, APK, live switch and the leak check. Real credentials: **docs/backend/CREDENTIALS_SETUP.md**.

## Option A: Docker Compose

```bash
cd backend
cp .env.demo.example .env.demo   # demo (default). Live: cp .env.example .env.live
docker compose up -d db          # creates rova_demo and rova_live
docker compose run --rm migrate-demo && docker compose run --rm seed-demo
docker compose up api-demo worker-demo   # http://localhost:8000 (docs at /docs, non-production)
```

`docker compose --profile multi-instance up redis` starts Redis when it is needed.

## Option B: local PostgreSQL/PostGIS

```bash
cd backend
uv sync                                     # creates .venv from uv.lock
export ROVA_DATABASE_URL=postgresql+asyncpg://rova:rova@localhost:5432/rova
uv run alembic upgrade head
uv run uvicorn app.main:app --reload        # API
uv run python -m app.workers.run            # worker (separate shell)
```

## Option C: no Docker, no system Postgres (how the Kiro Cloud sandbox runs it)

PostgreSQL 16 and PostGIS 3.4 are installed from conda-forge with micromamba into `$ROVA_RUNTIME`. Then
`scripts/with_local_pg.sh <command>` starts the server, runs the command and stops the server:

```bash
scripts/with_local_pg.sh uv run pytest            # full test suite against real PostGIS
scripts/with_local_pg.sh uv run alembic upgrade head
```

## Tests and checks

```bash
uv run pytest                          # unit + PostGIS integration + contract + security + concurrency
uv run pytest -m perf -s               # performance benchmarks (prints measured latencies)
uv run ruff check app tests scripts migrations
uv run python scripts/export_openapi.py --check   # contract drift check
uv run python scripts/gen_api_docs.py --check     # API_ROUTES.md drift check
uv run pip-audit                       # dependency vulnerability audit
```

The test suite sets its own `ROVA_*` variables and real cryptographic keys. It needs only
`ROVA_TEST_DATABASE_URL` (default `postgresql+asyncpg://rova:rova@127.0.0.1:5432/rova_test`).

## Regenerating the contract and route docs

Run this after any route or schema change, and commit the output with the code:

```bash
uv run python scripts/export_openapi.py && uv run python scripts/gen_api_docs.py
```

## Operator tasks

* **Grant the admin role**: `insert into user_roles (user_id, role) values ('<uuid>', 'admin');` There is no API for this by design.
* **Create a service key for an authorized crowd source**: insert into `service_api_keys` with
  `key_hash = sha256(key)`, `scopes = '{ingest:crowd}'` and `data_source_id` set.
* **Map Play products**: `POST /internal/admin/billing/plan-products` once the owner has created them in Play Console.
* **Publish creator terms**: `PATCH /internal/admin/creators/programme {"terms_version": ..., "terms_url": ...}`.

## Backup and restore

* Back up with `pg_dump -Fc -d rova -f rova-$(date +%F).dump`. Prefer the managed provider's PITR in production.
* Restore with `createdb rova_restore && pg_restore -d rova_restore rova-YYYY-MM-DD.dump`, then run
  `alembic upgrade head`.
* Test restores monthly: restore into a scratch database, then run `alembic current` and `select count(*)` on
  key tables.
* `sensitive.crowd_observations` is short-lived (48 h) and can be excluded with
  `--exclude-table-data=sensitive.crowd_observations`.

### Deleted accounts after a restore

The deletion ledger table (`account_deletions`) **does not survive a restore of an older backup**: it is in the same
database, so it is rewound with it, and an account deleted since the backup comes back `active`.

The safeguard: before the cleanup removes an account it writes `deletion-ledger/<account id>.json` (random id and
timestamps only) under `ROVA_LOCAL_STORAGE_DIR`, on disk and outside the database. If the file cannot be written,
the account stays deactivated and undeleted, and the cleanup retries.

After any database restore:

1. Keep the API and worker stopped. Restore the **database only**. Do not roll the storage directory back with it.
   If a host or volume snapshot restores both, copy `deletion-ledger/` aside first and put the newer files back.
2. With the usual environment, run `alembic upgrade head`, then `python -m app.domains.users.deletion reconcile`.
   It prints `scheduled=N` and fails if the directory is missing.
3. Start the worker, then the API. The `account_cleanup` job deletes the scheduled accounts; until then they cannot
   sign in or recover. It also replays the directory on every run, in case step 2 was skipped.

Limits:

* The directory must be on durable storage. It is not copied off the host: if it is lost, only an earlier
  `python -m app.domains.users.deletion ledger > ledger.jsonl` export (replay: `reconcile ledger.jsonl`) is left.
* Only permanent deletions are preserved. A deletion **requested** after the backup and not yet completed is not
  replayed: that account comes back `active` and its owner has to request deletion again.
* A restore made from a backup also forgets recoveries: an account that was pending in the backup and recovered
  afterwards is pending again, and the worker deletes it once the old deadline has passed. Before step 3, check
  `select user_id, deadline_at from account_deletions where completed_at is null;`.

## Migration safety

* Every migration has a working `downgrade()`. CI runs upgrade → downgrade → upgrade and `alembic check` (no drift).
* Production changes are additive first: add a column (nullable), deploy code that writes it, backfill, then
  constrain it. A destructive change ships only after a verified backup.
* No production deployment is automated. A release needs owner approval.
