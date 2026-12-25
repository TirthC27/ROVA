# Scheduled OSM venue refresh

Every host refreshes venues the same way: it runs `backend/scripts/venue_refresh.sh` from a backend checkout.
That script calls `venue_ingest.py scheduled`, the same pipeline as a manual import
([docs/backend/venues/README.md](../../docs/backend/venues/README.md)). This directory holds the systemd unit
and timer, an equivalent cron entry and an example environment file for a developer machine or a worker host.
A cloud scheduler (for example EC2 user-data started by EventBridge Scheduler, see `deploy/aws/`) calls the same
script.

| File | Purpose |
|---|---|
| `rova-venue-refresh.service` | Oneshot unit: runs the wrapper as user `rova` with `Nice=10`, `IOSchedulingClass=idle`, `MemoryMax=6G`, `TimeoutStartSec=6h` |
| `rova-venue-refresh.timer` | Daily at 02:30 local time, `RandomizedDelaySec=15min`, `Persistent=true` (a run missed while the host was off starts after boot) |
| `rova-venue-refresh.cron` | The same schedule for `/etc/cron.d` on hosts without systemd |
| `venue-refresh.env.example` | `ROVA_DATABASE_URL`, work and log directories, retry settings, `PATH` with `uv` |

## What one run does

1. Takes a host lock (`flock -n` on `$ROVA_VENUE_WORK_DIR/.refresh.lock`). If another refresh holds it, the run
   logs `already running`, writes a summary line with status `already_running` and exits 0. The pipeline's
   PostgreSQL advisory lock still allows only one import per extract across hosts.
2. Runs `venue_ingest.py scheduled [options]` under `nice` (to niceness 10) and `ionice -c3` (skipped where
   `ionice` is missing or not permitted). An extract is due when it never succeeded, when its countries'
   `refresh_days` (India 7, others 14) have elapsed, or when the rule set version or configuration digest
   changed. Due extracts run smallest first, by the last recorded download size; extracts never downloaded run
   last. `--max-extracts N` limits one invocation to N extracts. Update mode skips an extract whose Geofabrik
   sequence has not advanced, unless the rules changed.
3. Retries each failed extract up to `ROVA_VENUE_REFRESH_RETRIES` times (default 2) with
   `venue_ingest.py run --update --extract KEY`, waiting attempt × `ROVA_VENUE_REFRESH_BACKOFF_S` seconds
   (default 300) first. A retry resumes the partial download (`*.part`) and reuses completed filter passes.
   Resource blocks are not retried: when free disk (1.25 × extract + 2 GB) or available memory (2 GB) is
   missing, retrying cannot help.
4. Writes `venue-refresh-<UTC time>-<pid>.log` (CLI output) and appends one JSON line to `venue-refresh.jsonl`
   in `$ROVA_VENUE_LOG_DIR`. Log and per-attempt result files older than 30 days are deleted; the JSONL file
   is kept.

Exit codes: 0 when nothing failed (including `nothing_due` and `already_running`), 1 when an extract still
failed after the retries (or the CLI failed before choosing extracts), 3 when the only problems were resource
blocks, 130 when the run was interrupted by a signal.

Summary line (one per run):

```json
{"event": "venue_refresh", "host": "worker-1", "start": "2026-12-26T02:41:07Z", "end": "2026-12-26T02:49:55Z",
 "duration_s": 528, "exit_code": 0, "status": "ok", "cli_attempts": 1, "due": ["netherlands", "us"],
 "selected": ["netherlands"], "deferred": ["us"], "done": 1, "succeeded": 1, "skipped": 0, "failed": 0,
 "blocked": 0, "extracts": {"netherlands": {"attempts": 1, "elapsed_s": 527.9, "run_ids": [101],
 "status": "succeeded", "timings_s": {"download": 61.2, "total": 527.5}, "peak_rss_bytes": 1234567890,
 "cpu_user_s": 401.3, "cpu_system_s": 22.1, "source_bytes": 1301234567}}, "log": "/var/log/rova/venue-refresh-20261226T024107Z-4242.log"}
```

## Install on a developer machine or worker host

