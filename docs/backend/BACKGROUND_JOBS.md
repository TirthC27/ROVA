# Background workers and scheduled jobs

Worker: `python -m app.workers.run` (loop) or `python -m app.workers.run --once` (cron/tests).
Queue: Postgres `jobs` table. Workers claim jobs with `FOR UPDATE SKIP LOCKED`, so they scale horizontally.
Redis or a separate broker is not required (ADR-005).

| Property | Behaviour |
|---|---|
| Idempotent enqueue | `dedupe_key` unique; the scheduler uses `sched:<kind>:<period bucket>` so N workers enqueue each period once |
| Retries | Exponential backoff `15 s * 2^(attempt-1)` (max 1 h) up to `max_attempts` (8 by default, 3 for scheduled jobs) |
| Dead letters | Exhausted jobs become `dead` and are listed in `GET /internal/admin/diagnostics` |
| Crash recovery | `running` jobs whose lock is older than 10 min are reclaimed |
| Backpressure | A worker drains at most 500 jobs per loop iteration; handlers process bounded batches (e.g. 500 purchases) |

## Schedule (`app/workers/scheduler.py`)

| Job | Period | What it does |
|---|---|---|
| `crowd_aggregate` | 5 min | Aggregates the last two completed 15-min windows of location-authorized observations into k-anonymous counts, assigns relative levels, and refreshes `crowd_conditions` (sources + contributor sample) |
| `crowd_alerts` | 5 min | Evaluates alert subscriptions (users who enabled crowd alerts) against valid current conditions. Throttled to once per 3 h per subscription and deduplicated per evidence window |
| `crowd_purge` | 1 h | Deletes `sensitive.crowd_observations` older than 48 h and aggregates older than 400 days |
| `crowd_train` | 1 day | Retrains per-destination prediction models with a 14-day hold-out. Publishes predictions only if accuracy ≥ 0.6, beats the majority baseline, and has enough history |
| `billing_reconcile` | 6 h | Re-fetches Play state for purchases not verified in 24 h or expiring within 6 h (skipped with a warning when billing is not configured) |
| `entitlement_expire` | 30 min | Marks ended entitlements `expired`. Access checks already use `ends_at`, so this only tidies status |
| `creator_rewards` | 6 h | Counts active paying subscribers per creator and records `sponsored_international_trip` eligibility for review (no booking) |
| `account_cleanup` | 15 min | Permanently deletes accounts whose 30-day recovery deadline has passed (50 per run, one transaction each); failures are recorded on `account_deletions` and retried. Writes each deletion to the on-disk deletion ledger first, and reschedules accounts in that ledger that a database restore brought back |
| `housekeeping` | 1 h | Purges idempotency keys (48 h), used ID tokens, expired refresh tokens, succeeded jobs (7 days) |

## Event-driven jobs

| Job | Enqueued by | What it does |
|---|---|---|
| `push_send` | `create_notification` when the user allows push and has active tokens | Sends via FCM HTTP v1. `UNREGISTERED`/404 invalidates the token. 429/5xx retries (up to 5 per delivery). `push_deliveries` uniqueness prevents double sends. Marks deliveries `skipped` with `push_not_configured` if FCM credentials are absent |

| `media_file_delete` | Account cleanup, in its delete transaction | Removes the photo files; retries with backoff, then `dead` |

| `ingest_wikidata` | `POST /internal/admin/ingestion/wikidata` | Imports destinations + licensed photos for a bbox (≤ 1 deg²). No-op with a warning when `ROVA_WIKIDATA_INGESTION_ENABLED=false` |

| `demo_crowd_tick` | Scheduler, **demo mode only**, every 5 min | Inserts deterministic synthetic contributor observations for the current and previous two windows; the regular `crowd_aggregate` job turns them into conditions (`basis: simulated`). No-op in live |

## Operations

* Run at least one worker. Two or more give redundancy, and the scheduler is safe with any number of workers.
* `GET /internal/admin/diagnostics` shows queue depth by status and the latest dead jobs.
