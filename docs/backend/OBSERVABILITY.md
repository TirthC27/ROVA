# Backend observability (minimum effective set)

Added in backend batch 2 (2026-12-29). No metrics server, agent or paid service: everything is either a structured log
line or a read of PostgreSQL. Pick any log store that can filter JSON (CloudWatch Logs Insights on Plan A, `jq` or
journald on Plan B).

## 1. Sources

| Source | Scope | Content |
|---|---|---|
| `metrics` log line (`logger=rova.metrics`), every `ROVA_METRICS_INTERVAL_SECONDS` (60 s; 0 disables) | One API process, one interval | Request count and latency p50/p95/p99 overall and for the 40 busiest route templates; status classes; counters (`http_503`, `service_busy`, `database_unavailable`, provider outcomes per operation); pool checkout latency; SQL statement latency; slow statement count; CPU seconds and CPU ms per request; RSS; pool size / checked out / overflow; reference cache hits, misses, loads; provider calls in flight in this process and background provider tasks |
| `slow_statement` warning (`logger=rova.db`) | One statement ≥ `ROVA_SLOW_QUERY_MS` (250 ms) | Statement text only (never parameters), at most 10 lines per minute per process; the count in `metrics` is exact |
| `GET /internal/admin/metrics` (admin role) | Whole database, same from every process | Connections by application and state; 10 slowest statements by mean time from `pg_stat_statements` (needs `shared_preload_libraries = 'pg_stat_statements'` and `CREATE EXTENSION pg_stat_statements`; otherwise `null`); job queue by status and oldest queued age; BestTime budget used and limits today and this month, provider calls in flight across processes, reconciliation backlog; the answering process's metrics |
| `GET /internal/admin/besttime/holds` | Database | Held paid calls: count, oldest age, credits at stake, rows |
| Existing: `besttime_budget_alert`, `besttime_unreconciled_holds`, `besttime_completion_write_failed`, `db_pool_exhausted`, `database_unavailable`, `job_failed` log lines | — | — |

Percentiles are bucket upper bounds (5, 10, 25, 50, 100, 250, 500 ms, 1, 2.5, 5, 10, 30 s), so they are conservative.
To combine processes, sum the counts and take the maximum of the percentiles, or read the busiest process.

Cardinality is bounded: route templates (no ids), method, status class, provider operation and outcome. No user id,
coordinate, query string or token appears in any metric.

Overhead (measured in the batch 2 benchmark): one histogram update per request and per SQL statement; no extra
database query on the request path.

## 2. Service level indicators and initial objectives (targets, not yet measured in production)

| SLI | Source | Objective |
|---|---|---|
| Cached read latency p95 (`GET /crowds/conditions`, `/destinations`, `/quiet-nearby` cache) | `metrics.routes` | < 300 ms at the defined peak |
| Availability | `metrics.statuses` 5xx share | ≥ 99.5 % per month |
| Overload | `metrics.counters.service_busy` | 0 at normal load |
| Pool checkout p95 | `metrics.pool_wait` | < 5 ms |
| Job freshness | admin `jobs.oldest_queued_age_seconds` | < 300 s |
| Provider spend | admin `besttime.budget` | below 75 % of each monthly bucket |

## 3. Alerts

| Alert | Rule | Action |
|---|---|---|
| Errors | 5xx > 2 % of requests for 5 min | Check `database_unavailable`, deploys, logs |
| Overload | `service_busy` > 0 for 3 consecutive intervals | Check pool checkout p95, slow statements, CPU; scale only after that |
| Latency | overall p95 > 500 ms for 10 min | Slow statements, CPU ms per request, provider late tasks |
| CPU | `cpu_s / interval_s` > 0.7 per worker for 7 days (peak hours) | Scaling trigger (cost policy § 9) |
| Memory | `rss_mb` growth across intervals without traffic growth, or host available memory < 15 % | Investigate leak; sizing trigger |
| Slow SQL | `slow_statements` > 10 per interval | `GET /internal/admin/metrics` → `slow_statements` |
| Jobs | oldest queued > 10 min, or any `dead` job | Worker health |
| Provider budget | existing `besttime_budget_alert` at 50 / 75 / 90 % | Founder review |
| Reconciliation | `besttime_unreconciled_holds` at ERROR level (≥ 3 holds or oldest ≥ 24 h) | Reconcile (BestTime README) |
| Backups | latest backup older than 26 h | Host runbook (when a host exists) |