Prerequisites: PostgreSQL with PostGIS and migrations applied (`uv run alembic upgrade head`), timezone
polygons loaded once (`venue_ingest.py timezones --zip ...`), and free disk in the work directory for the
largest extract (US: 12.4 GB download, about 17.5 GB with the filtered files and margin).

```bash
sudo useradd --system --create-home rova
sudo mkdir -p /opt/rova /var/lib/rova/osm /var/log/rova /etc/rova
sudo chown rova:rova /opt/rova /var/lib/rova/osm /var/log/rova
sudo -u rova git clone https://github.com/TirthC27/ROVA.git /opt/rova
sudo -u rova sh -c 'curl -LsSf https://astral.sh/uv/install.sh | sh'   # or install uv from your package manager
sudo -u rova sh -c 'cd /opt/rova/backend && ~/.local/bin/uv sync --group ingest'
sudo install -m 0640 -o root -g rova /opt/rova/deploy/venue-refresh/venue-refresh.env.example /etc/rova/venue-refresh.env
sudoedit /etc/rova/venue-refresh.env                                   # set ROVA_DATABASE_URL
# systemd
sudo cp /opt/rova/deploy/venue-refresh/rova-venue-refresh.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload && sudo systemctl enable --now rova-venue-refresh.timer
systemctl list-timers rova-venue-refresh.timer                        # next start
sudo systemctl start rova-venue-refresh.service                        # run once now
# or cron instead of systemd
sudo cp /opt/rova/deploy/venue-refresh/rova-venue-refresh.cron /etc/cron.d/rova-venue-refresh
```

On a developer machine without a dedicated user, run the wrapper directly from `backend/`:

```bash
ROVA_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:5432/rova scripts/venue_refresh.sh --max-extracts 1
```

Adjust `User`, `WorkingDirectory`, `ExecStart` and `EnvironmentFile` when the checkout is elsewhere. Options
after `ExecStart=.../venue_refresh.sh` go to `scheduled`, for example `--max-extracts 2` or `--countries IN,GB`.
`MemoryMax=6G` and the 2 GB memory check apply to the importer only; PostgreSQL runs in its own unit.

## Logs and status

```bash
tail -n 3 /var/log/rova/venue-refresh.jsonl | jq .                    # last runs: status, exit code, extracts
ls -t /var/log/rova/venue-refresh-*.log | head -1 | xargs tail -n 50  # CLI output of the last run
journalctl -u rova-venue-refresh.service --since today                # wrapper lines (systemd hosts)
cd /opt/rova/backend && sudo -u rova uv run python scripts/venue_ingest.py status  # last 40 runs in the database
```

`status` lists each pipeline run with extract, mode, status (`running`, `succeeded`, `failed`, `skipped`),
source sequence, start time, total seconds and the error. Run statistics (timings per phase, download bytes,
peak RSS, CPU user/system seconds, peak temporary disk, staging bytes) are stored in
`venue_ingestion_runs.stats`.

## Failures and recovery

* **Network or transient errors** inside one download are retried by the pipeline (64 MB range requests,
  dropped and resumed when slower than 1 MB/s for 30 s). If the extract still fails, the wrapper retries it as
  described above.
* **Killed process** (timeout, reboot, `systemctl stop`, out of memory): the run row stays `running` (or is
  marked failed when the process could still clean up). The next run, scheduled or manual, takes the advisory
  lock, marks the leftover row `failed` (`interrupted`), drops its staging tables, resumes the partial download
  and reuses completed filter passes. No manual step is needed; the extract stays due until it succeeds.
* **Resource blocks** (exit code 3, `status: blocked`): free disk in `ROVA_VENUE_WORK_DIR` or memory, then wait
  for the next timer run or start the service.
* **Mass deactivation guard**: when more than 10 % (min. 50) of a country's venues would disappear, deactivation
  is skipped and reported in the run statistics. Investigate the source before rerunning with
  `venue_ingest.py run --country XX --allow-mass-deactivation`.
* Files: downloaded extracts and filtered files are deleted after a successful run and kept as checkpoints after
  a failure. The importer deletes only files it created.
