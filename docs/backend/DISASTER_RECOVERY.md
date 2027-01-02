# Backup and disaster recovery

Applies to the single-VM deployment (`deploy/single-vm/`). Everything here was tested with synthetic accounts on a
local PostgreSQL 16 + PostGIS. Nothing was run on a real server, Docker stack or off-host storage.

## What is backed up

| Item | Where |
|---|---|
| Database, including PostGIS data and job state | `<backup>/db.dump` (`pg_dump -Fc`) |
| User-uploaded media and map files in the storage directory | `<backup>/media.tar` |
| Deletion ledger (random account ids and timestamps) | `<backup>/ledger.jsonl`, plus the standalone copies below |
| Configuration references: contract version, migration head, mode, names of the set variables | `<backup>/config-refs.json` |
| Sizes and SHA-256 of the above | `<backup>/manifest.json` |

**Not** in any backup: secrets and configuration values (keep `/etc/rova/*.env` in a secret manager), Caddy
certificates (re-issued), and object storage when `ROVA_STORAGE_BACKEND=s3`.

Backups hold personal data and are **not encrypted by this tool**. `ROVA_BACKUP_OFFSITE_DIR` must be storage you
have protected: encrypted, access-limited, separate from the VM, and ideally versioned or append-only so a
compromised VM cannot destroy it. Choosing that storage (and the DPDP review for a cloud bucket) is open.

## Deletion ledger copies

| Copy | Written | Survives loss of the VM |
|---|---|---|
| `<storage>/deletion-ledger/` | before each permanent deletion | no |
| `ROVA_DELETION_LEDGER_MIRROR_DIR` | before each permanent deletion | yes, if it is on off-VM storage |
| `<offsite>/deletion-ledger/` | every backup and every 15 minutes (`ledger-sync`) | yes |

Put the mirror on the off-VM mount. Without it, deletions since the last `ledger-sync` are lost with the VM. Ledger
copies are never pruned. A copy counts as evidence only if it carries the `.initialised` file written by
`create` / `ledger-sync`, so an empty new disk is treated as **missing**, not as "no deletions".

### Independent storage identity (review NB-2)

The mirror and the off-site directory each hold `.rova-storage-id`, whose content must equal
`ROVA_INDEPENDENT_STORAGE_ID`, and (unless `ROVA_INDEPENDENT_STORAGE_REQUIRE_SEPARATE_DEVICE=false`) must be on a
different filesystem from the storage directory. A location that is missing, disconnected, unidentified, wrong or
local is never written: the API and worker refuse to start in production, a permanent deletion waits and retries,
`create` and `ledger-sync` fail with `mirror_storage_<code>` or `offsite_storage_<code>`, and a restore treats the
location as a lost copy, and the service stays in restricted mode (`ledger_missing`) for as long as any configured
location is unusable. Passing `--ledger <copy>` does **not** lift the restriction while that is so. There is no
override. To get out:

1. Mount the storage again, so the identity check passes, and run `reconcile <id>`.
2. If the off-VM store is permanently lost, provision replacement storage, write its identity file (README step 3)
   or point the setting at the replacement. An identified but empty location counts as a missing copy, so then run
   `reconcile <id> --ledger <surviving copy>`. Without any surviving copy the service stays restricted.

## Schedule and checks

`rova-backup.timer` (daily 02:30 UTC) and `rova-ledger-sync.timer` (every 15 min). A backup refuses to start below
`ROVA_BACKUP_MIN_FREE_DISK_PERCENT` free, removes backups older than `ROVA_BACKUP_RETENTION_DAYS` (keeping the
newest in each location), and records its result in `<backup_dir>/last-backup.json`. Check `offsite_copied` there,
and run `verify` on the newest off-host backup regularly. The database can lose up to a day (no point-in-time
recovery).

## Commands

On the host, as root, in `/opt/rova/backend`:

    set -a; . /etc/rova/rova.env; . /etc/rova/backup-host.env; set +a
    B="uv run --frozen --no-dev python -m app.ops.backup"
    $B create                      # prints backup=<dir>
    $B verify <dir or id>
    $B restore <dir or id> [--ledger <copy>]... [--skip-media]
    $B reconcile <dir or id> [--ledger <copy>]...
    $B ledger-sync | prune | drill

## Restore

1. `systemctl stop rova-backup.timer rova-ledger-sync.timer`, then `$C stop caddy api worker`
   (`C="docker compose --env-file /etc/rova/rova.env -f /opt/rova/deploy/single-vm/compose.yml"`).
   On a new VM follow the install steps 1-4, mount the off-host storage, and start nothing but the database:
   `$C up -d db`.
2. Set `ROVA_BESTTIME_PAID_CALLS_SUSPENDED=true` in `rova.env`. A restored `besttime_usage` table forgets spend.
3. `$B restore <id>`. It enters restricted mode, verifies the backup, restores the database in one transaction,
   migrates, restores media, merges every ledger copy, schedules deleted accounts for deletion again, and only then
   leaves restricted mode. Repeating it is safe. The ledger is never rolled back.
4. On `restored scheduled=N`, check recoveries the backup may have forgotten:
   `select user_id, deadline_at from account_deletions where completed_at is null;`
5. `$C up -d`, then `systemctl start rova-backup.timer rova-ledger-sync.timer`.
6. Compare provider spend (`scripts/besttime_reconcile.py`), then remove the suspension.

## Restricted recovery mode

While `<storage>/ops/restore-pending.json` exists, or `ROVA_RECOVERY_RESTRICTED=true`, every route except
`/healthz` answers 503 (`/readyz`: `recovery_restricted`) and the worker runs only `account_cleanup` and
`media_file_delete`. Backups and `ledger-sync` refuse to run. The API reads the marker at most every 5 s, so stop
it before restoring. Starting the stack in this mode is safe.

| Reason in the marker | Meaning | Action |
|---|---|---|
| `restore_in_progress` | the restore was interrupted | run `restore` again |
| `restore_failed` | bad backup, database or migration error | fix the cause or pick another backup; run `restore` again |
| `ledger_missing` | no independent ledger copy, or every copy is older than the backup | mount or recover a copy, then `reconcile <id> --ledger <copy>` |
| `ledger_corrupt` | a damaged entry has no good copy anywhere | repair or supply a copy, then `reconcile <id> --ledger <copy>` |

There is no override for a lost ledger: opening the service without it could reactivate deleted accounts. That is a
legal and retention decision for the owner.

If `restore` fails with `pg_restore_failed` because the database has newer objects than the backup, restore into an
empty database: `$C exec db dropdb -U rova --force rova && $C exec db createdb -U rova rova`, then run it again.

## Limits

* Only permanent deletions are replayed. A deletion requested after the backup and not completed is forgotten.
* A ledger copy that is newer than the backup but missing its latest entries cannot be detected.
* Media uploaded after the backup is lost. Media removed after the backup returns with its database rows; the
  deleted accounts' files are removed again by the cleanup.
* Restoring reverts other changes made since the backup (moderation, consent withdrawals, settings).

## Synthetic measurements

`drill` on the test fixture (2 accounts, 2 photos, 0.49 MB dump, 10 kB media archive; local PostgreSQL in the
development sandbox): backup 0.16 s, restore 2.7 to 3.2 s, most of it migration checks and process start-up.
**These are synthetic figures and say nothing about restore time at production size.** Measure that with `drill`
on a staging copy of realistic size.
