# Production readiness assessment (backend), 2026-12-30

Status after backend batches 1-3. **Verdict: the code is ready for a staging deployment; production is not ready**,
because no host, TLS endpoint, backup schedule, alerting destination or production secret exists yet (B-07 and the
blockers below). Nothing here is provisioned. Costs and sizes: `performance/BATCH3_2026-12-30.md` § 9.

## 1. Summary by area

| Area | Ready in code | Missing before launch | Owner |
|---|---|---|---|
| Deployment | Container image, Alembic migrations (online, re-runnable), `/healthz`, `/readyz`, graceful drain of provider work on shutdown, single-flight across processes | Host (B-07), systemd units or compose file for API (2 workers) and job worker, release procedure, zero-downtime restart | Founder decision + backend |
| TLS and edge | `FORWARDED_ALLOW_IPS` trust model (DEF-03), body limits, JSON gzip | Reverse proxy with TLS (Caddy with automatic Let's Encrypt: $0), domain and DNS, HSTS, proxy rate limits for anonymous reads | Backend + founder (domain) |
| Backups | Restore script and procedure for the catalogue (tested: 160 s); `pg_dump` of the whole database under load measured (237 s, 1.7 GB, no errors) | Daily logical dump of user data, EBS snapshots, retention (7 daily + 4 weekly), storage location decision (DPDP review, policy § 11) | Founder decision + backend |
| Restore testing | Catalogue restore verified against checksums | Monthly restore drill of the production dump to a scratch database, with recorded time (target RTO ≤ 4 h, RPO ≤ 24 h, proposed) | Backend |
| Monitoring | `metrics` log line per process, `GET /internal/admin/metrics`, slow-statement and hold logs (`OBSERVABILITY.md`) | Log shipping (CloudWatch agent or journald + a free log store), dashboards | Backend |
| Alerts | Rules defined in `OBSERVABILITY.md` § 3 | Alert destination (e-mail or chat), on-call owner, alert test | Founder + backend |
| Secrets | All secrets from environment; `SecretStr`; secret epochs for contributor hashes; redaction in logs; incident runbook exists | Production secrets generated (B-05), storage in SSM Parameter Store SecureString or a 0600 env file, rotation schedule, access list | Founder + backend |
| Incident handling | DEF-01 runbook (held paid calls), credential-exposure runbook | Severity levels, first-response steps for database down / provider down / budget exhausted / overload, contact list, post-incident template | Backend + founder |
| Third parties | BestTime ledger, budgets, circuit, deadlines | Google OAuth, Play, Pub/Sub, FCM configuration (B-01-B-04); BestTime plan decision | Founder |
| Legal and privacy | Location minimisation, k-anonymity, retention purges | Location disclosure approval (B-13), DPDP review (B-29), Play declarations (B-36) | Founder / counsel |

## 2. Deployment plan (proposed, $0 beyond the host)

* One `m7g.large` (2 vCPU / 8 GiB) in `ap-south-1`: PostgreSQL 16 + PostGIS 3.4, two API processes
  (`uvicorn --workers 2`, or two units behind the proxy for rolling restarts), one job worker, Caddy.
* Caddy terminates TLS and forwards to `127.0.0.1:8000`; `FORWARDED_ALLOW_IPS=127.0.0.1`; uvicorn listens on loopback
  only; security group allows 443 (and 80 for the ACME challenge) only.
* PostgreSQL: `shared_buffers=2GB`, `shared_preload_libraries=pg_stat_statements`, listen on localhost.
* Venue refresh on a temporary instance (Plan A adapter) or at 03:00 IST on the host with `--max-extracts 1`.
* Release: build image → run migrations → restart worker → restart API processes one at a time → check `/readyz`.
* Before launch: run the batch 3 launch-mix benchmark on the host (§ 8 of the batch 3 report); pass criteria: cached
  read p95 < 300 ms at the expected holiday peak, 0 errors, CPU < 70 %.

## 3. Backup and restore (proposed)

| Item | Proposal | Cost (estimate) |
|---|---|---|
| EBS snapshot | Daily, 7 kept (incremental) | ≈ $0.75-1.25 / month |
| Logical dump | Daily `pg_dump -Fc` of the non-catalogue schemas (users, ledgers, presence aggregates), 7 daily + 4 weekly; full dump weekly | ≈ $1.9 / month on EBS (policy placeholder) |
| Catalogue | Reproducible from the published baseline plus refresh | $0 |
| Drill | Monthly restore to a scratch database; record duration and row counts | — |
| Targets (proposed) | RPO 24 h, RTO 4 h | — |

Backups must not go to R2/S3 until the DPDP review decides the location (founder, 2026-12-25).

## 4. Incident handling (first-response outline)

| Situation | Signal | First steps |
|---|---|---|
| Database down | `database_unavailable` 503s, `/readyz` 503 | Check disk, memory, PostgreSQL log; restart; restore if corrupted |
| Overload | `service_busy` 503s, p95 rising | Check slow statements and CPU; shed anonymous load at the proxy; scale up on the trigger table |
| Provider outage | circuit open, `provider_outage` reasons | Nothing to do: cached and typical data are served; check BestTime status |
| Provider budget | `besttime_budget_alert` | Founder decision on limits; users see `budget_limited` |
| Held paid calls | `besttime_unreconciled_holds` ERROR | Reconcile per `besttime/README.md` |
| Credential exposure | Any | `security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md` procedure: stop, rotate, record |

## 5. Launch blockers (backend view)

B-01-B-05 (credentials and production secrets), B-07 (host), B-13/B-29/B-36 (disclosure and legal), DEF-06 (crowd
data coverage: verified alternatives depend on the provider budget), plus the items in § 1 marked missing. Merge the
PR stack in the order of `PR_STACK_REVIEW_2026-12-30.md`.