## 3a. Operating signals in `GET /internal/admin/metrics` (batch 3)

Counts, codes and timestamps only: no ids, email addresses, birth dates, coordinates, tokens, job payloads, error
messages or SQL parameters. No paid monitoring product is needed; poll the endpoint or `/readyz` from a host script.

| Signal | Field | Alert when | Action |
|---|---|---|---|
| Availability | `availability.ready`, `.migration`; externally `/readyz` | `/readyz` not 200 for 2 min | Database and API logs; recovery mode |
| Request latency | `process.requests.p95_ms`, `process.routes` | § 3 Latency | § 3 |
| API errors | `process.statuses`, `process.counters.http_503` | § 3 Errors | § 3 |
| Connection use | `database.total_connections`, `.max_connections`, `.utilisation`, `.pool` | utilisation > 0.8 | Check pool sizing (CREDENTIALS_SETUP § 0) |
| Connection failures | `database.connect_errors`; counter `db_connect_errors` in the `metrics` line | > 0 in 2 intervals | PostgreSQL health, network |
| Worker availability | `workers.active_last_15m`, `.last_job_finished_at` | 0 active workers | Restart the worker |
| Job failures | `jobs.failures_by_kind` (`dead`, `failed`, `retrying`) | any `dead` | Diagnostics, worker logs |
| Pending job age | `jobs.oldest_queued_age_seconds` | > 600 | Worker health |
| Provider credits | `besttime.budget` | 75 % of a monthly limit | Founder review |
| Budget exhaustion | `besttime.exhausted_scopes`, `.unconfigured_scopes`, `.blocked_today` | `enabled` and any exhausted scope | Expected until a budget is set; else founder review |
| Provider failures | `besttime.provider_calls_24h.failure_rate` | > 0.2 with ≥ 20 finished calls | BestTime status, holds |
| Media cleanup | `jobs.media_cleanup_dead` | > 0 | Remove the files, requeue |
| Account deletion | `accounts.failed_deletions`, `.overdue_deletions`, `.oldest_overdue_age_seconds` | any failure, or overdue > 1 h | `account_cleanup_failed` logs |
| Backups | `backup.last.status`, `.offsite_copied`, `.last_ok_age_seconds` | `failed`, not copied off-site, or age > 26 h | DISASTER_RECOVERY runbook |
| Ledger reconciliation | `deletion_ledger.last_check` (`ok`, `corrupt`, `missing_sources`), `.recovery.restricted` | `ok=false`, or restricted | DISASTER_RECOVERY runbook |

Limits of these signals: `process`, `database.pool` and `database.connect_errors` describe only the API process that
answered, for its current interval; the worker writes no `metrics` line. `workers` is derived from the job table, so it
shows processes that claimed work, not idle ones. The admin endpoint needs the database and is blocked in recovery mode,
so watch `/readyz` and the container health checks from outside. `backup` reads `ROVA_BACKUP_DIR/last-backup.json`: the
API container must see that directory, otherwise `last` is `null`.

## 4. Retention and cost

Keep `metrics` lines 30 days and access lines 7-14 days. At 60 s and 2 processes the metrics lines are about 2,900 a
day (a few MB a month). If access-log volume ever exceeds the log budget, sample 2xx access lines and keep every 4xx/5xx
line; the `metrics` line keeps exact counts regardless.
