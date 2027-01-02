# Single-VM deployment

One Linux VM running Docker Compose: PostgreSQL 16 + PostGIS, a one-shot migration, the FastAPI API, the
PostgreSQL-backed job worker and Caddy for TLS. Backups and recovery: `docs/backend/DISASTER_RECOVERY.md`.

Nothing here has been run on a real server. It provisions nothing and deploys nothing by itself. No capacity
has been measured; size the VM and the limits from your own load test.

## Install

1. Install Docker Engine with the Compose plugin and `uv` (`/usr/local/bin/uv`, used only by backup and restore).
2. Put the repository at `/opt/rova`. Build the image: `docker build -t rova-backend:<git sha> backend/`.
3. Mount independently protected off-VM storage at `/mnt/rova-offsite` (add it to `/etc/fstab`). Create the
   directories. The application containers run as uid 10001:

       mkdir -p /var/lib/rova/{pg,storage,backups,caddy/data,caddy/config} /mnt/rova-offsite/{backups,ledger-mirror}
       chown 10001 /var/lib/rova/storage /var/lib/rova/backups /mnt/rova-offsite/ledger-mirror

   With the off-VM storage **mounted**, write its identity file into both off-site directories and put the same
   value in `ROVA_INDEPENDENT_STORAGE_ID`. Writing it while the storage is not mounted defeats the check.

       findmnt /mnt/rova-offsite   # must show the off-VM filesystem
       id=$(uuidgen); for d in backups ledger-mirror; do echo "$id" > /mnt/rova-offsite/$d/.rova-storage-id; done
       chmod 644 /mnt/rova-offsite/*/.rova-storage-id

   The API and worker refuse to start, backups and `ledger-sync` fail, and permanent deletions wait, whenever a
   location is missing, disconnected, lacks the file, holds another id, or is on the local filesystem. Compose
   never creates a missing host directory (`create_host_path: false`). The state is reported as
   `deletion_ledger.mirror_storage` and `deletion_ledger.host_storage_check` in `/internal/admin/metrics`.

4. Copy `rova.env.example` to `/etc/rova/rova.env` and `backup-host.env.example` to `/etc/rova/backup-host.env`
   (both `chmod 600`) and replace every `<...>`. Generate secrets on the host; keep a copy in a secret manager,
   not in this repository and not with the backups.
5. Check the configuration: `docker compose --env-file /etc/rova/rova.env -f deploy/single-vm/compose.yml run --rm --no-deps api python -m app.core.config_check`.
6. `cp deploy/single-vm/systemd/* /etc/systemd/system/ && systemctl daemon-reload`, then
   `systemctl enable --now rova-stack rova-backup.timer rova-ledger-sync.timer`.

Restoring onto this VM instead of starting empty: follow the runbook before step 6.

## Start, stop, migrate

`C="docker compose --env-file /etc/rova/rova.env -f /opt/rova/deploy/single-vm/compose.yml"`

* Start or update: `$C up -d`. `migrate` runs `alembic upgrade head`; API and worker start only if it succeeds.
* Migrate by hand: `$C run --rm migrate`.
* Stop: `$C stop`. The API gets 30 s to finish requests (uvicorn 25 s), the worker 60 s to finish its job.
* Health: `/healthz` (process alive), `/readyz` (database reachable and migrated; 503 `recovery_restricted` during
  a recovery). The worker is healthy while its heartbeat is younger than 120 s.
* Restarts: every long-running service is `restart: unless-stopped`. A job held by a killed worker is reclaimed
  after 10 minutes. Docker restarts exited containers, not unhealthy ones: watch `$C ps`.

## Rollback

1. Set `ROVA_IMAGE` in `/etc/rova/rova.env` to the previous tag.
2. `$C up -d --no-deps api worker`. `--no-deps` matters: an older image cannot run `migrate` against a newer
   schema.

Migrations are additive, so the previous image works with the newer schema. Downgrade the schema only if a
migration itself is at fault: take and `verify` a backup first, then run `alembic downgrade <revision>` with the
**new** image, then switch the tag.

## Connections

Every API process and every worker process has its own pool of up to `pool_size + max_overflow` connections.
Keep:

    (ROVA_API_WORKERS + ROVA_WORKER_PROCESSES) × (ROVA_DB_POOL_SIZE + ROVA_DB_MAX_OVERFLOW)
        + ROVA_DB_RESERVED_CONNECTIONS  ≤  ROVA_DB_MAX_CONNECTIONS

Defaults: (1 + 1) × (10 + 10) + 10 = 50 ≤ 100. With 10 + 10 per process and 100 connections, at most four
processes fit (90). For more, lower the pool sizes or raise `ROVA_DB_MAX_CONNECTIONS` (compose passes it to
PostgreSQL as `max_connections`; each connection costs memory). The reserve covers migrations, backups, restores
and `psql`.

## Limits

| What | Setting |
|---|---|
| API processes / job concurrency | `ROVA_API_WORKERS` / `ROVA_WORKER_PROCESSES` |
| Database pool, overflow, waits | `ROVA_DB_POOL_SIZE`, `ROVA_DB_MAX_OVERFLOW`, `ROVA_DB_POOL_TIMEOUT_SECONDS` |
| Request timeouts | `ROVA_DB_STATEMENT_TIMEOUT_MS`, `ROVA_DB_COMMAND_TIMEOUT_SECONDS`; Caddy 35 s (`Caddyfile`) |
| Upload size | `ROVA_MEDIA_MAX_BYTES`, `ROVA_API_MAX_BODY_BYTES`, `ROVA_PROXY_MAX_BODY` (keep it above the media limit) |
| Log retention | `ROVA_LOG_MAX_SIZE` × `ROVA_LOG_MAX_FILES` per container |
| Disk | `ROVA_BACKUP_RETENTION_DAYS`, `ROVA_BACKUP_MIN_FREE_DISK_PERCENT`, `ROVA_MEDIA_DAILY_LIMIT` |

Media is stored under `/var/lib/rova/storage`. With `ROVA_STORAGE_BACKEND=s3` the bucket is not covered by these
backups; protect it with the provider's versioning or replication.
