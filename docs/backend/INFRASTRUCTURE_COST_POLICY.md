# ROVA infrastructure decision and cost policy

**Status: authoritative.** Every sprint reads this file at the start and updates it at the end (§ 15).
Rules for agents: `.kiro/steering/rova-backend-rules.md`. Decision record: ADR-B029 in
`docs/ARCHITECTURE_DECISIONS.md`. Blockers: B-07 (hosting and object storage) and B-32 (refresh host) in
`docs/BLOCKERS.md`.

Last updated: 2026-12-26 (Sprint 3 closure: § 14.3 projections and § 16.4; Sprint 1 update § 16.1). All prices below were fetched on
**2026-12-25** unless a row says otherwise. Prices are in USD, exclude taxes, and are planning figures. Re-verify a
price on its official page before any purchase.

**Current state in one paragraph.** Only the existing Kiro sandbox is approved, and it is approved for ingestion
and scheduler validation at no cost. ROVA pays for nothing today: actual recurring spend is **$0/month** and no
one-time expense has been incurred. Production hosting is **not operational**: no authorized host has been
configured or tested (B-07), and no host runs the scheduled venue refresh (B-32). Founder preferences recorded on
2026-12-25: AWS Mumbai (`ap-south-1`) as the initial region and Cloudflare R2 as object storage (technically
validated, account not created). AWS Activate credits are **not assumed**, so Plan A and Plan B are both
maintained. Nothing on AWS, Cloudflare or any other provider has been provisioned. `deploy/aws/` contains
templates only, marked NOT DEPLOYED. Server sizes are derived from Sprint 1 measurements in § 13.3.

---

## Contents

0. Mandatory decision framework for new external services
1. Approved infrastructure architecture
2. Plan A: credit-supported deployment
3. Plan B: minimum-cost deployment
4. Current service inventory
5. Free-tier limits and eligibility
6. Promotional credit expiration dates
7. One-time expenses
8. Monthly recurring expenses
9. Scaling triggers
10. Alternative service options
11. Founder approval requirements
12. Infrastructure decision history
13. Verified price list (sources, fetch status, expected workload); § 13.3 server sizing from measurements
14. Scaling estimates at 100 / 1,000 / 10,000 / 100,000 MAU
15. Sprint procedure
16. Sprint updates (§ 16.1 Sprint 1)

---

## 0. Mandatory decision framework for new external services

Before any new external service (hosting, storage, SaaS API, managed database, CI minutes, paid data) is added,
write a short entry in § 12 that answers all nine points. Without the entry and founder approval (§ 11) the
service is not added.

| # | Question | What a sufficient answer contains |
|---|---|---|
| 1 | Why is it needed? | The concrete requirement, the blocker id, the measured workload |
| 2 | Can existing infrastructure do it? | Sandbox, existing PostgreSQL/PostGIS, Redis, the backend job queue, an authorized developer machine |
| 3 | Free alternatives | Open-source or self-hosted options, with their operating effort |
| 4 | Free-tier limits | Exact limits with source URL and fetch date. Never "free forever" unless the provider says so, and then still with the provider's stated conditions |
| 5 | Cost with credits | Gross monthly consumption that credits would absorb, and the credit expiry date |
| 6 | Cost without credits | Cash cost per month at the measured workload and at the next scaling step |
| 7 | Lock-in | Proprietary APIs or formats; what would have to be rewritten to leave |
| 8 | Migration and fallback | How to move to the other plan (A ↔ B) and how long it takes |
| 9 | Security, reliability, performance | Data exposure, credentials, least privilege, availability limits, latency |

---

## 1. Approved infrastructure architecture

**Approved today (2026-12-25):** the existing Kiro sandbox, for development, ingestion and scheduler validation.
Expense: none. Nothing else is approved. **Preferred, not approved** (founder, 2026-12-25): AWS `ap-south-1`
(Mumbai) as the initial region for either plan, and Cloudflare R2 for object storage. A preference does not
authorize an account, a checkout or any resource (§ 11).

**One codebase for both deployment plans.** Plan A and Plan B run the same backend, database schema, ingestion
pipeline, API contract, tests and security/privacy controls. Only the host that runs them differs.

| Layer | Component (same in Plan A and Plan B) | Status |
|---|---|---|
| API | FastAPI app from `backend/Dockerfile` (`python:3.12-slim`) | Runs in the sandbox only |
| Database | PostgreSQL 16 + PostGIS 3.4 (`destinations`, `places`, `timezone_areas`, …) | Sandbox database only; live DB empty |
| Cache / queue | Redis + the backend job queue | Sandbox only |
| Venue refresh | `backend/scripts/venue_refresh.sh` → `uv run --group ingest python scripts/venue_ingest.py scheduled` under a host lock, with retries and JSON logs. Units for systemd/cron: `deploy/venue-refresh/` | Validated in the sandbox; no production host (B-32) |
| Object storage | Local storage backend; S3/R2 presigning implemented. R2 compatibility tested offline (`tests/test_storage_r2_compat.py`, 27 passed; F1–F4 config fixes, `R2_STORAGE_EVALUATION.md`) | R2 preferred; no account, no bucket (B-07) |
| Open data (ODbL, B-31 Option A) | `ROVA-OpenData`: GitHub Release assets, 37 files, 927 MiB per weekly release (`venues/OPEN_DATA_EXPORT_PREVIEW.md`) | Export validated locally; **not published** |
| Push | Firebase Cloud Messaging adapter | Not configured (B-04) |
| Plan A adapter | `deploy/aws/` (EventBridge Scheduler → temporary EC2 → `venue_refresh.sh` → terminate) | Templates only, NOT DEPLOYED |

**Architecture rules**

* No Kubernetes, Kafka, microservices, Elasticsearch, separate per-country databases or paid venue providers
  without founder approval.
* No permanent compute for batch work. The venue refresh needs about 6.6 sandbox compute-hours per month, or
  about 9–16 instance-hours on a 2-vCPU instance including boot time (§ 13.1, § 13.3), so it runs on demand or
  on a host that already exists.
* Production is not described as operational until a real, authorized host is configured and tested end to end.

---

## 2. Plan A: credit-supported deployment

**Applies only if** AWS startup credits (AWS Activate) are approved **and** the founder approves activation.
Status: credits not applied for or not confirmed (unknown to the repository; founder to confirm, § 11).
Founder decision 2026-12-25: credits are **not assumed**. Plan A is kept up to date next to Plan B, so either can
be activated without code changes.

### 2.1 Design

```
EventBridge Scheduler (cron(30 21 * * ? *) UTC = 03:00 IST, flexible window 30 min)
  └─ universal target ec2:RunInstances (launch template, pinned version)
       └─ temporary EC2 instance (Graviton, 8 GiB; IMDSv2 only; no SSH; no inbound rules)
            ├─ user data: install uv → fetch the pinned backend release → backend/scripts/venue_refresh.sh
            │     (timeout 6 h; working files on a 60 GB gp3 root volume, deleted on termination)
            ├─ connects to the production PostgreSQL (B-07 decides where it is, § 2.3)
            ├─ sends the JSON run log to CloudWatch Logs
            └─ shutdown -h now  →  InstanceInitiatedShutdownBehavior = terminate
       safety: OS shutdown timer, plus a one-time Scheduler "terminate if still running" at launch + 6.5 h
```

* The scheduler fires daily. `venue_ingest.py scheduled` decides what is due (India every 7 days, other extracts
  every 14 days, ADR-B023). On days with nothing due the instance exits after the due check (about 5–10 min
  including boot and setup, estimated, not measured on EC2; the due check itself took 1 s in the sandbox).
* Concurrency: two instances at once are safe for data, because the pipeline takes a PostgreSQL advisory lock
  per extract (ADR-B021). They only waste compute.
* Instance type: **`m7g.large`** (2 vCPU Graviton, 8 GiB, non-burstable) with a 60 GB gp3 root volume, derived
  from the Sprint 1 measurements in § 13.3 (peak importer RSS 3.53 GB, peak temporary disk 12.72 GB). Estimated
  US run on it: about 1.0–1.8 h. This is the template default; the sizing confirmed it, so the templates are
  unchanged. Confirm with one benchmark run before enabling the schedule (§ 13.3).
  * `c7g.xlarge` (4 vCPU, 8 GiB). Use it only if a measured run exceeds the § 9 duration trigger.
  * Rejected: `m7g.medium` / `c7g.large` (4 GiB): 3.53 GB peak RSS is 82 % of 4 GiB, above the 75 % trigger.
  * `t3.large` / `t4g.large` are burstable. A refresh keeps the CPU busy (2.8 cores on average during the US
    filter passes). The EC2 User Guide says a T3 instance that bursts at 100 % costs about 1.5 times an
    equivalent M5, at $0.05 per surplus vCPU-hour for t3 (us-east-1 example). They are therefore not the default.
* Arm64 (Graviton) is viable: `osmium` 4.4.0 publishes `cp312 manylinux aarch64` wheels (PyPI, 2026-12-25), and
  every package in `backend/uv.lock` has a Linux aarch64 wheel or is pure Python (checked locally on
  2026-12-25). PostGIS runs on the database host, not on the refresh instance.
* Spot: savings of 44–63 % versus On-Demand per the Spot Instance Advisor (§ 13.2), with interruption bands
  from "<5 %" to ">20 %" depending on type and region. The pipeline is restart-safe, but an interrupted Spot
  instance loses its local checkpoint files and the next run downloads the extract again. Not enabled. It is an
  option after the On-Demand benchmark.
* Region: the refresh instance runs in the **same region (and VPC) as the production database**. The founder
  prefers `ap-south-1` (Mumbai) as the initial region (2026-12-25): the first market is India, and Graviton
  On-Demand prices fetched for Mumbai are lower than in `us-east-1` (§ 13.2). `us-east-1` figures stay in this
  file for comparison only. Download speed from Geofabrik (Germany) to Mumbai is not measured.

### 2.2 Cost of the venue refresh under Plan A

Inputs: measured ≈ 6.6 compute-hours/month on the 8-vCPU sandbox (§ 13.1). On `m7g.large` that becomes about
**9–16 instance-hours/month** (estimate, § 13.3): 6.6–11.9 h of refresh work (1.0–1.8× the sandbox time) plus
about 25 daily no-op launches of 5–10 min each (boot, uv, release fetch, due check; not measured on EC2). The
2-vCPU runtime itself is **not measured**. The 10 h and 20 h columns bracket that estimate; 30 h stays as a
stress case (slow downloads, retries). All-in hourly rate = On-Demand instance + 60 GB gp3 pro rata + one
public IPv4.

| Region | Instance | All-in $/h | 10 h/month | 20 h/month | 30 h/month |
|---|---|---:|---:|---:|---:|
| ap-south-1 | m7g.large | 0.0708 | **$0.71** | **$1.42** | **$2.12** |
| ap-south-1 | c7g.xlarge | 0.1107 | $1.11 | $2.21 | $3.32 |
| ap-south-1 | t4g.large (plus possible surplus credits) | 0.0573 | $0.57 | $1.15 | $1.72 |
| us-east-1 | m7g.large | 0.0932 | **$0.93** | **$1.86** | **$2.80** |
| us-east-1 | c7g.xlarge | 0.1566 | $1.57 | $3.13 | $4.70 |
| us-east-1 | t3.large (plus possible surplus credits) | 0.0948 | $0.95 | $1.90 | $2.84 |

Per run (m7g.large, estimates from § 13.3): US extract about 1.0–1.8 h ≈ $0.07–0.13 (Mumbai) / $0.09–0.17
(us-east-1). India about 0.2–0.35 h including boot ≈ $0.01–0.02. A daily no-op launch of 5–10 min ≈ $0.01.
Measurement-based monthly estimate: 9–16 h ≈ **$0.64–1.13 (Mumbai)** / $0.84–1.49 (us-east-1).

Items that cost $0 at this workload: EventBridge Scheduler (about 62 invocations/month against 14 million free),
CloudWatch Logs (a few MB against 5 GB free), SSM Parameter Store standard parameters (no additional charge),
inbound data transfer (about 90 GB/month, free).
Not included: a NAT gateway (avoid it, § 2.3), the production database, and data sent from the instance to a
database outside AWS (counts toward the 100 GB/month free internet egress; volume not measured).

**Plan A monthly estimate for the refresh: about $0.6–1.1 (Mumbai, measurement-based), at most $2.1 in the
30 h stress case, of gross consumption, absorbed by credits while they last.** `us-east-1` would be $0.8–1.5
(at most $2.8). After the credits expire, the same amount is paid in cash unless the refresh moves to Plan B.

### 2.3 Database connectivity (depends on B-07)

The refresh writes staging tables (UNLOGGED; 8.63 GB for the US in B-33, 9.54 GB in the first US import) and
upserts into the production database. Several SQL phases (validation, admin attribution, dedup) run **on the
database server**: in the last US run (134) these phases took 1,299 s while the importer process used only 211
CPU seconds. The database host therefore needs at least 10 GB of free storage during a refresh and CPU and I/O
headroom at 03:00 IST, wherever the refresh runs.

| Option | How the refresh instance reaches PostgreSQL | Notes |
|---|---|---|
| A1. RDS for PostgreSQL in the same VPC | Instance in a public subnet with a public IPv4 (needed for Geofabrik, GitHub and PyPI), security group without inbound rules. RDS in private subnets accepts 5432 only from the refresh security group | No NAT gateway. A NAT gateway would cost $0.045/h plus $0.045/GB processed (US East Ohio example), about $33 + $4 per month for 24×7 and 90 GB. RDS instance prices are **not verified** (§ 13.2) |
| A2. Self-managed PostgreSQL/PostGIS on EC2 in the same VPC | Private IP, security group to security group | Cheapest AWS option for a 24×7 database; backups and upgrades are ROVA's work |
| A3. Database outside AWS (for example a Plan B host) | TLS with `sslmode=verify-full` over WireGuard or an SSH tunnel. Never an open 5432 port | Data from the instance to the database counts as AWS internet egress |

### 2.4 Activation and teardown

See `deploy/aws/README.md`. Activation requires every item in § 11 marked "Plan A". Teardown: disable and then
delete the schedule, terminate any running refresh instance, delete the launch template, the IAM roles and
policies, the SSM parameters and the log group. Afterwards, check the Billing console for remaining EBS
volumes, snapshots and Elastic IPs.

---

## 3. Plan B: minimum-cost deployment

**Applies if** credits are not approved, or after they expire. It is the most economical *reliable* option, in
this order of preference for the **venue refresh**:

| Rank | Option | Cash cost | Reliability and availability limits |
|---|---|---:|---|
| 1 | **Existing production worker host**, once B-07 chooses one, with the systemd timer from `deploy/venue-refresh/` | $0 incremental | Needs ≈ 17.6 GB free disk for the US extract (the importer's own check: 12.35 GB × 1.25 + 2 GiB; 12.72 GB measured peak), 10 GB free database space, ≥ 4 GiB available RAM (measured peak RSS 3.53 GB; the unit caps it at `MemoryMax=6G`). Competes with the API for disk reads and CPU during the run (measured, § 13.3), so it runs off-peak at 03:00 IST. Host size: § 13.3 |
| 2 | **Authorized developer machine** with the same systemd timer (`Persistent=true` catches up after downtime) | $0 cash (electricity and home bandwidth: ≈ 90 GB/month inbound; check ISP caps) | Runs only when the machine is on and online. A laptop that sleeps through 03:00 runs late, after it wakes. Needs secure access to the production database (WireGuard or SSH tunnel, TLS). The machine must be authorized by the founder and hold `ROVA_DATABASE_URL` only in a protected environment file. Not suitable for hosting the production API |
| 3 | **Temporary low-cost VM only for refresh windows** (the Plan A adapter paid in cash, or any provider's hourly VM) | ≈ $0.6–1.1/month in Mumbai (≤ $2.8 stress case, § 2.2) | Same as Plan A. Paid infrastructure: founder approval required |
| 4 | Free trials and credit-based free tiers (AWS Free plan $100–200 for 6 months, Oracle $300 for 30 days) | $0 for a limited time | **Not permanent.** The AWS Free plan account closes after 6 months or when credits run out, and the Free plan is ineligible for Activate credits (§ 5). Use for experiments only, never for production |

Not suitable: **GitHub Actions** for the refresh. The repository `TirthC27/ROVA` is private, so minutes are
billed against $12 (Free) or $18 (Pro/Team) of included compute per month (≈ 2,000–3,000 Linux 2-core minutes).
More importantly, a private-repository `ubuntu-latest` runner has **14 GB SSD in total** while the US extract
alone needs ≈ 17.6 GB free, and GitHub Support cannot increase runner storage. Measured need: 12.35 GB download +
filtered files = 12.72 GB peak (B-33). A job is also capped at 6 hours. GitHub Actions stays in use for CI only
(§ 4, § 16.1).

**Production API and database under Plan B** (B-07, still undecided): one VM running the API, PostgreSQL/PostGIS,
Redis and the venue refresh together is the cheapest reliable layout up to at least 1,000 MAU (§ 14). Size from
the measurements (§ 13.3): **recommended 2 vCPU / 16 GiB / 100 GB SSD** (for example EC2 `r7g.large` in
`ap-south-1`, ≈ $68/month all-in); **minimum 2 vCPU / 8 GiB / 80 GB with constraints** (Lightsail $44/month,
8 GB, 2 vCPU, 160 GB; or EC2 `m7g.large` ≈ $55/month all-in). The old $24 bundle (4 GB) is too small: the
importer alone peaks at 3.53 GB RSS. A developer machine is **not** an acceptable production API host. A free
"always free" VM (Oracle Ampere A1) is listed in § 10 with its limits and is not adopted.

**Object storage for map packages under Plan B** (B-07/B-10): Cloudflare R2 is the founder's preferred provider
(2026-12-25), subject to cost and compatibility validation. Validation result (`R2_STORAGE_EVALUATION.md`):
compatible with the existing S3 presigner without code changes, config bugs F1–F4 fixed, **$0/month for map
delivery up to 100,000 MAU** under the stated assumptions (§ 4, § 5, § 14). Open: Cloudflare account and R2
checkout (payment method likely required), a real-bucket acceptance run, and latency from India (§ 11). Same
provider under Plan A: R2 egress is free, while S3 `ap-south-1` egress would cost ≈ $32–419/month at
10,000–100,000 MAU.

---

## 4. Current service inventory

| Service | Purpose | Account / owner | Plan | Status (2026-12-25) | Cost |
|---|---|---|---|---|---:|
| Kiro sandbox (8 vCPU Xeon Platinum 8488C, 4 cores × 2 threads; 31 GB RAM; local loop-device disk) | Development, ingestion, scheduler validation, benchmarks | Existing | Both | **Approved, in use** (founder 2026-12-25: approved for ingestion and scheduler validation at no cost) | $0 ROVA-billed infrastructure (as reported). Kiro usage credits are outside this policy unless the founder asks to track them (§ 11) |
| PostgreSQL 16.10 + PostGIS 3.4.3 (conda-forge, ADR-B014) | Development database inside the sandbox | Sandbox | Both | In use | $0 |
| Redis | Not used by the code by default. Optional shared rate limiting when `ROVA_REDIS_URL` is set; in-process limits otherwise. The job queue is in PostgreSQL. | Sandbox | Both | Not in use | $0 |
| Geofabrik download server | OSM extracts (≈ 40.2 GB per full refresh; 35.93 GB for the 10 B-33 extracts) | Public, free | Both | In use (free) | $0 |
| timezone-boundary-builder release `2026f` (`timezones.geojson.zip`, 52,008,272 bytes, ODbL) | Venue timezone polygons (`timezone_areas`, 143 MB in the database) | Public GitHub release download | Both | **New in Sprint 1**, in use | $0 |
| GitHub (private repo `TirthC27/ROVA`, user-owned) | Source | Existing account | Both | In use | $0 extra (plan not recorded here) |
| GitHub private repo `TirthC27/ROVA-DEV-DATA` (approved 2026-12-26) | Release assets: venue catalogue dumps (1.64 GiB, < 2 GiB per file) | Founder account | Both | **In use, private.** Release `catalogue-2026-12-26` published 2026-12-26 with the rebuilt baseline `rova_catalogue_2026-12-26.dump` (1,763,946,338 bytes), re-downloaded, checksum-verified and restore-tested first (`DATABASE_RESTORE.md` § 2). Restores need only a read-only token on this repository | $0 (release storage and bandwidth are not quota-limited) |
| GitHub Actions: `backend.yml` (tests) and `docker-timezones.yml` (image tz database check, **new in Sprint 1**, push/dispatch only, no schedule) | CI | Existing account | Both | In use. 6 runs since 2026-12-24: 948 s of job time, 15.8–19 min (§ 13.1). Cache 188.9 MB of 10 GB; artifacts 71,765 bytes | $0 if the account is on GitHub Free (2,000 min/month, $12 included compute); founder to confirm the plan |
| GitHub `ROVA-OpenData` (public repo, ODbL share-alike offer, B-31 Option A) | Weekly open data release: 37 GitHub Release assets, 927 MiB (972,132,893 bytes), largest asset 89.9 MiB | — | Both | **Planned.** Export validated locally; repository not created, nothing published | $0 within GitHub limits (§ 5) |
| AWS account | Plan A (and Plan B if the host is on AWS) | — | A | **Does not exist / not confirmed.** Preferred region `ap-south-1` | — |
| AWS Activate credits | Plan A | — | A | **Not confirmed; not assumed** (founder 2026-12-25) | — |
| EventBridge Scheduler, EC2, EBS, CloudWatch Logs, SSM Parameter Store | Plan A refresh adapter | — | A | Templates only (`deploy/aws/`), NOT DEPLOYED; instance type `m7g.large` confirmed by measurements (§ 13.3) | — |
| Production API/DB host | Live service | — | Both | **Not chosen, not operational (B-07).** Sizing § 13.3 | — |
| Cloudflare R2 | Offline map packages (B-10); **no database backups** until the privacy and storage-location review (founder 2026-12-25) | — | Both | **Preferred** (founder 2026-12-25), subject to validation of actual compatibility, cost and security on a real bucket; technically validated offline only (`R2_STORAGE_EVALUATION.md`); no account, no checkout, no bucket | $0/month expected up to 100,000 MAU (§ 14) |
| Amazon S3 | Alternative object storage; optional backend artifact for Plan A | — | A | Not chosen | — |
| Firebase project + FCM | Push | — | Both | Not configured (B-04) | FCM is no-cost |
| Google Play Console | Billing, distribution | — | Both | Not configured (B-02) | Service fees on sales only (§ 13.2) |
| BestTime.app (`docs/backend/besttime/README.md`) | External crowd data: typical week + live, server-side only | Founder's BestTime account (free credits; no subscription) | Both (identical code; BestTime credits are independent of AWS credits) | **In use since Sprint 2** for development and validation. Balance 2026-12-26: 9,929 forecast + 9,999 query credits of 10,000 + 10,000 | **$0 actual** (free credits). Paid plans not started; 50 % coupon not redeemed |

---

## 5. Free-tier limits and eligibility

Never assume that a free tier is unlimited or permanent. Each row states the limit as published and the fetch
date.

| Offer | Limit as published (fetched 2026-12-25) | Eligibility and conditions | ROVA use |
|---|---|---|---|
| AWS Free Tier (credit model, new accounts; "starting July 15, 2025" per the Secrets Manager pricing page) | $100 credits at sign-up plus up to $100 more for completing activities. Free plan: up to 6 months or until credits are used | New customers only; not for anyone who has or had an AWS account. Free plan: limited service set; the account is suspended when the plan ends and erased after 90 days unless upgraded. **Free plan accounts are ineligible for promotional credits such as AWS Activate.** Paid plan: credits apply to bills. The FAQ says credits expire 12 months after account creation, while other FAQ answers say 6 months: plan on 6 months | Experiments only. Plan A needs a **Paid plan** account to receive Activate credits |
| AWS "Always free" | 30+ services with monthly limits, on Free and Paid plans | Limits per service | See the next rows |
| EventBridge Scheduler | 14,000,000 invocations/month, then $1.00 per million | Calculated across all regions; unused usage does not roll over | ≈ 62/month |
| CloudWatch | Logs: 5 GB of data (ingestion, archive storage, Logs Insights scans); 10 alarm metrics; 3 dashboards; 1 M API requests | — | A few MB/month of refresh logs; 1–2 alarms |
| SSM Parameter Store, standard tier | No additional charge; 10,000 parameters per account and region; 4 KB values | — | 3–5 parameters |
| Data transfer | Inbound from the internet: free. Outbound to the internet: first 100 GB/month free, aggregated across AWS services and regions (S3 pricing page) | — | ≈ 90 GB/month inbound for the refresh |
| RDS for PostgreSQL | Page states 750 h/month on selected Single-AZ instances, 20 GB gp2, 20 GB backups, for 12 months | **Conflicts with the credit-based model above.** Treat as not applicable to new accounts until verified on the Free Tier page | None |
| Cloudflare R2 | 10 GB-month Standard storage, 1 M Class A, 10 M Class B operations per month; egress free; usage rounded up to the next unit; failed-auth requests not charged | Standard storage only (not Infrequent Access). An R2 subscription must be purchased through a dashboard checkout before any API token can be created (official docs). A payment method is **likely required even at $0** (community answers only, not an official page; confirm at checkout). No hard spending cap described on the fetched pages. Jurisdictions `eu`, `fedramp`, `us` only: **no India jurisdiction**; location hint `apac` is best effort | Map packages: Goa set 0.12 GB; Class B leaves the free tier at ≈ 2.9 M MAU (base) or ≈ 250,000 MAU (high scenario) (`R2_STORAGE_EVALUATION.md` § 7) |
| GitHub Actions (private repos) | Included compute: Free $12, Pro $18, Free for organizations $12, Team $18, Enterprise Cloud $300 per month (Free: 2,000 Linux 2-core minutes at $0.006); artifacts 500 MB–50 GB; cache 10 GB per repository; included compute resets each billing cycle | Usage is blocked at the limit without a payment method. Failed runs consume minutes too | CI only; unsuitable for the refresh (§ 3). Sprint 1 use since 2026-12-24: 15.8–19 min; December 2026 total 58 min (rounded per job) |
| GitHub repositories and releases | Files: warning above 50 MiB, blocked above 100 MiB. Repositories: ideally < 1 GB, < 5 GB strongly recommended. Releases: ≤ 1,000 assets per release, each < 2 GiB, no total size or bandwidth limit; a single push ≤ 2 GiB | Public repositories | `ROVA-OpenData`: 37 assets, 927 MiB per weekly release, largest 89.9 MiB (4.4 % of the 2 GiB asset limit); repository holds 8 documents (46.9 kB) + `manifest.json`, data not committed. Weekly releases add ≈ 3.9 GiB/month of release storage, for which no limit is stated (re-check if GitHub publishes one) |
| Geofabrik | "Free download server", "offered free of charge by Geofabrik GmbH" | No numeric fair-use limit found on the fetched pages. ROVA downloads each extract at most once per refresh, resumes partial files, and never downloads in parallel | ≈ 90 GB/month |
| Firebase Cloud Messaging | "No-cost" product | Firebase project required | Push (B-04) |
| Oracle Cloud Free Tier | "Always Free" services, including Arm Ampere A1 compute, "available for an unlimited time; some limitations apply"; $300 trial credit for 30 days | One account per person; card verification; capacity-limited; accounts idle for 30+ days may be reclaimed. A1 OCPU and memory quotas **not verified** | Not adopted (§ 10) |

---

## 6. Promotional credit expiration dates

| Credit | Amount | Granted | Expires | Source / status |
|---|---|---|---|---|
| AWS Activate | — | **Not granted / not confirmed** | Shown in the AWS Billing console after approval. AWS says Activate credits "usually expire within 1–2 years depending on the package" | https://aws.amazon.com/aws-startups/learn/everything-you-need-to-know-about-aws-activate-credits/ (fetched 2026-12-25) |
| AWS Free Tier credits | — | No account | 6 months on the Free plan (12 months is also stated for Paid plan accounts; plan on 6) | https://aws.amazon.com/free/free-tier-faqs/ (fetched 2026-12-25) |
| Others | — | None | — | — |

Rules: record every credit here on the day it is granted, with the expiry date from the provider's console.
At 90, 30 and 7 days before an expiry, the sprint report states the remaining balance and the Plan B migration
status.

---

## 7. One-time expenses

| Item | Amount | Date | Approved by | Status |
|---|---:|---|---|---|
| None incurred (Sprint 1 closed 2026-12-25 with no purchase, account creation or checkout) | $0 | — | — | — |
| Expected later (not approved): Google Play developer registration, domain name, TLS certificates (free via ACME if self-managed) | Not verified | — | — | Founder decision |
| Expected later (not approved): Cloudflare R2 subscription checkout | $0 expected; payment method likely required | — | — | Founder decision (§ 11) |
| Expected later (not approved): Plan A benchmark launches before enabling the schedule (one small extract + one US run on `m7g.large`, Mumbai) | ≈ $0.10–0.20 gross (≈ 1.5–2.5 instance-hours, estimate) | — | — | Only with Plan A activation (§ 11) |

---

## 8. Monthly recurring expenses

| Item | Plan | Amount/month | Since | Approved by |
|---|---|---:|---|---|
| None. Nothing is provisioned. The Kiro sandbox incurs no ROVA-billed infrastructure cost (as reported); GitHub Actions use stays inside the included compute if the account is on GitHub Free | — | **$0 (actual, 2026-12-25)** | — | — |
| BestTime: free credits only (no subscription) | Both | **$0 (actual, 2026-12-26)** | Sprint 2 | Founder (Sprint 2 brief) |

**Projected, not approved** (Mumbai, On-Demand, 730 h/month; sizes from § 13.3; prices § 13.2):

| Item | Plan A (gross, absorbed by credits) | Plan B (cash) |
|---|---:|---:|
| Venue refresh | Temporary `m7g.large` + 60 GB gp3 + IPv4, 9–16 instance-hours ⇒ **$0.64–1.13** (stress case 30 h: $2.12) | On the all-in-one host ⇒ **$0 incremental**; or the same temporary VM in cash ⇒ $0.64–1.13 |
| Production API + database host | `m7g.large` 2 vCPU / 8 GiB + 80 GB gp3 + IPv4 ⇒ **≈ $53.51** (the refresh runs elsewhere, so 8 GiB is enough) | All-in-one recommended 2 vCPU / 16 GiB + 100 GB (EC2 `r7g.large`) ⇒ **≈ $67.59**; minimum with constraints Lightsail 8 GB ⇒ **$44** (or EC2 `m7g.large` + 100 GB ⇒ $55.33) |
| Object storage (R2, maps) | $0 up to 100,000 MAU | $0 up to 100,000 MAU |
| Open data (GitHub Releases) | $0 | $0 |
| CI (GitHub Actions) | $0 within the included compute | $0 within the included compute |
| **Total at 100–1,000 MAU** | **≈ $54–55** | **≈ $44–68** |

**BestTime (projected, not approved; § 14.1).** Free credits first (≈ 9,929 forecast-bucket credits left; at the
modelled 100-MAU demand of ≈ 600-1,600 credits/month, or up to ≈ 3,100 with frequent Quiet Nearby use, they last
≈ 3-17 months, an estimate). After that the cheapest plan with live data is Pro Usage: $99 base + tiered usage
⇒ **≈ $104-127/month at 100 MAU**. Basic Usage ($29 minimum, $0.04/credit) has no live data. The 50 % coupon is not
applied in any figure (its scope is unconfirmed).

The refresh alone is the only item that Sprint 1 measured end to end. Host totals are planning figures until the
§ 13.3 benchmarks run on a real host.

---

## 9. Scaling triggers

Upgrade only on **measured** need. MAU tiers in § 14 are planning checkpoints, not triggers.

| Area | Trigger (measured) | Action |
|---|---|---|
| Venue refresh duration | A run exceeds 4 h, or the 6 h timeout ends a run twice in a month | Limit each invocation with `--max-extracts` first (all non-India extracts fall due together, § 13.3), then benchmark the next size (`m7g.large` → `c7g.xlarge`) |
| Refresh memory | Peak RSS > 75 % of instance RAM (now 3.53 GB of 8 GiB = 41 %, US filter passes, B-33) | Move to 16 GiB |
| Refresh disk | The importer's resource check fails, or free disk < 1.5× the largest extract | Increase the gp3 volume (60 GB now; 12.72 GB measured peak) |
| API latency during a refresh | Nearby query P95 > 200 ms during a refresh write phase on the production host (now 90.9 ms for the US after mitigation, 168.5 ms maximum for Canada, sandbox) | Move the refresh off peak or off the host (Plan A temporary instance), then add RAM to the database host |
| Database storage | Used > 70 % of allocated, including the 10 GB staging headroom | Grow storage; review retention of runs and staging |
| API latency | `GET /destinations` P95 > 200 ms (target) at peak for 7 consecutive days | Profile first (cold cache, indexes), then scale up the host, then add an API instance |
| API host CPU | Peak-hour average > 70 % for 7 days | Scale up, or split the database from the API host |
| Database memory | Cache hit ratio < 99 % on `destinations` at peak | More RAM for the database host |
| Object storage | R2/S3 usage > 80 % of a free-tier limit for 2 consecutive months | Founder review of the paid tier |
| Credits | Burn rate exhausts credits before expiry, or > 50 % consumed | Founder review; prepare the Plan B migration |
| Spend | Any unbudgeted charge > $1 | Stop, investigate, report in the sprint review |
| BestTime credits | Budget alert ≥ 75 % of a monthly bucket limit, or free credits projected to run out within 2 months | Founder review: raise limits, choose Pro Usage vs Pro Venues (§ 14.1) |
| BestTime cache efficiency | Live cache hit ratio < 30 % for a month at > 1,000 lookups, or a single venue > 200 live calls/month | Review demand pattern; consider enabling the proactive plan only for hot venues, or Pro Venues for a fixed venue set |
| BestTime match quality | > 10 % of attempted matches end `ambiguous` in a month | Review `besttime_venue_mappings` evidence; tune `matching.py` with recorded cases |
| Presence submissions (Sprint 3) | More than 10 per second at peak, measured at the API. The projection is 9.1 per second at 100,000 users (§ 14.2) | Review the host size before adding an API instance |
| Geofence cell requests (Sprint 3) | More than 1 per second at peak, or the densest cell (933 venues, 1,028 kB uncompressed) above P95 500 ms with 10 concurrent clients on the target host (sandbox: P50 1.44 s at 10 clients) | Compress the cell response first (about 252 kB with gzip), then review the host size |

---

## 10. Alternative service options

Candidates evaluated or recorded. None is adopted without § 0 and § 11.

| Need | Option | Notes (fetched 2026-12-25) |
|---|---|---|
| Refresh compute | EC2 On-Demand Graviton (`m7g.large`, `c7g.xlarge`) | Plan A default; § 13.2 |
| Refresh compute | EC2 Spot | 44–63 % cheaper; interruptions lose local checkpoints; option after benchmarking |
| Refresh compute | Lightsail bundle | Monthly bundles (from $5); a permanent instance, so it only makes sense if it is also the production host |
| Refresh compute | GitHub Actions | Rejected: 14 GB runner SSD < 17.6 GB required; private-repository minutes are billed |
| Refresh compute | Oracle Always Free Ampere A1 | Free with capacity and idle-reclaim limits; A1 quotas not verified; a second cloud account and vendor |
| Production DB | RDS for PostgreSQL | Managed backups and patching; instance prices **not verified** (§ 13.2) |
| Production DB | Self-managed PostgreSQL/PostGIS on a VM | Cheapest; ROVA operates backups, upgrades and monitoring |
| Production host (all-in-one, Plan B) | EC2 `r7g.large` (2 vCPU / 16 GiB) | Recommended size class (§ 13.3); $0.0751/h in ap-south-1 ≈ $54.82/month before storage |
| Production host (all-in-one, Plan B) | EC2 `m7g.xlarge` (4 vCPU / 16 GiB) or Lightsail $84 (4 vCPU / 16 GB / 320 GB) | Only if the 2-vCPU benchmark is CPU-bound; $0.1166/h ≈ $85.12/month in ap-south-1 |
| Production host (all-in-one, Plan B) | Lightsail $44 (2 vCPU / 8 GB / 160 GB) or EC2 `m7g.large` | Minimum with constraints (§ 13.3); Lightsail per-region price for Mumbai not verified |
| Map packages / photos | Cloudflare R2 | **Preferred** (founder 2026-12-25), validated technically. Free egress; Standard $0.0185/GB-month for subscriptions starting on or after 2027-01-01 (now $0.015; existing subscriptions move on 2027-03-15); 10 GB-month free; no India jurisdiction |
| Map packages / photos | Amazon S3 Standard | Fallback. $0.023 (us-east-1) / $0.025 (ap-south-1) per GB-month; ap-south-1 internet egress $0.1093/GB beyond the shared 100 GB/month free allowance ⇒ ≈ $32–419/month at 10,000–100,000 MAU |
| Open data distribution | GitHub Releases on `ROVA-OpenData` | **Planned** (B-31 Option A). Assets < 2 GiB each; no bandwidth limit stated; 927 MiB per release; $0 |
| Crowd data | BestTime (paid) | **Not adopted**; pricing page could not be fetched (§ 13.2) |
| Secrets | SSM Parameter Store standard (free) vs Secrets Manager ($0.40 per secret-month) | Parameter Store is enough for one database URL; rotation is not needed for the refresh |

---

## 11. Founder approval requirements

Nothing in this list may be done by an agent without a recorded founder decision (date and wording in § 12).

| Decision | Needed for | Status (2026-12-25) |
|---|---|---|
| AWS account: create or designate one on the **Paid plan**, with MFA, a budget / billing alarm and a spend limit | Plan A; Plan B if the host is on AWS | **Open.** No account exists or is confirmed |
| AWS Activate application and its outcome (tier, amount, expiry, § 6) | Plan A | **Open.** Not applied for or not confirmed; credits are **not assumed** (decided) |
| Region | Both | **Decided as a preference:** `ap-south-1` (Mumbai) initially. Binding once a host is approved |
| Plan A activation: benchmark launches (§ 7), then `deploy/aws/` schedule `ENABLED`; instance type `m7g.large` (measurement-based, § 13.3); whether Spot is allowed | Plan A | **Open** |
| Production host and database location (B-07): Plan A host (`m7g.large` + temporary refresh instance) or Plan B all-in-one (2 vCPU / 16 GiB recommended, 8 GiB minimum, § 13.3). Production stays **not operational** until a host is configured and tested end to end | Both | **Open** |
| Refresh host (B-32): Plan A temporary instance, the production host's systemd timer, or an authorized developer machine | Both | **Open** |
| Sprint 3 presence contribution: disclosure and 18+ wording (B-29, B-37), Google Play background-location declaration (B-36), and founder approval of background contribution and of associated boundaries staying off (B-38) | Both | **Open.** Code is implemented; no approval is recorded |
| Cloudflare R2: ROVA-owned Cloudflare account (2FA), R2 subscription checkout with a payment method (expected charge $0), one private bucket with location hint `apac`, two bucket-scoped tokens, then the acceptance run (Range 206, expiry 403, throughput from an Indian mobile network) (`R2_STORAGE_EVALUATION.md` § 10) | Both (B-07, B-10) | **Open.** R2 preferred and validated technically; pending the account |
| Database backups on R2 or S3 (personal data; DPDP cross-border question) | Both | **Not allowed for now** (founder 2026-12-25): no production database backup is uploaded to R2 until the privacy (DPDP) and storage-location requirements have been reviewed. Separate from map storage |
| Database backup location, retention and cost (11 copies, § 14.3.4). Costed on EBS or Lightsail disk until decided; no R2 or S3 backup without the DPDP review | Both | **Open.** Costed in § 14.3 as a placeholder |
| `ROVA-OpenData` publication: GitHub owner and public repository, public **contact e-mail** for `README.md`, first release (37 assets, 927 MiB), `ROVA_OPEN_DATA_URL` in production (`OPEN_DATA_EXPORT_PREVIEW.md` § 9) | Both (B-31) | **Open.** Option A decided; nothing published |
| Whether Kiro usage credits are tracked in this policy | — | **Open (flag).** Currently outside the policy |
| Any paid service, any new external service, any permanent compute | Both | Always required |
| BestTime use within the free credits; Sprint 2 testing allowance 100 forecast + 100 query credits (founder follow-up 2026-12-25; supersedes the brief's initial 1,000 + 1,000) | Sprint 2 | **Approved** (founder, Sprint 2 brief 2026-12-25). Used: 71 forecast + 1 query (provider balance) |
| BestTime Quiet Nearby enrichment: at most 12 credits per uncached request (origin + 3 alternatives), cached data first, within the global limits | Sprint 2+ | **Approved** (founder 2026-12-26). A ceiling, not a target |
| Any BestTime paid plan (Basic / Pro Usage / Pro Venues), coupon redemption, or raising the ROVA credit limits (`ROVA_BESTTIME_*_LIMIT`) above the Sprint 2 allowance | Launch | **Open.** Not done. Since Batch 3 the limits have no default: paid calls stay disabled until they are configured (`besttime/README.md` § 6) |
| Catalogue dump storage (`docs/backend/DATABASE_RESTORE.md`) | Both | **Approved 2026-12-26 and done:** release asset in the private repository `TirthC27/ROVA-DEV-DATA`, $0. The dump holds OSM catalogue data only and is the canonical venue-id baseline. The first dump (`85c30d63…`) was lost with its sandbox before upload. The founder approved a rebuild with the existing pipeline on free Geofabrik data, with no BestTime credits and no paid infrastructure. The rebuilt `rova_catalogue_2026-12-26.dump` (sha256 `6b9c2fa9…`) was uploaded with a temporary fine-grained write token `ROVA_DEVDATA_GITHUB_TOKEN` (Contents read/write, this repository only), verified and published. **Follow-up (founder):** revoke the write token, and use a read-only token for restores |
| BestTime written clarification (live entitlement, costs, caching, retention, attribution, internal analysis): draft `docs/backend/besttime/BESTTIME_CLARIFICATION_EMAIL.md` | Launch | **Open.** Draft ready, not sent |
| Any other paid crowd provider | — | Not requested |

Not an infrastructure item, listed for completeness: the **legal review of ODbL compliance** (OSM_LICENSING.md
open item 2) and the DPDP advice on cross-border storage. Both are founder decisions outside this policy; they
gate the live launch and the `ROVA-OpenData` publication but cost nothing in infrastructure.

---

## 12. Infrastructure decision history

| Date | Decision | By | Framework entry |
|---|---|---|---|
| 2026-12-17 | Self-hosted Protomaps/PMTiles basemaps to be evaluated (B-10); OSM, Wikidata and Commons approved as data sources | Founder | — |
| 2026-12-24 | Sprint 1 ran entirely in the existing sandbox; nothing provisioned or purchased (SPRINT1_REPORT.md § 4) | Founder instruction | — |
| 2026-12-25 | **Two deployment strategies, one codebase.** Plan A (AWS credits: EventBridge Scheduler + temporary EC2) or Plan B (minimum cost). Only the sandbox is approved; no expenses. Cost policy and decision framework mandatory (ADR-B029) | Founder | Plan A adapter: (1) B-32 refresh host; (2) existing host not chosen yet; (3) developer machine, worker host; (4) § 5; (5) ≈ $0.7–2.8/month absorbed by credits; (6) same in cash; (7) low: plain EC2 + shell, no IaC; (8) the same `venue_refresh.sh` runs under systemd (Plan B); (9) IMDSv2, no SSH, least-privilege roles, 6 h limit, self-termination |
| 2026-12-25 | **AWS Activate credits are not assumed.** Plan A (credits: EventBridge Scheduler + temporary EC2) and Plan B (minimum cost) are both maintained | Founder | — |
| 2026-12-25 | **Initial region preference: AWS Mumbai `ap-south-1`.** A preference, not an approval to create resources | Founder | — |
| 2026-12-25 | **Server size is determined from actual measurements.** Result (§ 13.3): Plan A refresh instance `m7g.large` + 60 GB gp3 confirmed (templates unchanged); Plan B all-in-one 2 vCPU / 16 GiB recommended, 8 GiB minimum with constraints. Plan A refresh estimate revised from $0.7–2.8 to $0.6–1.1/month (Mumbai) | Founder (rule); sizing by Sprint 1 measurements | Refresh host entry above still applies |
| 2026-12-25 | **No paid infrastructure without founder approval; production hosting is not operational** (no authorized host configured or tested) | Founder | — |
| 2026-12-25 | **Kiro sandbox approved for ingestion and scheduler validation at no cost.** Used for B-33 (10 extracts, 35.93 GB downloaded) and the scheduler validation (16 wrapper invocations, recovery, lock test) | Founder | (1) validate the refresh before choosing a host; (2) yes, existing; (3)–(6) $0; (7) none; (8) same scripts run on any host; (9) development database only, live database untouched |
| 2026-12-25 | **B-31 Option A:** publish the OSM-derived venue database under the ODbL in a separate public GitHub repository `ROVA-OpenData`; main repository and private data stay private. Export prepared and validated locally; publication awaits approval (§ 11) | Founder | GitHub Releases: (1) ODbL share-alike offer (B-31); (2) the private repository cannot host public data; (3) self-hosted download server or object storage (R2 egress free but needs an account); (4) assets < 2 GiB, ≤ 1,000 per release, no size or bandwidth limit stated (§ 5); (5)–(6) $0; (7) none: plain gzip GeoJSON Lines files and a manifest, movable to any host; (8) re-upload the same assets elsewhere in hours; (9) public data only, private-data checks in the validator, no ROVA user data |
| 2026-12-25 | **Cloudflare R2 preferred for object storage, subject to cost and compatibility validation.** Validation done the same day (`R2_STORAGE_EVALUATION.md`): compatible with the existing presigner, F1–F4 fixed, $0/month for maps up to 100,000 MAU. Status: **validated technically, pending the Cloudflare account and checkout** (§ 11) | Founder (preference); evaluation by Sprint 1 | (1) B-07/B-10 map package delivery; (2) local storage on the API host works but serves every byte from the host; (3) MinIO/self-hosted, S3; (4) § 5; (5)–(6) $0 up to 100,000 MAU; S3 ap-south-1 ≈ $32–419/month at 10,000–100,000 MAU; (7) low: standard SigV4 presigned GET; leaving changes five environment variables plus a copy of `maps/**`; (8) `ROVA_STORAGE_BACKEND=local` rollback or S3 in hours; (9) private bucket, read-only bucket-scoped API token, no India jurisdiction, latency from India unmeasured |
| 2026-12-26 | **Catalogue backup** in a separate private repository `TirthC27/ROVA-DEV-DATA` (release asset, never in git history, $0) adopted as the canonical venue database baseline. **Quiet Nearby BestTime cap** ≤ 12 credits per uncached request approved as a ceiling. No subscription, no Sprint 3 | Founder | — |
| 2026-12-26 | **Catalogue baseline rebuild** approved after the first dump was lost with its sandbox. Constraints: the existing pipeline and current rules, all 14 countries, local extracts reused where available, no BestTime credits, no paid infrastructure, upload and verification in the same session. Result: `rova_catalogue_2026-12-26.dump` published in `ROVA-DEV-DATA`, $0 (§ 16.2 item 9) | Founder | (1) the canonical id baseline must exist off the sandbox; (2) existing sandbox and GitHub; (3) none (the lost file could not be recovered); (4)–(6) $0: 40.2 GB of free Geofabrik downloads, about 3 h of sandbox time; (7) none; (8) the same scripts run on any host; (9) private repository, OSM-only data, token never printed or committed |
| 2026-12-25 | **BestTime adopted** as the external crowd provider within the free credits (10,000 forecast + 10,000 query). Sprint 2 testing allowance: 10 + 10 for the smoke test, 100 + 100 for all validation. No subscription, no coupon redemption, no paid infrastructure. PostgreSQL for the credit ledger and shared cache; Redis optional | Founder (Sprint 2 brief) | — |
| 2026-12-25 | **No production database backups on R2** until the privacy (DPDP) and storage-location requirements are reviewed. R2 stays the preferred object storage, subject to compatibility, cost and security validation on a real bucket. Plan A and Plan B both stay maintained; Activate approval is not assumed; no paid production infrastructure without authorization (reconfirmed) | Founder | — |
| 2026-12-26 | **Sprint 3: automatic venue presence on the existing stack.** No new service, database, provider or paid location API. Plan A and Plan B stay on one codebase. Presence uses the existing PostgreSQL/PostGIS, API and crowd purge. Associated boundaries stay off | Founder (SPEC_V2 and the Stage B directive) | (1) background release waits for B-36 and B-38; (2) host not chosen (B-07); (3) none needed; (4) none; (5)–(6) $0 added (§ 14.2); (7) low: one presence table, one event table and two routes, removable by migration; (8) `PRESENCE_PUBLIC_ENABLED=false`, `LEGACY_COORDINATE_OBSERVATIONS_ENABLED=false`, rollback by config; (9) on-device geofences, no coordinates uploaded, one current row per account |
| 2026-12-25 | **New CI workflow `docker-timezones.yml`** (image tz database check, push/dispatch only) and **timezone-boundary-builder `2026f` data** adopted (ADR-B025) | Sprint 1 (no cost, existing GitHub account) | (1) `open_now` correctness depends on the image's tzdb 2026f; (2) yes, existing GitHub Actions; (3) run locally only; (4) included compute § 5; (5)–(6) 3 min per run, 6 billed minutes in Sprint 1 ⇒ $0 on GitHub Free; data free; (7) none; (8) the same checks run on any Docker host; (9) public data, no secrets in the workflow |
| 2026-12-25 | **BestTime integration (Sprint 2), free offered credits only.** No paid plan, no coupon redemption; requests only on explicit user demand, under hard credit limits | Founder | (1) third-party typical-week and live busyness for venues without ROVA contributor data; (2) no: ROVA has no crowd source at launch; (3) none with comparable global coverage; (4) offered 10,000 forecast + 10,000 query credits, balance unverified; pricing page: "test all features for free"; (5)–(6) $0 within the offered credits; Pro Usage $99/month + tiered credits if ever subscribed (projections in Sprint 2 report); (7) medium: BestTime venue ids and response schema; ROVA venue ids stay authoritative, adapter isolated in one module; (8) disable with one setting, cached data expires, ROVA contributor engine unaffected; (9) private key server-side only, never logged or returned; terms forbid redistribution, so data stays out of OpenData; failures degrade to `unavailable` |

---

## 13. Verified price list (sources, fetch status, expected workload)

### 13.1 Measured workload (Sprint 1, Kiro sandbox)

Environment: Kiro Cloud sandbox, 8 vCPU (Intel Xeon Platinum 8488C, 4 cores × 2 threads), 31 GB RAM, local
loop-device disk, shared with other workloads (load average up to 7 during B-33). **Not production hardware.**
Each extract was measured once in B-33 (2026-12-25), so the figures are single samples, not ranges over
repeated runs.

**Per extract, B-33 refresh (rules v1 → v3, update mode, one extract per wrapper invocation).** Source:
`docs/backend/venues/b33_refresh_measurements.json` (`extracts`). CPU = importer process (Python + osmium)
user + system seconds; PostgreSQL server CPU is **not** included. Processing = wall time after the download.

| Extract (run) | Download GB | Download s (MB/s) | Processing s | Importer CPU s | CPU ÷ processing | Peak RSS GB | Peak temp disk GB | Staging GB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| gcc-states (90) | 0.26 | 21.2 (12.2) | 81.3 | 113.6 | 1.40 | 2.48 | 0.27 | 0.22 |
| philippines (91) | 0.62 | 33.5 (18.4) | 109.1 | 240.2 | 2.20 | 2.51 | 0.64 | 0.42 |
| australia (92) | 0.98 | 46.5 (21.2) | 377.7 | 435.1 | 1.15 | 2.69 | 1.06 | 2.18 |
| netherlands (93) | 1.42 | 63.8 (22.2) | 287.6 | 542.7 | 1.89 | 2.35 | 1.45 | 0.62 |
| spain (94) | 1.52 | 80.5 (18.8) | 351.9 | 560.1 | 1.59 | 2.62 | 1.57 | 2.00 |
| italy (95) | 2.27 | 97.1 (23.3) | 413.2 | 786.5 | 1.90 | 2.53 | 2.33 | 2.40 |
| germany (96) | 4.91 | 198.5 (24.7) | 925.8 | 1,707.8 | 1.84 | 2.75 | 5.04 | 3.85 |
| france (97 → 130)¹ | 5.14 | 352 (14.6) | 1,175.1 | 49.2 (incomplete) | — | 0.92 (incomplete) | 5.29 | 4.34 |
| canada (131) | 6.47 | 390.3 (16.6) | 1,167.5 | 2,109.6 | 1.81 | 3.22 | 6.68 | 3.35 |
| us (132 → 133 → 134)² | 12.35 | 725.0 (17.0) | 2,851.3 | 4,570.8 | 1.60 | **3.53** | **12.72** | **8.63** |
| **Total, 10 extracts** | **35.93** | | | **≥ 3.09 CPU-hours** | | **3.53** | **12.72** | **8.63** |

¹ France run 97 was killed after download (352 s) and the filter passes (551 s); run 130 reused the download and
the filter checkpoints and finished the remaining phases in 525 s with 49.2 CPU s. The filter CPU was never
recorded. Clean-run estimate ≈ 1,430 s wall. ² US: run 132 downloaded (725 s) and was killed; run 133 ran the
four filter passes (1,552 s wall, 4,360 CPU s, peak RSS 3.53 GB) and was cancelled; run 134 reused the
checkpoints and ran staging, validation, upsert and enrichment (1,299 s wall, 211 CPU s). The download CPU is not
recorded, so the US CPU total is a lower bound. Wall time of all 16 wrapper invocations, including the killed
runs: 2.84 h.

| Measure | Value | Source |
|---|---|---|
| US phases (the sizing case) | Download 725 s · filter passes 1,552 s at **2.81 cores average** (4,360 CPU s) · database phases 1,299 s at 0.16 cores (211 CPU s; the work runs in PostgreSQL) · total ≈ 3,576 s | `b33_refresh_measurements.json` runs 132–134 |
| Importer parallelism | 1.15–2.20 cores averaged over processing; up to 2.8 cores in the osmium filter passes; near 0 in the database phases | Same |
| Peak RSS (importer) | 2.35–3.53 GB; 3.53 GB in the US filter passes (earlier Sprint 1 runs: 2.4–2.7 GB; India dry runs 3.19 GB) | Same; COVERAGE_REPORT.md runs table |
| Full refresh, all 13 extracts (14 countries) | ≈ 2.95 h wall on this host (B-33 clean-run sum 2.68 h + United Kingdom 505 s + India 376 s + Malaysia/Singapore/Brunei 85 s) and 40.2 GB download | B-33 + runs 87–89 |
| Refresh cadence | India every 7 days (4.35×/month), others every 14 days (2.17×/month) ⇒ **≈ 91 GB/month inbound, ≈ 6.6 compute-hours/month** on this host (estimate from the measured per-extract times) | ADR-B023 |
| Importer disk pre-check (US) | 12.35 GB × 1.25 + 2 GiB ≈ 17.6 GB free required | `pipeline.py` (`DISK_FACTOR`, `DISK_MARGIN`) |
| Database size | 3.06 GB freshly restored (1,199,680 venues); 4.79 GB in the live development database after B-33 rewrote every venue (bloat); 3.78 GB before B-33. `destinations` 3.55 GB (heap 1.82, TOAST 1.10, indexes 0.63), `places` 0.80 GB, 3,181 bytes per venue incl. indexes and refs | `reproducibility_measurements.json`, `coverage_report.json` `storage` |
| Compressed backup and restore | `pg_dump -Fc -Z 6` 1.80 GB in 169 s; restore 139 s; peak free disk for dump + restored copy 4.85 GB | `reproducibility_measurements.json` `final_catalogue_run` |
| Timezone polygons | 143 MB (`timezone_areas`, 71,538 parts) | ADR-B025 |
| Query latency, idle | Nearby 10 km P95 7.6 ms in the database; `GET /destinations` r=25 km P95 28.9 ms in-process API; 0 errors | `final_verification.json` `benchmark_steady_state` |
| Query latency during a refresh write phase | US (run 134, after mitigation): nearby 10 km P95 **90.9 ms** (7.2 ms idle right after), API r=25 km P95 45.8 ms (29.0 ms idle); Germany before mitigation 42.7 ms; maximum P95 168.5 ms (Canada). 0 errors in every measurement. Importer and API both wait on `IO/DataFileRead`: they compete for disk reads on the same host. Batch size, pause and commit mode made no measurable difference in a controlled A/B test | `scheduler_validation.json` `interference`, `b33_refresh_measurements.json` `interference` |
| Scheduler validation | 16 wrapper invocations: 10 ok, 2 killed (no summary), 1 interrupted, 2 `nothing_due` (1 s), 1 `already_running` (lock test); three interrupted runs recovered automatically and reused downloads and checkpoints | `scheduler_validation.json` |
| Open data export | Full export 496 s, 180 MiB RSS; 37 release assets, 927 MiB; validation 116 s | `final_verification.json` `open_data_export` |
| GitHub Actions since 2026-12-24 | 6 runs (5 `backend`, 1 `docker-timezones`), all on 2026-12-25; 948 s job time = **15.8 min**, **19 min** if each job is rounded up to a whole minute. December 2026 (29 runs since 2026-12-17): 58 min rounded. The `…/runs/{id}/timing` endpoint returned `billable.UBUNTU.total_ms = 0` for every run; GitHub documents that endpoint as "closing down", so job start/end times were used. At $0.006/min: $0.09–0.11 of included compute ⇒ **$0, within the free quota if the account is on GitHub Free (2,000 min/month)** | `gh api repos/TirthC27/ROVA/actions/runs` and `…/jobs` (read 2026-12-25); https://docs.github.com/en/rest/actions/workflow-runs (fetched 2026-12-25) |

**Sprint 3 measured workload (sandbox, 2026-12-26, not production hardware).** Source: the Sprint 3 measurement run
(`docs/backend/geofencing/TEST_AND_MEASUREMENT.md` §4 and §5). Figures are measured unless marked. The `GET /geofences`
rows are from before the closure optimisation; current sizes and latencies are in `TEST_AND_MEASUREMENT.md` §4 and § 14.3.

| Item | Measured value |
|---|---|
| Presence request body / accepted response body | 240 bytes / 174 bytes |
| `GET /geofences`, Goa reference cell `g1:1055:2537` (25 venues) | 25,988 bytes (gzip 7,273); 200 P50 12.4 ms |
| `GET /geofences`, Mumbai reference cells `g1:1089:2528` (100 venues) and `g1:1091:2528` (149 venues) | 65,103 and 95,531 bytes; SQL P50 10.3 ms and 242 ms |
| Densest cell `g1:1388:1823` (933 venues) | 1,028,403 bytes uncompressed (gzip 252,143); 200 P50/P95/P99 411/510/514 ms; 10 concurrent clients P50 1.44 s, API 0.61 cores and 165 MiB, PostgreSQL 3.8 cores average |
| Stored row with indexes, measured at 100,000 rows | `venue_presence` about 213 bytes per row; `presence_events` about 295 bytes per row |
| API capacity, one worker, presence submissions | About 200 per second closed loop. 10 per second paced: P95 18.7 ms |
| API and PostgreSQL CPU and memory, presence load | API 0.97–1.12 cores and 142–159 MiB. PostgreSQL 0.0–0.91 cores (lower bound) and 273–318 MiB |
| Consent withdrawal, 100 accounts | All 200, P95 58 ms. Deletion P95 139 ms. Rows removed exactly |
| Expired rows | 100,000 expired rows purged in 79 ms |
| BestTime credits | 0. No BestTime request was made |
| Infrastructure provisioned | None. Spend $0 |

These are sandbox numbers from a shared 8-vCPU host. They are not measurements of the target host (B-07).

### 13.2 Prices

"Verified" means read on 2026-12-25 from the official page or from the official machine-readable feed behind
it. AWS pricing pages render prices by script, so EC2, EBS, S3 and CloudWatch figures were read from AWS's
public price feeds (`https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/…`; EC2/EBS publication
2026-12-24, S3 2026-12-14, CloudWatch 2026-12-17). The price-list bulk API
(`pricing.us-east-1.amazonaws.com/…/region_index.json`) was not readable by the fetch tool (binary content type),
and its regional files are multi-GB, so it was not used. Re-check on the pricing page before purchase.

| Service | Price (region) | Official source | Fetch status | Expected ROVA workload |
|---|---|---|---|---|
| EC2 On-Demand Linux, 8 GiB types (vCPU) | `m7g.large` (2) $0.0816/h us-east-1, $0.0583/h ap-south-1 · `c7g.xlarge` (4) $0.1450 / $0.0982 · `t3.large` (2) $0.0832 / $0.0896 · `t4g.large` (2) $0.0672 / $0.0448 · `t3a.large` (2) $0.0752 / $0.0493 · `m6g.large` (2) $0.0770 / $0.0506 · `m8g.large` (2) $0.08976 / $0.06416 · `m7i.large` (2) $0.1008 / $0.10605 · `m7i-flex.large` (2) $0.09576 / $0.10075 · `c6g.xlarge` (4) $0.1360 / $0.0852 · `c7i.xlarge` (4) $0.1785 / $0.1785 · `c8g.xlarge` (4) $0.15952 / $0.10796 | https://aws.amazon.com/ec2/pricing/on-demand/ (page: no prices in fetched text); feed `…/ec2/USD/current/ec2-ondemand-without-sec-sel/{US East (N. Virginia), Asia Pacific (Mumbai)}/Linux/index.json` | Verified (feed) 2026-12-25 | 9–16 instance-hours/month (Plan A refresh, § 13.3) |
| EC2 On-Demand Linux, sizing rows added at sprint end (vCPU / memory) | `m7g.medium` (1 / 4 GiB) $0.0408 us-east-1, $0.0292 ap-south-1 · `c7g.large` (2 / 4 GiB) $0.0725 / $0.0491 · `r7g.large` (2 / 16 GiB) $0.1071 / $0.0751 · `r6g.large` (2 / 16 GiB) $0.1008 / $0.0650 · `r8g.large` (2 / 16 GiB) $0.11782 / $0.08258 · `m7g.xlarge` (4 / 16 GiB) $0.1632 / $0.1166 · `m6g.xlarge` (4 / 16 GiB) $0.1540 / $0.1012 · `m8g.xlarge` (4 / 16 GiB) $0.17952 / $0.12832 · `t4g.xlarge` (4 / 16 GiB, burstable) $0.1344 / $0.0896. Re-read the same feed: `m7g.large` and `c7g.xlarge` unchanged | Same feed (publication 2026-12-24T17:23:08Z) | Verified (feed) 2026-12-25 | Plan B all-in-one host candidates (§ 13.3) |
| BestTime.app API plans | Basic Usage $29/month minimum, $0.04/credit, no live · Pro Usage $99/month + $0.009/credit (first 10,000), $0.006 (10,000-100,000), $0.001 (> 100,000), live 1 credit/call · Pro Venues $96/month for 50 unique venues/month (unlimited forecast/query/live for them; Filter 100,000 results, Search 50) · credits: forecast by name+address 2, by venue id 1 (pricing page; docs table says 2), live 1, query 1, unsuccessful forecast 1 · student/non-profit: "contact us" (no published discount) | https://besttime.app/subscription/pricing , https://documentation.besttime.app/ | Verified 2026-12-25 | BestTime cost model (§ 14.1) |
| EC2 billing granularity | Per second, 60 s minimum (also for EBS) | https://aws.amazon.com/ec2/pricing/ | Verified 2026-12-25 | Short refresh runs |
| T-family Unlimited surplus | $0.05 per vCPU-hour (t3, us-east-1 example); T3 at 100 % ≈ 1.5× M5 | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-performance-instances-unlimited-mode-concepts.html | Partly verified (rate table on the On-Demand page not readable) | Avoided by using non-burstable types |
| EC2 Spot | Savings vs On-Demand / interruption band. us-east-1: `m7g.large` 58 % / >20 %; `c7g.xlarge` 62 % / 5–10 %; `t3.large` 53 % / <5 %; `t4g.large` 58 % / 15–20 %. ap-south-1: `m7g.large` 45 % / 15–20 %; `c7g.xlarge` 44 % / 15–20 %; `m8g.large` 49 % / <5 %; `m7i.large` 61 % / <5 %; `t3.large` 56 % / 5–10 % | https://aws.amazon.com/ec2/spot/instance-advisor/ (data `https://spot-bid-advisor.s3.amazonaws.com/spot-advisor-data.json`) | Verified 2026-12-25. Absolute Spot prices **not verified** (https://aws.amazon.com/ec2/spot/pricing/ loads prices from a script feed that could not be fetched) | Not used yet |
| EBS gp3 | $0.08/GB-month us-east-1, $0.0912 ap-south-1; 3,000 IOPS and 125 MB/s included; extra IOPS $0.005 / $0.0057 per IOPS-month; snapshots $0.05/GB-month | https://aws.amazon.com/ebs/pricing/; feed `…/ec2/USD/current/ebs.json` | Verified 2026-12-25 | 60 GB for 10–30 h/month ≈ $0.07–0.22 |
| Public IPv4 address | $0.005/h, in use or idle, all commercial regions | https://aws.amazon.com/vpc/pricing/ | Verified 2026-12-25 | One per running refresh instance |
| NAT gateway | $0.045/h + $0.045/GB processed (US East Ohio example) | https://aws.amazon.com/vpc/pricing/ | Verified 2026-12-25 (Ohio example only) | **Avoided** |
| Data transfer | Inbound from the internet free; first 100 GB/month outbound to the internet free (aggregated across services and regions); beyond that, $0.09/GB in a US East (Ohio) example. **ap-south-1 to the internet: $0.1093/GB** for the first 10 TB beyond the free 100 GB, $0.085 next 40 TB, $0.082 next 100 TB, $0.080 above 150 TB (`APS3-DataTransfer-Out-Bytes`) | https://aws.amazon.com/s3/pricing/ and https://aws.amazon.com/vpc/pricing/; AWS Price List API https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AWSDataTransfer/current/ap-south-1/index.json (publication 2026-12-16; read for `R2_STORAGE_EVALUATION.md`) | Verified 2026-12-25 (ap-south-1 internet egress); EC2-specific page section not readable | ≈ 91 GB/month inbound; outbound small; S3 map egress at 10,000+ MAU (§ 14) |
| EventBridge Scheduler | 14 M invocations/month free, then $1.00 per million | https://aws.amazon.com/eventbridge/pricing/ | Verified 2026-12-25 | ≈ 62 invocations/month |
| CloudWatch Logs and alarms | Ingestion $0.50/GB (us-east-1), $0.67/GB (ap-south-1); storage $0.03/GB-month; standard alarm $0.10 per alarm metric-month; free tier § 5 | https://aws.amazon.com/cloudwatch/pricing/; feed `…/cloudwatch/USD/current/cloudwatch.json` | Verified 2026-12-25 | < 10 MB/month, 1–2 alarms ⇒ $0 |
| SSM Parameter Store | Standard tier: no additional charge | https://docs.aws.amazon.com/systems-manager/latest/userguide/parameter-store-advanced-parameters.html | Verified 2026-12-25 (https://aws.amazon.com/systems-manager/pricing/ not readable) | 3–5 parameters |
| Secrets Manager | $0.40 per secret-month (from the pricing example); API call rate not in the fetched text | https://aws.amazon.com/secrets-manager/pricing/ | Partly verified | Not used (Parameter Store instead) |
| S3 Standard | $0.023/GB-month (first 50 TB) us-east-1, $0.025 ap-south-1; PUT/COPY/POST/LIST $0.005 per 1,000; GET $0.0004 per 1,000 | https://aws.amazon.com/s3/pricing/; feed `…/s3/USD/current/s3.json` | Verified 2026-12-25 | Optional backend artifact (< 50 MB); map packages if S3 is chosen |
| RDS for PostgreSQL | Instance-hour prices **not verified (fetch failed on 2026-12-25)**: the page renders prices by script and the official feed exceeds the 10 MB fetch limit. Fetched facts: per-second billing with a 10-minute minimum; T4g/T3 CPU credits $0.075 per vCPU-hour; stopped instances still pay for storage | https://aws.amazon.com/rds/postgresql/pricing/ | **Not verified** (prices) | Only if B-07 picks RDS |
| Lightsail (Linux, with public IPv4) | $5 (0.5 GB, 2 vCPU, 20 GB, 1 TB) · $7 (1 GB, 40 GB, 2 TB) · $12 (2 GB, 60 GB, 3 TB) · $24 (4 GB, 2 vCPU, 80 GB, 4 TB) · $44 (8 GB, 2 vCPU, 160 GB, 5 TB) · $84 (16 GB, 4 vCPU, 320 GB, 6 TB). IPv6-only bundles: $3.50 … $40 (8 GB) … $80 (16 GB). Mumbai bundles include half the transfer allowance | https://aws.amazon.com/lightsail/pricing/ | Verified 2026-12-25 (per-region price differences not shown on the page; re-verify for Mumbai) | Plan B production host candidate |
| AWS Free Tier | § 5 | https://aws.amazon.com/free/, https://aws.amazon.com/free/free-tier-faqs/ | Verified 2026-12-25 | — |
| AWS Activate | Founders (self-funded): up to $5,000, starting with $1,000. Portfolio (pre-Series B, Org ID from an Activate Provider): up to $200,000. AI startups (invite only): $200,000+. Decision in about 7–10 business days. Portfolio applicants must apply within 12 months of their latest funding. Government entities are ineligible | https://aws.amazon.com/startups/credits, https://aws.amazon.com/aws-startups/learn/everything-you-need-to-know-about-aws-activate-credits/, https://aws.amazon.com/activate/terms/ | Verified 2026-12-25 | Plan A precondition |
| Cloudflare R2 | Standard $0.0185/GB-month (new subscriptions from 2027-01-01; $0.015 before; existing subscriptions move on 2027-03-15); Infrequent Access $0.01; Class A $4.50/M; Class B $0.36/M; egress free; `GetObject`/`HeadObject` are Class B, `PutObject`/multipart/`ListObjects` Class A, `DeleteObject` free; free tier § 5 | https://developers.cloudflare.com/r2/pricing/ (page modified 2026-12-15) | Verified 2026-12-25 | Map packages (B-10): $0/month up to 100,000 MAU (§ 14) |
| Cloudflare R2 conditions | Subscription checkout required before tokens; presigned URLs 1 s–7 days, only on `*.r2.cloudflarestorage.com` (not custom domains); jurisdictions `eu`/`fedramp`/`us` only; payment method at $0 **not on an official page** (community answers) | https://developers.cloudflare.com/r2/api/s3/tokens/, https://developers.cloudflare.com/r2/api/s3/presigned-urls/, https://developers.cloudflare.com/r2/reference/data-location/, https://developers.cloudflare.com/r2/get-started/, https://community.cloudflare.com/t/r2-free-tier-is-a-payment-method-required-on-the-free-plan/987997 | Verified 2026-12-25 (official pages); payment method: community only | Founder approval items (§ 11) |
| GitHub Actions | Linux 2-core x64 $0.006/min, arm64 $0.005/min, 1-core $0.002/min; included compute $12 (Free) / $18 (Pro, Team) per month; private `ubuntu-latest`: 2 vCPU, 8 GB RAM, 14 GB SSD; 6 h per job; the run-usage (`timing`) REST endpoint is closing down | https://docs.github.com/en/billing/managing-billing-for-your-products/managing-billing-for-github-actions/about-billing-for-github-actions (re-fetched 2026-12-25), https://docs.github.com/en/actions/reference/runners/github-hosted-runners, https://docs.github.com/en/actions/reference/limits, https://docs.github.com/en/rest/actions/workflow-runs | Verified 2026-12-25 | CI only: 15.8–19 min since 2026-12-24 (§ 13.1) |
| GitHub large files / Releases | § 5 | https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github, https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases | Verified 2026-12-25 | `ROVA-OpenData` |
| Geofabrik | Free; extracts normally updated daily (around 21:00 CET) | https://download.geofabrik.de/, https://download.geofabrik.de/technical.html | Verified 2026-12-25 | ≈ 90 GB/month |
| Firebase Cloud Messaging | No-cost | https://firebase.google.com/pricing | Verified 2026-12-25 | Push |
| Google Play service fee (reference only) | Markets with the new structure: auto-renewing subscriptions 10 % + 5 % billing fee (first $1 M), other transactions 20 % + 5 % (new installs). Remaining markets until rollout: subscriptions 15 %; other transactions 15 % up to $1 M per year, then 30 %. India alternative billing: 4 % lower. Whether India already has the new structure: **not verified** | https://support.google.com/googleplay/android-developer/answer/112622 | Verified 2026-12-25 | Revenue share, not infrastructure |
| BestTime (reference only, not adopted) | **Not verified (fetch failed on 2026-12-25)**: https://besttime.app/pricing returned HTTP 404; https://besttime.app/ renders by script | https://besttime.app/pricing | Not verified | None |
| Oracle Cloud Free Tier | § 5 | https://www.oracle.com/cloud/free/ | Verified 2026-12-25 (A1 quotas not verified) | None |
| timezone-boundary-builder | Free public release download; data under ODbL 1.0; release `2026f` `timezones.geojson.zip` 52,008,272 bytes | https://github.com/evansiroky/timezone-boundary-builder (releases) | Downloaded 2026-12-25 in CI run 51778480986 (sha256 in `venues/README.md`) | Once per tz release |
| PyPI `osmium` 4.4.0 | `cp312-cp312-manylinux_2_26_aarch64.manylinux_2_28_aarch64` and `x86_64` wheels published 2026-12-10 | https://pypi.org/project/osmium/#files | Verified 2026-12-25 | Graviton refresh instances |

### 13.3 Server sizing from measurements

Founder rule (2026-12-25): sizes come from measurements, not from guesses. Inputs are the § 13.1 figures from the
8-vCPU sandbox. Nothing was measured on a 2-vCPU or arm64 host, so every run time below is an **estimate** with a
stated range. Prices: § 13.2, Mumbai On-Demand, 730 h/month.

#### A. Refresh-only temporary instance (Plan A; Plan B option 3)

| Resource | Measured | Derivation | Size |
|---|---|---|---|
| Memory | Importer peak RSS 3.53 GB (US filter passes) | + OS, uv, SSM and log agents ≈ 0.5–0.8 GB (estimate) ⇒ ≈ 4.3 GB. The § 9 trigger is 75 % of RAM | **8 GiB**: the importer uses 41 %. 4 GiB (`m7g.medium`, `c7g.large`) rejected: 82 % |
| CPU | US: 4,571 importer CPU s over 2,851 s of processing = **1.6 cores** average; 2.81 cores in the filter passes; 0.16 cores in the database phases | The SQL phases (validation, admin attribution, dedup, upsert, enrichment) run on the **database host**, not on this instance. The importer cannot use much more than 3 cores | **2 vCPU**, non-burstable (the filter passes keep the CPU busy) |
| Disk | Peak temporary disk 12.72 GB; importer pre-check 17.6 GB free | + Amazon Linux 2023 ≈ 2 GB, uv cache and venv ≈ 1–2 GB (estimate) ⇒ ≈ 21 GB minimum. 40 GB would give 1.9× | **60 GB gp3** (kept): room for extract growth; 20 GB more than 40 GB costs $0.0025/h, ≈ $0.04/month at 16 h |
| Network | 12.35 GB per US download; ≈ 91 GB/month inbound | Inbound transfer is free; public IPv4, no NAT gateway (§ 2.3) | — |

**Recommendation: `m7g.large`** (Graviton3, 2 vCPU, 8 GiB; arm64 compatibility verified, § 2.1) with 60 GB gp3 in
`ap-south-1`: **$0.0708 per instance-hour all-in.** It is the smallest type that fits with margin, and it is
already the template default, so `deploy/aws/launch-template.json` is unchanged.

**US run time on `m7g.large` (estimate):**

| Phase | Measured on the sandbox | Assumption for `m7g.large` | Estimate |
|---|---:|---|---:|
| Download | 725 s (17.0 MB/s) | Geofabrik → Mumbai throughput is not measured: 0.7–2× the sandbox time | 500–1,450 s |
| Filter passes (osmium) | 1,552 s; 4,360 CPU s | CPU-bound. 2 vCPU instead of 2.81 cores in use. A Graviton3 vCPU is a physical core; a sandbox vCPU is a hyperthread on a shared host. Per-vCPU speed 0.8–1.2× ⇒ 4,360 ÷ 2 ÷ (0.8–1.2) | 1,800–2,900 s |
| Database phases | 1,299 s; 211 importer CPU s | Set by the database host, not by the refresh instance | 1,000–2,000 s |
| **Total** | **3,576 s (1.0 h)** | | **3,300–6,350 s ≈ 1.0–1.8 h** |

Uncertainty: single samples on a shared host; osmium's thread scaling on 2 cores, Graviton per-core speed, the
download path and the production database host are all unmeasured. Margin: even 1.8 h leaves 2.2 h to the § 9
4-hour trigger and 4.2 h to the 6-hour timeout.

**Backlog after a full refresh.** All 13 extracts last succeeded on 2026-12-25, so the 12 non-India extracts fall
due on the same day. One unrestricted invocation would run them all: ≈ 2.8 h on the sandbox, ≈ 2.8–5.1 h on
`m7g.large` (estimate), which can cross the 4-hour trigger. Set `refresh-args` to `--max-extracts 3` (SSM
parameter, no template change; the same option works in the systemd unit) so the backlog spreads over four
nights. Due extracts run smallest first, so the last night runs France, Canada and the US: ≈ 1.8 h on the
sandbox, ≈ 1.8–3.3 h on `m7g.large` (estimate). The stagger then persists, because each extract falls due 14
days after its own last success.

#### B. Plan A production API + database host (refresh on the temporary instance)

The importer's memory and its 17.6 GB of working disk stay on the temporary instance. The database host only
needs the database phases: ≈ 10 GB free for staging (9.54 GB maximum measured) and CPU and I/O headroom at
03:00 IST. Memory: the hot set for nearby queries is ≈ 2.2 GB (`destinations` heap 1.82 GB + location GiST 0.23 GB
+ name trigram 0.18 GB), plus `places` 0.80 GB and boundary TOAST 1.10 GB. Disk: database 3.1–4.8 GB + staging
9.5 GB + one local dump 1.8 GB + restore test 4.85 GB + OS ≈ 4 GB + WAL ⇒ ≈ 25–30 GB. **Size: 2 vCPU / 8 GiB
(`m7g.large`) with 80 GB gp3 ⇒ ≈ $53.51/month.**

#### C. Plan B single all-in-one host (API + PostgreSQL/PostGIS + Redis + refresh)

| Resource | Needs from the measurements | 8 GiB host | 16 GiB host |
|---|---|---|---|
| Memory during the US filter passes | Importer 3.53 GB + PostgreSQL `shared_buffers` 2 GB (sandbox: 2.5 GB) + API and Redis ≈ 0.75 GB (estimate) + OS 0.5 GB ≈ 6.8 GB | ≈ 1.8 GB left for page cache: **less than the 2.2 GB hot set**, so API queries read from disk | ≈ 8 GB of page cache with `shared_buffers` 4 GB: hot set, `places` and boundaries fit |
| Memory during the database phases | Importer 1.71 GB (run 134) + `shared_buffers` + `maintenance_work_mem` 1 GB + API + OS ≈ 6 GB (8 GiB host) or 8 GB (16 GiB host); 8.63 GB of staging writes pass through the page cache | ≈ 2.6 GB page cache, churned by the staging writes | ≈ 9 GB page cache |
| CPU | API at ≤ 1,000 MAU: 0.1–1.2 requests/s at peak (§ 14). US filter passes: 2.81 cores for 26 min on the sandbox, ≈ 30–48 min on 2 vCPU. The importer runs at niceness 10, so the API gets the CPU first | 2 vCPU enough | 2 vCPU enough; 4 vCPU only if the benchmark is CPU-bound |
| Disk | OS 4 GB + API image 0.49 GB + database 4.8 GB (3.06 GB after a restore) + staging 9.54 GB + importer working space 17.6 GB + local dump 1.8 GB + WAL ≈ 2–4 GB (not measured) ⇒ **≈ 40–45 GB at peak** | 80 GB minimum | 100 GB recommended |
| API latency during a refresh | Sandbox (31 GB RAM): nearby P95 90.9 ms during the US write phase (7.2 ms idle), maximum 168.5 ms (Canada), 0 errors. Target 200 ms. The cause was competition for disk reads | Unmeasured; expected worse than the sandbox because less of the hot set stays cached | Closer to the sandbox figures |

**Recommendation for Plan B: 2 vCPU / 16 GiB / 100 GB SSD**, for example EC2 `r7g.large` in `ap-south-1`:
$54.82 + gp3 100 GB $9.12 + IPv4 $3.65 = **≈ $67.59/month**. Reason: memory, not CPU, decides the size. The
measured interference came from disk reads, and 16 GiB keeps the importer peak, PostgreSQL and the whole hot set
in RAM during a refresh. The sandbox P95 (90.9 ms, 168.5 ms worst) is acceptable against the 200 ms target; run
the refresh at 03:00 IST, which is off-peak for India (it is 21:30 UTC, daytime in the Americas).

**Minimum with constraints: 2 vCPU / 8 GiB / 80 GB** (Lightsail $44 with 160 GB; or EC2 `m7g.large` + 100 GB gp3
≈ $55.33). Allowed at ≤ 1,000 MAU only if the on-host benchmark passes. Constraints: refresh at 03:00 IST only,
`--max-extracts 1` per night, `shared_buffers` ≤ 2 GB, the unit's `MemoryMax=6G` kept, no other batch job at the
same time. **4 vCPU / 16 GiB** (`m7g.xlarge` ≈ $97.89 all-in, Lightsail $84) only if the benchmark shows
CPU-bound latency, or from 10,000 MAU (§ 14).

#### D. Benchmarks on the real host before production

Record each in § 13.1 with the host type and date. Production stays "not operational" until they pass.

1. One US refresh through `venue_refresh.sh`: duration per phase (download, filter, database phases), peak RSS,
   peak disk and WAL volume, from the `venue_refresh` JSON line and the run's `stats`.
2. API P95 during the US filter passes and during the write phase, with the Sprint 1 300-point benchmark
   (`app.domains.discovery.venues.report.run_benchmark`), idle and under load. Pass: P95 < 200 ms, 0 errors.
3. Check the volume's I/O scheduler. The wrapper's `ionice -c3` and the unit's `IOSchedulingClass=idle` have no
   effect when the scheduler is `none`, the usual default on NVMe and EBS volumes.
4. Plan A only: one small extract and one US run from the launch template (`deploy/aws/README.md`, activation
   step 7), plus the boot-to-exit time of a no-op launch (assumed 5–10 min).
5. Download throughput from Geofabrik to the host's region.
6. Backup and restore on the host (Sprint 1: dump 1.80 GB in 169 s, restore 139 s).

---

## 14. Scaling estimates at 100 / 1,000 / 10,000 / 100,000 MAU

**Planning targets, not provisioning instructions.** Upgrade only on measured need (§ 9).

Assumptions (not measured): 25 % of MAU are active on a given day; 40 API requests per daily user; peak hour
traffic = 10× the daily average; about 10 MiB of offline map downloads per MAU per month (Goa packages are
3.7–13 MiB per region). The venue catalogue (3.06 GB restored, up to 4.8 GB with bloat) and the refresh workload
(§ 2.2) do not grow with MAU. User-generated data growth is not measured yet. Host sizes: § 13.3. Object storage:
R2 (preferred; $0 for maps at every row, `R2_STORAGE_EVALUATION.md` § 7); S3 `ap-south-1` egress is shown for
comparison. Open data on GitHub Releases: $0 at every row.

| MAU | API requests/s (avg / peak) | Topology (planning) | Map download egress/month (R2 / S3 ap-south-1) | Plan A gross/month (absorbed by credits) | Plan B cash/month |
|---:|---|---|---:|---|---|
| 100 | 0.01 / 0.1 | Plan A: API + PostgreSQL/PostGIS + Redis on one 2 vCPU / 8 GiB VM, refresh on the temporary instance. Plan B: one all-in-one VM including the refresh, 2 vCPU / 16 GiB (8 GiB minimum with constraints) | ≈ 1 GB: $0 / $0 | EC2 `m7g.large` ap-south-1 24×7 $42.56 + gp3 80 GB $7.30 + IPv4 $3.65 + refresh $0.64–1.13 ⇒ **≈ $54–55** | EC2 `r7g.large` + 100 GB + IPv4 $67.59, or Lightsail 8 GB $44 (minimum with constraints); refresh on the host $0 ⇒ **$44–68** |
| 1,000 | 0.1 / 1.2 | Same | ≈ 10 GB: $0 / $0 | **≈ $54–55** | **$44–68** |
| 10,000 | 1.2 / 12 | Plan A: API and database on separate `m7g.large` VMs. Plan B: one 4 vCPU / 16 GiB VM, or a database + refresh VM and a separate API VM | ≈ 100 GB: $0 / ≈ $0–32 (base / high scenario) | Two `m7g.large` ≈ $85 + storage and IPv4 ≈ $15 + refresh ≈ $1 ⇒ **≈ $100–110** | Lightsail $84 (4 vCPU / 16 GB) or EC2 `m7g.xlarge` ≈ $97.89; split Lightsail $44 + $24 ⇒ **$68–98** |
| 100,000 | 12 / 120 | Two API VMs behind a load balancer; a dedicated database host with standby or tested restores; backups to object storage | ≈ 1 TB: $0 / ≈ $96 (877 GB × $0.1093; high scenario ≈ $419) | Components priced above ≈ $130 + load balancer and larger DB instance **not verified** ⇒ **planning range $250–400, to be priced** (S3 egress would add $96–419) | Lightsail bundles ≈ $170 + load balancer **not verified** ⇒ **planning range $200–300, to be priced** |

Measured on the 8-vCPU sandbox: `GET /destinations` r=25 km P95 28.9 ms idle and 45.8 ms during the US refresh
write phase (in-process API). That suggests one small host is enough up to 10,000 MAU. It is an inference; a load
test on the chosen host must confirm it before launch (§ 13.3 D).

### 14.2 Sprint 3 presence projections (simulated from SPEC_V2 § 23, projected costs)

Assumptions (simulated, not measured): 6 venue visits per user per month, 2 hours each, 4 presence submissions per visit,
1 trip and 4 re-centres per user per month, cache hit 0.5. Peak is 10 times the average. The baseline is one of five
variants; the others are in `TEST_AND_MEASUREMENT.md` § 5.

| Users | Presence submissions per month | Peak per second (projected) | Cell requests per month | Outbound per month, average cell (projected) | Outbound per month, densest cell for every request (projected worst case) | Concurrent presence rows (simulated) | Plan A host range | Plan B host range |
|---:|---:|---:|---:|---:|---:|---:|---|---|
| 100 | 2,400 | 0.009 | 450 | 0.02 GB | 0.46 GB | 2 | $53.51–55.00 | $44–67.59 |
| 1,000 | 24,000 | 0.09 | 4,500 | 0.22 GB | 4.6 GB | 16 | $53.51–55.00 | $44–67.59 |
| 10,000 | 240,000 | 0.91 | 45,000 | 2.2 GB | 46 GB | 164 | $100–110 | $68–98 |
| 100,000 | 2,400,000 | 9.1 | 450,000 | 21.7 GB | 463 GB (about $40 above the 100 GB allowance) | 1,644 | Planning range $250–400, to be priced | Planning range $200–300, to be priced |

* Egress is charged only above 100 GB a month, at $0.1093/GB in `ap-south-1`. The allowance is shared with other AWS
  services, so these are lower bounds. At the average cell size every row stays under the allowance. The worst-case column
  exceeds it at 100,000 users.
* Storage at the simulated concurrency: about 0.35 MB of `venue_presence` at 100,000 users (1,644 rows at 213 bytes).
  `presence_events` for 48 hours is about 47 MB at 100,000 users (projected from the measured 295 bytes per row).
* Host rows use the § 13.2 and § 14 prices. The 10,000 and 100,000 rows depend on the host decision (B-07). No host
  is provisioned for these projections (§ 9).
* Superseded for payload sizes and hosting totals by § 14.3. The 48 kB average cell size above assumed uncompressed bodies and the pre-optimisation sizes. § 14.3 uses the measured gzip sizes and 304 sizes.

### 14.3 Closure projections at 100, 1,000, 10,000 and 100,000 MAU (Sprint 3 closure, 2026-12-26)

> **Unverified source (Sprint 4.5 DEF-22).** `closure/benchmarks.md`, cited below for the measured per-request sizes and CPU, is not in the repository or its history (211 commits searched). Treat those inputs as unverified until the file is restored or re-measured. The planning values in this subsection are not affected.

This subsection replaces the planning ranges in § 14 and § 14.2 for hosting totals. It covers each tier under two
geographic patterns and two usage levels. Per-request sizes, 304 sizes and CPU come from the measured values in
`closure/benchmarks.md` (sandbox, 8 vCPU, PostgreSQL 16.10). Other inputs come from § 13.1 and § 13.2. Every other
number is an assumption, labelled in § 14.3.8. Nothing was provisioned, no charge was incurred, and no BestTime or
other paid provider was called.

Scenarios:

* **Concentrated (C):** the active users are in one metro area. Their requests hit a few cells, so the server cache
  hits more often and devices keep the same cells longer.
* **Distributed (D):** the users are spread over the 14 supported countries. Most cells differ, and about 60 % of
  the cells are sparse.
* **Typical (T)** and **high-demand (H)** usage: see § 14.3.1.

Key results:

* Hosting is set by minimum instance sizes, redundancy and disk, not by Sprint 3 traffic. Plan A before credits is
  about $56 a month at 100 and 1,000 MAU, about $101 at 10,000 and $315 to $332 at 100,000 (refresh included).
  Plan B in cash is about $70 at 100 to 10,000 MAU and $189 at 100,000 (§ 14.3.5).
* Presence and geofence traffic is a small share of the bytes. Other API responses (assumed) dominate data transfer.
* The geographic pattern changes the bytes of geofence responses by about 1.6 times (§ 14.3.2). It changes the
  database rebuilds by about 6.7 times, because the distributed users miss the cache far more often.
* Sprint 3 adds about 8 to 14 % of the compute of the shared host. Its incremental cash cost is between about $3 and
  $7 a month at 100 to 1,000 MAU and between $4 and $12 at 10,000 MAU (§ 14.3.7). It adds no host step.

#### 14.3.1 Usage and geography inputs

| Usage input | Typical (T) | High-demand (H) | Basis |
|---|---:|---:|---|
| Venue visits per user per month | 6 | 12 | Assumption A1 |
| Visit length | 2 h | 3 h | Assumption A1 |
| Initial presence submission | 1 per visit | 1 per visit | Design: one submission when a visit starts |
| 30-minute heartbeats per visit | 3 | 5 | Design: one every 30 min after the first submission |
| Presence submissions per user per month | 24 | 72 | 6 × (1 + 3) and 12 × (1 + 5) |
| Regional geofence downloads per user per month | 5 | 15 | Assumption A3 (1 trip and 4 re-centres, as in § 14.2) |
| Other API requests per MAU per month | 300 | 600 | § 14: 40 requests per daily user, 25 % active daily (A7) |

| Geography input | Concentrated (C) | Distributed (D) | Basis |
|---|---:|---:|---|
| Server cache-hit ratio on 200 responses (cell in process cache and unchanged) | 0.90 | 0.50 | Assumption A5 |
| Device 304 share (device already holds the unchanged cell) | 0.40 | 0.20 | Assumption A4 |
| Average gzip body per 200 response | 23,354 B (Mumbai 2, 149 venues) | 28,924 B (40 % urban, 60 % sparse) | benchmarks.md; mix A6 |
| Uncompressed body | 95,531 B | 111,951 B | benchmarks.md; mix A6 |
| Venues read per cache miss | 149 | 100 | benchmarks.md; mix A6 |
| API + PostgreSQL CPU per 200 cache hit | 3.6 ms | 5.4 ms | benchmarks.md (sparse and urban mix for D) |
| API + PostgreSQL CPU per 304 | 3.5 ms | 5.2 ms | benchmarks.md (sparse and urban mix for D) |
| CPU per cache miss (200 responses only) | 30 ms | 30 ms | A10 |

Other constants: 200 response headers 410 B and 304 headers 341 B (benchmarks.md); presence request 240 B and
response 174 B, presence CPU 9.5 ms per submission, 295 B per event row and 213 B per presence row (§ 13.1); other
API CPU 10 ms and response 4 kB (A7); geofence request 300 B (A12); 730 hours a month; peak is 10 times the
average (§ 14); presence record expiry 45 min (`presence_fresh_seconds` 1,800 + `presence_grace_seconds` 900) and
event retention 48 h (`crowd_observation_retention_hours`).

#### 14.3.2 Monthly workload per tier

The database counts are per month. A presence submission makes two reads and two writes: one upsert of the
contributor's `venue_presence` row and one insert of a `presence_events` replay hash (A9). Expiry cleanup deletes
one `venue_presence` row per visit and one event hash per submission after 48 h (`purge_expired`).

| Monthly quantity | Concentrated, typical | Distributed, typical | Concentrated, high-demand | Distributed, high-demand |
|---|---:|---:|---:|---:|
| Venue visits | 600 | 600 | 1,200 | 1,200 |
| Initial presence submissions (one per visit) | 600 | 600 | 1,200 | 1,200 |
| 30-minute heartbeats | 1,800 | 1,800 | 6,000 | 6,000 |
| Presence submissions, total | 2,400 | 2,400 | 7,200 | 7,200 |
| Regional geofence downloads (`GET /geofences`) | 500 | 500 | 1,500 | 1,500 |
|   of which 304 (device already holds the unchanged cell) | 200 | 100 | 600 | 300 |
|   of which 200 with a body | 300 | 400 | 900 | 1,200 |
|   server cache-hit ratio on 200 responses | 0.90 | 0.50 | 0.90 | 0.50 |
|   cache misses (cell rebuilt and encoded) | 30 | 200 | 90 | 600 |
| Other API requests (discovery, details, map) | 30,000 | 30,000 | 60,000 | 60,000 |
| API requests, total (presence + geofence + other) | 32,900 | 32,900 | 68,700 | 68,700 |
| Peak API requests per second (10x average) | 0.13 | 0.13 | 0.26 | 0.26 |
| Peak presence submissions per second (10x average) | 0.01 | 0.01 | 0.03 | 0.03 |
| Data out: geofence responses (GB) | 0.01 | 0.01 | 0.02 | 0.04 |
| Data out: presence responses (GB) | 0.000 | 0.000 | 0.001 | 0.001 |
| Data out: other API responses (GB) | 0.1 | 0.1 | 0.2 | 0.2 |
| Data out, total (GB) | 0.1 | 0.1 | 0.3 | 0.3 |
| PostgreSQL read statements | 35,330 | 35,500 | 75,990 | 76,500 |
| PostgreSQL rows read on cache misses | 4,470 | 20,000 | 13,410 | 60,000 |
| PostgreSQL writes and deletes (presence, events, expiry, purge) | 7,800 | 7,800 | 22,800 | 22,800 |
| Presence records active at any moment (average) | 2 | 2 | 5 | 5 |
| Presence event rows kept for 48 h | 158 | 158 | 473 | 473 |
| Presence event storage kept for 48 h (MB) | 0.0 | 0.0 | 0.1 | 0.1 |
| Expiry and purge deletes per day | 99 | 99 | 276 | 276 |
| API + PostgreSQL CPU, average (cores) | < 0.01 | < 0.01 | < 0.01 | < 0.01 |
| API + PostgreSQL CPU, peak (cores, 10x) | 0.00 | 0.00 | 0.00 | 0.00 |

| Monthly quantity | Concentrated, typical | Distributed, typical | Concentrated, high-demand | Distributed, high-demand |
|---|---:|---:|---:|---:|
| Venue visits | 6,000 | 6,000 | 12,000 | 12,000 |
| Initial presence submissions (one per visit) | 6,000 | 6,000 | 12,000 | 12,000 |
| 30-minute heartbeats | 18,000 | 18,000 | 60,000 | 60,000 |
| Presence submissions, total | 24,000 | 24,000 | 72,000 | 72,000 |
| Regional geofence downloads (`GET /geofences`) | 5,000 | 5,000 | 15,000 | 15,000 |
|   of which 304 (device already holds the unchanged cell) | 2,000 | 1,000 | 6,000 | 3,000 |
|   of which 200 with a body | 3,000 | 4,000 | 9,000 | 12,000 |
|   server cache-hit ratio on 200 responses | 0.90 | 0.50 | 0.90 | 0.50 |
|   cache misses (cell rebuilt and encoded) | 300 | 2,000 | 900 | 6,000 |
| Other API requests (discovery, details, map) | 300,000 | 300,000 | 600,000 | 600,000 |
| API requests, total (presence + geofence + other) | 329,000 | 329,000 | 687,000 | 687,000 |
| Peak API requests per second (10x average) | 1.25 | 1.25 | 2.61 | 2.61 |
| Peak presence submissions per second (10x average) | 0.09 | 0.09 | 0.27 | 0.27 |
| Data out: geofence responses (GB) | 0.07 | 0.12 | 0.22 | 0.35 |
| Data out: presence responses (GB) | 0.004 | 0.004 | 0.013 | 0.013 |
| Data out: other API responses (GB) | 1.2 | 1.2 | 2.4 | 2.4 |
| Data out, total (GB) | 1.3 | 1.3 | 2.6 | 2.8 |
| PostgreSQL read statements | 353,300 | 355,000 | 759,900 | 765,000 |
| PostgreSQL rows read on cache misses | 44,700 | 200,000 | 134,100 | 600,000 |
| PostgreSQL writes and deletes (presence, events, expiry, purge) | 78,000 | 78,000 | 228,000 | 228,000 |
| Presence records active at any moment (average) | 16 | 16 | 49 | 49 |
| Presence event rows kept for 48 h | 1,578 | 1,578 | 4,734 | 4,734 |
| Presence event storage kept for 48 h (MB) | 0.5 | 0.5 | 1.4 | 1.4 |
| Expiry and purge deletes per day | 987 | 987 | 2,763 | 2,763 |
| API + PostgreSQL CPU, average (cores) | < 0.01 | < 0.01 | < 0.01 | < 0.01 |
| API + PostgreSQL CPU, peak (cores, 10x) | 0.01 | 0.01 | 0.03 | 0.03 |

| Monthly quantity | Concentrated, typical | Distributed, typical | Concentrated, high-demand | Distributed, high-demand |
|---|---:|---:|---:|---:|
| Venue visits | 60,000 | 60,000 | 120,000 | 120,000 |
| Initial presence submissions (one per visit) | 60,000 | 60,000 | 120,000 | 120,000 |
| 30-minute heartbeats | 180,000 | 180,000 | 600,000 | 600,000 |
| Presence submissions, total | 240,000 | 240,000 | 720,000 | 720,000 |
| Regional geofence downloads (`GET /geofences`) | 50,000 | 50,000 | 150,000 | 150,000 |
|   of which 304 (device already holds the unchanged cell) | 20,000 | 10,000 | 60,000 | 30,000 |
|   of which 200 with a body | 30,000 | 40,000 | 90,000 | 120,000 |
|   server cache-hit ratio on 200 responses | 0.90 | 0.50 | 0.90 | 0.50 |
|   cache misses (cell rebuilt and encoded) | 3,000 | 20,000 | 9,000 | 60,000 |
| Other API requests (discovery, details, map) | 3,000,000 | 3,000,000 | 6,000,000 | 6,000,000 |
| API requests, total (presence + geofence + other) | 3,290,000 | 3,290,000 | 6,870,000 | 6,870,000 |
| Peak API requests per second (10x average) | 12.52 | 12.52 | 26.14 | 26.14 |
| Peak presence submissions per second (10x average) | 0.91 | 0.91 | 2.74 | 2.74 |
| Data out: geofence responses (GB) | 0.72 | 1.18 | 2.16 | 3.53 |
| Data out: presence responses (GB) | 0.042 | 0.042 | 0.125 | 0.125 |
| Data out: other API responses (GB) | 12.0 | 12.0 | 24.0 | 24.0 |
| Data out, total (GB) | 12.8 | 13.2 | 26.3 | 27.7 |
| PostgreSQL read statements | 3,533,000 | 3,550,000 | 7,599,000 | 7,650,000 |
| PostgreSQL rows read on cache misses | 447,000 | 2,000,000 | 1,341,000 | 6,000,000 |
| PostgreSQL writes and deletes (presence, events, expiry, purge) | 780,000 | 780,000 | 2,280,000 | 2,280,000 |
| Presence records active at any moment (average) | 164 | 164 | 493 | 493 |
| Presence event rows kept for 48 h | 15,781 | 15,781 | 47,342 | 47,342 |
| Presence event storage kept for 48 h (MB) | 4.7 | 4.7 | 14.0 | 14.0 |
| Expiry and purge deletes per day | 9,868 | 9,868 | 27,632 | 27,632 |
| API + PostgreSQL CPU, average (cores) | 0.01 | 0.01 | 0.03 | 0.03 |
| API + PostgreSQL CPU, peak (cores, 10x) | 0.12 | 0.13 | 0.26 | 0.26 |

| Monthly quantity | Concentrated, typical | Distributed, typical | Concentrated, high-demand | Distributed, high-demand |
|---|---:|---:|---:|---:|
| Venue visits | 600,000 | 600,000 | 1,200,000 | 1,200,000 |
| Initial presence submissions (one per visit) | 600,000 | 600,000 | 1,200,000 | 1,200,000 |
| 30-minute heartbeats | 1,800,000 | 1,800,000 | 6,000,000 | 6,000,000 |
| Presence submissions, total | 2,400,000 | 2,400,000 | 7,200,000 | 7,200,000 |
| Regional geofence downloads (`GET /geofences`) | 500,000 | 500,000 | 1,500,000 | 1,500,000 |
|   of which 304 (device already holds the unchanged cell) | 200,000 | 100,000 | 600,000 | 300,000 |
|   of which 200 with a body | 300,000 | 400,000 | 900,000 | 1,200,000 |
|   server cache-hit ratio on 200 responses | 0.90 | 0.50 | 0.90 | 0.50 |
|   cache misses (cell rebuilt and encoded) | 30,000 | 200,000 | 90,000 | 600,000 |
| Other API requests (discovery, details, map) | 30,000,000 | 30,000,000 | 60,000,000 | 60,000,000 |
| API requests, total (presence + geofence + other) | 32,900,000 | 32,900,000 | 68,700,000 | 68,700,000 |
| Peak API requests per second (10x average) | 125.19 | 125.19 | 261.42 | 261.42 |
| Peak presence submissions per second (10x average) | 9.13 | 9.13 | 27.40 | 27.40 |
| Data out: geofence responses (GB) | 7.20 | 11.77 | 21.59 | 35.30 |
| Data out: presence responses (GB) | 0.418 | 0.418 | 1.253 | 1.253 |
| Data out: other API responses (GB) | 120.0 | 120.0 | 240.0 | 240.0 |
| Data out, total (GB) | 127.6 | 132.2 | 262.8 | 276.6 |
| PostgreSQL read statements | 35,330,000 | 35,500,000 | 75,990,000 | 76,500,000 |
| PostgreSQL rows read on cache misses | 4,470,000 | 20,000,000 | 13,410,000 | 60,000,000 |
| PostgreSQL writes and deletes (presence, events, expiry, purge) | 7,800,000 | 7,800,000 | 22,800,000 | 22,800,000 |
| Presence records active at any moment (average) | 1,644 | 1,644 | 4,932 | 4,932 |
| Presence event rows kept for 48 h | 157,808 | 157,808 | 473,425 | 473,425 |
| Presence event storage kept for 48 h (MB) | 46.6 | 46.6 | 139.7 | 139.7 |
| Expiry and purge deletes per day | 98,684 | 98,684 | 276,316 | 276,316 |
| API + PostgreSQL CPU, average (cores) | 0.12 | 0.13 | 0.26 | 0.26 |
| API + PostgreSQL CPU, peak (cores, 10x) | 1.24 | 1.26 | 2.57 | 2.64 |

Reading these tables: at 100,000 MAU, geofence responses are 7 to 35 GB a month, presence responses are 0.4 to
1.3 GB, and other API responses are 120 to 240 GB (assumed). The distributed pattern rebuilds about 6.7 times as many
cells as the concentrated one, because cache-miss builds are 200,000 against 30,000 a month at 100,000 typical.

#### 14.3.3 CPU and memory

| MAU | API + PostgreSQL CPU, average (cores) | Peak, 10 times average (cores) | Plan A hosts | Plan B hosts |
|---:|---:|---:|---|---|
| 100 | < 0.01 | 0.00 to 0.01 | 1 × 2 vCPU / 8 GiB (`m7g.large`) | 1 × 2 vCPU / 16 GiB (`r7g.large`) |
| 1,000 | < 0.01 | 0.01 to 0.03 | 1 × 2 vCPU / 8 GiB | 1 × 2 vCPU / 16 GiB |
| 10,000 | 0.01 to 0.03 | 0.12 to 0.26 | API 2 vCPU / 8 GiB + database 2 vCPU / 8 GiB | 1 × 2 vCPU / 16 GiB |
| 100,000 | 0.12 to 0.26 | 1.24 to 2.64 | 2 API × 2 vCPU / 8 GiB + database primary and standby 4 vCPU / 16 GiB | 2 × Lightsail 4 vCPU / 16 GB |

Measured memory (§ 13.1): the API used 142 to 159 MiB per worker under presence load, and PostgreSQL used 273 to
318 MiB. The memory choice follows the database working set: about 2.2 GB of hot data plus the catalogue
(4.8 GB with bloat). An 8 GiB database host holds the 2.2 GB hot set and the 4.8 GB catalogue with headroom, if the refresh
runs elsewhere (§ 13.3 B). At 100,000 MAU the database host has 16 GiB and a standby. The peak CPU is 2.6 cores at most, so it does not decide the host size.
Sprint 3 alone (presence and geofence) is 0.1 cores at the 100,000 typical peak (§ 14.3.7).

#### 14.3.4 Database storage, presence storage, expiry cleanup and backups

| MAU | Catalogue (GB, § 13.1 with bloat) | Sprint 2 ledger (GB, § 14.1 dispersed) | Presence records and events kept 48 h (MB) | User data (GB, A23) | Total data (GB) | Database volume, Plan A / Plan B (GB) | Backups, 11 copies (GB) |
|---:|---:|---:|---:|---:|---:|---|---:|
| 100 | 4.79 | 0.008 | 0.0 | 0.0001 | 4.8 | 80 / 100 | 20.9 |
| 1,000 | 4.79 | 0.076 | 1.4 | 0.001 | 4.9 | 80 / 100 | 20.9 |
| 10,000 | 4.79 | 0.508 | 14.1 | 0.01 | 5.3 | 80 / 100 | 22.0 |
| 100,000 | 4.79 | 1.123 | 46.6 | 0.1 | 6.0 | 100 / 320 (bundle disk) | 28.6 |

* **Presence storage:** `venue_presence` holds one row per active contributor, 213 B each. At 100,000 MAU the
  average is 1,644 rows at typical use and 4,932 at high-demand use, about 0.35 MB and 1.05 MB.
* **Expiry cleanup:** the purge task deletes expired presence rows and event hashes older than 48 h. At 100,000 MAU
  this is 98,684 deletes a day at typical use and 276,316 at high-demand use. The Sprint 3 measurement removed
  100,000 expired rows in 79 ms (§ 13.1), so the purge is not a limit at these volumes. The purge interval is not
  verified in this step.
* **Backups:** 11 retained copies (7 daily, 4 weekly) of the custom-format dump. A copy is 1.8 GB for the catalogue
  (§ 13.1), rounded up to 1.9 GB, plus the user data. At 100,000 MAU the copy is estimated at 2.6 GB with the
  Sprint 2 ledger. The costed location is EBS (Plan A and Plan B at 100 to 10,000 MAU) or Lightsail block storage
  (Plan B at 100,000 MAU). This is a placeholder until the founder and DPDP review in § 11 decides the location.
  No database backup goes to R2 or S3 (founder, 2026-12-25).

#### 14.3.5 Hosting cost before promotional credits

Each table lists the line items in USD per month. Values use Mumbai On-Demand prices (§ 14.3.9). Where a line
varies by scenario, the range is shown. The Sprint 1 venue refresh is counted once, in Plan A only. On Plan B it runs
on the host, at no extra cost (§ 2.2 and § 3).

**100 and 1,000 MAU, one node.** Plan A is one `m7g.large` running the API, PostgreSQL and Redis. Plan B is one
`r7g.large` (2 vCPU, 16 GiB). The Plan B floor with the § 13.3 C constraints is a Lightsail 8 GB bundle at $44 plus
$2.09 of backup storage, about $46 a month. It stays out of the base case because it needs the on-host benchmark.

| Plan | Line item | USD per month |
|---|---|---:|
| A | Compute: API + PostgreSQL + Redis, m7g.large 24x7 | 42.56 |
| A | EBS gp3 database and OS volume (80 GB) | 7.30 |
| A | Public IPv4 (1) | 3.65 |
| A | Backup storage on EBS (location pending decision) | 1.91 |
| A | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| A | Sprint 1 venue refresh, temporary instance (shared, 9–16 h) | 0.64 to 1.13 |
| A | **Plan A total before credits** | **56.05 to 56.54** |
| B | Compute: EC2 r7g.large 24x7 (2 vCPU, 16 GiB) | 54.82 |
| B | EBS gp3 100 GB | 9.12 |
| B | Public IPv4 (1) | 3.65 |
| B | Backup storage on EBS (location pending decision) | 1.91 |
| B | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| B | Sprint 1 venue refresh (runs on the host, incremental) | 0.00 |
| B | **Plan B total (cash, no credits)** | **69.50** |

| Plan | Line item | USD per month |
|---|---|---:|
| A | Compute: API + PostgreSQL + Redis, m7g.large 24x7 | 42.56 |
| A | EBS gp3 database and OS volume (80 GB) | 7.30 |
| A | Public IPv4 (1) | 3.65 |
| A | Backup storage on EBS (location pending decision) | 1.91 |
| A | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| A | Sprint 1 venue refresh, temporary instance (shared, 9–16 h) | 0.64 to 1.13 |
| A | **Plan A total before credits** | **56.05 to 56.54** |
| B | Compute: EC2 r7g.large 24x7 (2 vCPU, 16 GiB) | 54.82 |
| B | EBS gp3 100 GB | 9.12 |
| B | Public IPv4 (1) | 3.65 |
| B | Backup storage on EBS (location pending decision) | 1.91 |
| B | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| B | Sprint 1 venue refresh (runs on the host, incremental) | 0.00 |
| B | **Plan B total (cash, no credits)** | **69.50** |

**10,000 MAU.** Plan A splits the API and the database onto two `m7g.large` instances (§ 14, second topology). Plan B
uses one `r7g.large`. The Plan B host was 4 vCPU in the earlier § 14 table. The measured and modelled CPU is 0.26
cores at peak, so 2 vCPU is enough. The § 9 CPU trigger (more than 70 % for 7 days) decides any upgrade.

| Plan | Line item | USD per month |
|---|---|---:|
| A | Compute: API m7g.large + DB m7g.large 24x7 | 85.12 |
| A | EBS gp3: API 30 GB + DB 80 GB | 10.03 |
| A | Public IPv4 (1, API node) | 3.65 |
| A | Backup storage on EBS (location pending decision) | 2.01 |
| A | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| A | Sprint 1 venue refresh, temporary instance (shared, 9–16 h) | 0.64 to 1.13 |
| A | **Plan A total before credits** | **101.45 to 101.94** |
| B | Compute: EC2 r7g.large 24x7 (2 vCPU, 16 GiB) | 54.82 |
| B | EBS gp3 100 GB | 9.12 |
| B | Public IPv4 (1) | 3.65 |
| B | Backup storage on EBS (location pending decision) | 2.01 |
| B | Data transfer out above 100 GB free | 0.00 (within 100 GB free) |
| B | Sprint 1 venue refresh (runs on the host, incremental) | 0.00 |
| B | **Plan B total (cash, no credits)** | **69.60** |

**100,000 MAU.** Plan A runs two API instances behind an Application Load Balancer, with a PostgreSQL primary and a
standby on `m7g.xlarge` instances. The standby is a reliability choice. Without it, the typical concentrated total is about $220 a
month, refresh excluded. Plan B runs two 4 vCPU / 16 GB Lightsail bundles, one with the primary database
and one with the standby, behind a $18 Lightsail load balancer. Each bundle includes 3 TB of transfer in Mumbai.

| Plan | Line item | USD per month |
|---|---|---:|
| A | Compute: 2 x API m7g.large + DB primary m7g.xlarge + DB standby m7g.xlarge | 255.35 |
| A | EBS gp3: API 2 x 30 GB + DB 2 x 100 GB | 23.71 |
| A | ALB: hour charge + 1 LCU average (us-east-1 list) | 22.27 |
| A | Public IPv4 (2, ALB) | 7.30 |
| A | Backup storage on EBS (location pending decision) | 2.61 |
| A | Data transfer out above 100 GB free | 3.02 to 19.30 (by scenario) |
| A | Sprint 1 venue refresh, temporary instance (shared, 9–16 h) | 0.64 to 1.13 |
| A | **Plan A total before credits** | **314.90 to 331.67** |
| B | Compute: 2 x Lightsail 16 GB / 4 vCPU bundle (primary + standby) | 168.00 |
| B | Load balancer (Lightsail) | 18.00 |
| B | Backup storage on Lightsail block storage | 2.86 |
| B | Data transfer: within Mumbai bundle allowance (3 TB each), no overage | 0.00 (within allowance) |
| B | Sprint 1 venue refresh (runs on the host, incremental) | 0.00 |
| B | **Plan B total (cash, no credits)** | **188.86** |

**Totals before credits (USD per month, the range covers the four scenarios):**

| MAU | Plan A, before credits (refresh included) | Plan B, cash (no credits) |
|---:|---|---|
| 100 | 56.05 to 56.54 | 69.50 (floor with constraints: about 46) |
| 1,000 | 56.05 to 56.54 | 69.50 (floor with constraints: about 46) |
| 10,000 | 101.45 to 101.94 | 69.60 |
| 100,000 | 314.90 to 331.67 | 188.86 |

#### 14.3.6 Costs before and after promotional credits

AWS Activate credits are **not assumed**. Plan A is shown gross, and the credit columns show what a credit balance
would have to cover. Plan B has no credits, so its cash cost is the same before and after credits.

| MAU | Plan A before credits, gross (USD/month) | Plan A after credits: cash per month while the balance covers the gross | Credit balance needed for 12 months (USD) | Plan B before and after credits (USD/month) |
|---:|---|---|---|---|
| 100 | 56.05 to 56.54 | $0 | 673 to 678 | 69.50 |
| 1,000 | 56.05 to 56.54 | $0 | 673 to 678 | 69.50 |
| 10,000 | 101.45 to 101.94 | $0 | 1,217 to 1,223 | 69.60 |
| 100,000 | 314.90 to 331.67 | $0 | 3,779 to 3,980 | 188.86 |

After the balance runs out, Plan A cash equals the gross figure. Credit amounts are only illustrative. For example, a
$1,000 award (not granted, not assumed) would cover about 18 months at 100 MAU and about 3 months at 100,000 MAU.

#### 14.3.7 Incremental geofencing cost and total ROVA infrastructure

Method. Sprint 3 is charged for three things. Compute is allocated by its share of API and PostgreSQL CPU seconds
(7.8 % to 13.6 % of the total). Egress is allocated by its share of gigabytes, but only the part above the 100 GB free
allowance costs money. Storage is allocated by the presence table and event bytes, which are negligible. The
allocation is not a marginal cost. The marginal cost of Sprint 3 is $0 at every tier in this model, because no host
step is needed for Sprint 3 alone.

| MAU | Plan A: Sprint 3 allocated (USD/month) | Plan A: hosting excl. refresh | Plan B: Sprint 3 allocated | Plan B: hosting | Sprint 3 share of compute (range) |
|---:|---:|---:|---:|---:|---|
| 100 | 3.33 to 5.79 | 55.41 | 4.29 to 7.46 | 69.50 | 7.8 % to 13.6 % |
| 1,000 | 3.33 to 5.79 | 55.41 | 4.29 to 7.46 | 69.50 | 7.8 % to 13.6 % |
| 10,000 | 6.66 to 11.58 | 100.81 | 4.29 to 7.46 | 69.60 | 7.8 % to 13.6 % |
| 100,000 | 20.17 to 37.29 | 314.26 to 330.54 | 13.16 to 22.86 | 188.86 | 7.8 % to 13.6 % |

Total ROVA infrastructure is the host, database, backups, IPv4, load balancer and refresh lines in § 14.3.5. Sprint 3
incremental cost is the allocated column. Sprint 1 and Sprint 2 cost is the remainder. The table above covers
hosting only. The Sprint 2 BestTime Pro Usage projection (§ 14.1, about $104 to $127 a month at 100 MAU) is an external
API cost and is not added to hosting.

**Shared services across Sprint 1, Sprint 2 and Sprint 3 (counted once):**

| Service or cost line | Sprint 1 | Sprint 2 | Sprint 3 | Where it is counted |
|---|---|---|---|---|
| API host (Plan A and Plan B) | Discovery and nearby API | BestTime cache and ledger endpoints | Presence and geofence endpoints | Host line. Sprint 3 gets the allocation only |
| PostgreSQL/PostGIS volume | Catalogue (4.8 GB) | Credit ledger and cache (up to 1.1 GB at 100,000) | Presence tables and events (under 50 MB) | Database volume line |
| Redis | Cache, queue | Optional cache | Not used by Sprint 3 | Host line (no separate cost) |
| Venue refresh (temporary or on-host) | Yes | No | No new refresh | Sprint 1 line only |
| Backups | Catalogue dump | Ledger | Negligible growth | Backup line |
| Public IPv4, ALB, egress allowance | Shared | Shared | Geofence and presence bytes | Host lines. Overage allocated (§ 14.3.7) |
| Cloudflare R2 (map packages) | Yes, $0 | No | No maps | Sprint 1 (B-10) |
| GitHub CI and releases | Yes, $0 | Yes, $0 | No new use | Sprint 1 |
| BestTime | No | Yes, $0 actual (§ 14.1 projection) | 0 credits | Not hosting |
| Device geofencing (`GeofencingClient`) | No | No | Yes, on the device | $0 (no server cost) |

#### 14.3.8 Sensitivity and triggers

* **Densest cell for every request** (933 venues, 253,532 B gzip): 100,000 typical adds about $13 a month in egress
  ($3.02 becomes $16.11). Without gzip (1,028,403 B), egress would be $58.46. Compression therefore saves
  about $42 a month against that case at this tier. The densest cell is an upper bound, not the expected mix.
* **§ 9 triggers reached at 100,000 MAU.** The geofence trigger (more than 1 request per second at peak) is reached:
  1.9 per second at typical use and 5.7 per second at high-demand use. The presence trigger (more than 10 per second
  at peak) is reached only at high-demand use: 27.4 per second. Both are review points. The modelled peak CPU is
  1.2 to 2.6 cores, and the topology in § 14.3.5 already has two API nodes, so the trigger does not require a new
  host. Measure on the chosen host before launch.
* **Cache-hit ratios are assumptions.** The benchmark measured the hit path and the miss path, not the hit ratio in
  production. A ratio of 0.5 instead of 0.9 for concentrated users adds 1.2 cell builds per user per month at
  typical use, about 120,000 builds at 100,000 MAU. That adds about 0.001 cores on average and 0.014 at peak.
  It does not change any host size.
* **Other API size and CPU** (A7) are unmeasured. They drive most of the transfer and CPU in this model. If the real
  response average is 10 kB, transfer at 100,000 typical rises to about 308 GB and the overage to about $23.

#### 14.3.9 Price sources and retrieval dates

Prices are in USD, exclude tax, and are for the region `ap-south-1` (Mumbai) unless stated. "Verified" means read
today from the official page. "Carried" means the value in § 13.2 was read from the official feed on 2026-12-25, and
the manifest of that feed was re-read today.

| Price used | Value | Source | Retrieved | Status |
|---|---|---|---|---|
| EC2 On-Demand Linux, `m7g.large` / `m7g.xlarge` / `r7g.large` | $0.0583 / $0.1166 / $0.0751 per hour | https://b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/USD/current/ec2-ondemand-without-sec-sel/Asia%20Pacific%20(Mumbai)/Linux/index.json (publication 2026-12-24T17:23:08Z) | Values 2026-12-25; manifest 2026-12-26 | Carried. Manifest shows the same publication |
| EBS gp3 storage | $0.0912 per GB-month | Feed `…/ec2/USD/current/ebs.json` (§ 13.2); https://aws.amazon.com/ebs/pricing/ | Values 2026-12-25; page 2026-12-26 | Carried. The page shows only a US example rate ($0.08) |
| Public IPv4 address | $0.005 per hour, in use or idle | https://aws.amazon.com/vpc/pricing/ | 2026-12-26 | Verified |
| Internet data transfer out (ap-south-1) | $0.1093 per GB beyond the first 100 GB a month | AWS Price List API, `AWSDataTransfer/current/ap-south-1` (§ 13.2); the 100 GB allowance on https://aws.amazon.com/ec2/pricing/on-demand/ | Rate 2026-12-25; allowance 2026-12-26 | Rate carried; allowance verified |
| Lightsail bundles: 8 GB / 2 vCPU / 160 GB at $44; 16 GB / 4 vCPU / 320 GB at $84 | Monthly | https://aws.amazon.com/lightsail/pricing/ | 2026-12-26 | Verified. Mumbai bundles include half the transfer allowance (3 TB for the $84 bundle) |
| Lightsail load balancer, block storage, snapshots | $18 a month; $0.10 and $0.05 per GB-month | https://aws.amazon.com/lightsail/pricing/ | 2026-12-26 | Verified. No Mumbai-specific rate shown, so the list price is assumed |
| Application Load Balancer | $0.0225 per hour plus $0.008 per LCU-hour | https://aws.amazon.com/elasticloadbalancing/pricing/ | 2026-12-26 | The page shows US East (N. Virginia) rates only. Mumbai not verified (assumption A14) |
| Cloudflare R2 (map packages) | Egress free; Class B 10 million a month free; Standard storage $0.015 per GB-month until 2027-01-01, then $0.0185 | https://developers.cloudflare.com/r2/pricing/ | 2026-12-26 | Verified. Map requests are not in the host totals |
| AWS free data-transfer allowance | 100 GB a month, shared across services and regions | https://aws.amazon.com/ec2/pricing/on-demand/ | 2026-12-26 | Verified |

#### 14.3.10 Assumptions

Labelled assumptions. Items marked "measured" come from `closure/benchmarks.md`, § 13.1 or the code.

* **A1.** 6 visits of 2 h (typical), 12 visits of 3 h (high-demand) per user per month. Assumed.
* **A2.** One presence submission at the start of each visit, then one every 30 min while the user is in the venue.
  Heartbeats are best-effort, so the real count can be lower. Design basis.
* **A3.** Geofence requests: 5 (typical) and 15 (high-demand) per user per month. Assumed, based on § 14.2.
* **A4.** Device 304 share: 0.40 (concentrated), 0.20 (distributed). Assumed. The device keeps the cell unchanged.
* **A5.** Server cache hit on 200 responses: 0.90 (concentrated), 0.50 (distributed). Assumed, one process cache per
  API worker. Not measured in production.
* **A6.** Distributed mix: 40 % urban cells (Berlin-like, 227 venues) and 60 % sparse cells (4 to 25 venues,
  Goa and rural France). Assumed. Concentrated cells: Mumbai 2 (149 venues), measured.
* **A7.** Other API requests: 300 (typical) or 600 (high-demand) per MAU per month, from § 14 (40 requests per daily
  user, 25 % daily active). CPU 10 ms and response 4 kB per request. Both unmeasured planning values.
* **A8.** Presence CPU 9.5 ms per submission: about 5 ms API (1.0 core at 200 submissions per second, § 13.1) plus at
  most 4.5 ms PostgreSQL. Derived from measurements.
* **A9.** Each submission makes two reads (consent and destination checks; assumed) and two writes (`venue_presence`
  upsert and `presence_events` insert; measured in code). Each visit ends with one expiry delete, and each event is
  purged after 48 h. Measured in code.
* **A10.** A cache miss costs 30 ms of CPU, applied to 200 responses only. The benchmark note gives up to 37 ms for
  encoding and gzip on top of the build. 304 responses use the fingerprint path only (measured).
* **A11.** Peak load is 10 times the monthly average (§ 14). Assumed.
* **A12.** Clients accept gzip (the Android HTTP client does by default). Geofence request size 300 B. Assumed.
* **A13.** One API node and one database on the same host at 100 to 10,000 MAU (Plan B), and at 100 to 1,000 MAU
  (Plan A). Two API nodes and a standby at 100,000 MAU. A load balancer is added only at 100,000 MAU. Design choice.
* **A14.** Plan A load balancer: one LCU on average at the US East list rate. Mumbai rate not verified.
* **A15.** Plan B at 100,000 MAU: 2 Lightsail 4 vCPU / 16 GB bundles and one $18 load balancer. Node pair is a
  reliability choice. The base Plan B for 100 to 10,000 MAU is one `r7g.large` (16 GiB).
* **A16.** Backups: 11 copies; 1.9 GB, 2.0 GB and 2.6 GB per copy at the three size bands. Location is EBS or
  Lightsail block storage, pending the § 11 decision. No R2 or S3 backup is costed.
* **A17.** Database volume: 80 GB (up to 10,000 MAU) and 100 GB (100,000 MAU), gp3. Includes refresh staging headroom
  (§ 2.3). API volume 30 GB.
* **A18.** Sprint 1 refresh: 9 to 16 hours a month of an `m7g.large` temporary instance (§ 2.2). It is counted once,
  in Plan A. On Plan B it runs on the host.
* **A19.** AWS Activate credits are not assumed. Credit columns only show the balance needed.
* **A20.** 730 hours a month. On-Demand prices only: no reserved instances, savings plans or Spot.
* **A21.** Excluded: BestTime (Sprint 2, external), Google Play fees, domain, TLS, founder or staff time, and any
  DPDP or legal cost.
* **A22.** Sprint 3 incremental allocation: compute by CPU share, egress overage by GB share, storage by bytes. The
  marginal cost is $0 at all tiers in this model.
* **A23.** User data grows by 1 KB per MAU (assumed). The catalogue is 4.79 GB with bloat (§ 13.1).
* **A24.** EventBridge, CloudWatch and SSM Parameter Store stay within their free tiers (§ 5).

#### 14.3.11 Outstanding items for this subsection

* The backup location and retention need a founder decision (§ 11).
* Plan A needs an AWS account on the Paid plan and a founder decision on Activate. Neither is assumed.
* The 10,000 and 100,000 MAU numbers need a load test on the chosen host (§ 13.3 D). The model is not a measurement.
* The ALB price for `ap-south-1` and the Lightsail Mumbai prices must be read on the consoles before any purchase.

---

### 14.1 BestTime projections (Sprint 2; projections, not measurements)

Model: `backend/scripts/besttime_cost_projection.py`, a Monte Carlo replay of the implemented caching rules (3 seeds).
Output: `docs/backend/besttime/cost_projection.json`. The model was calibrated against the database replay through
the real API (`besttime_workload_sim.py`, mocked provider, `workload_sim.json`). Measured, simulated and projected
values are separated in `docs/backend/besttime/SPRINT2_REPORT.md` § 4.

**Workload assumptions**

* Demand (founder assumptions): 60 % of MAU use crowd information, with 10 lookups each per month; 35 % of lookups
  also open the typical week; lookups fall at 08:00-20:00 venue-local.
* Provider shares: 60 % of venues supported and 30 % of supported venues with live data. The Sprint 2 sample gave
  71 % and 60 %, which raise costs by 1-29 %.
* Credits:
  - forecast 2 (1 when the venue is unsupported, which also starts a 30-day cooldown);
  - live 1, at most once per venue per local hour; none during closed hours; a 24 h pause after 3 misses;
  - typical-week refresh 2, on demand only, when the week is older than 14 days.
* Pools: concentrated = Zipf (s = 1.1) over 2,000 popular venues; dispersed = Zipf (s = 0.5) over 100,000 venues in
  14 countries.
* Prices: Pro Usage list prices with marginal tiers (fetched 2026-12-25), no discount.

**Naive baseline.** At 100 MAU: 600 lookups × (2 + 1) + 210 week views × 2 = **2,220 credits**. It counts no
mappings and no cache, assumes every venue is supported, and excludes Quiet Nearby. The policy columns are:

* "shared": mapping + shared cache;
* "+demand": adds the closed-hour skip and the live-miss pause;
* "steady": the second month, when venues are already matched.

**Without Quiet Nearby**

| MAU | Traffic | Users with crowd lookups | Lookups | Unique venues | Cache hit (month 1 / steady) | External calls | Credits naive / shared / +demand / steady | Pro Usage $/month naive / shared / +demand / steady | Credits saved vs naive | Steady $/MAU | DB storage MB |
|---:|---|---:|---:|---:|---|---:|---|---|---:|---:|---:|
| 100 | concentrated | 60 | 600 | 275 | 49% / 50% | 534 | 2,220 / 742 / 707 / 602 | $119 / $106 / $105 / $104 | 68.2% | $1.044 | 2.9 |
| 100 | dispersed | 60 | 600 | 798 | 0% / 2% | 1,157 | 2,220 / 1,628 / 1,628 / 1,595 | $119 / $114 / $114 / $113 | 26.7% | $1.134 | 8.2 |
| 1,000 | concentrated | 600 | 6,000 | 1,141 | 68% / 72% | 3,118 | 22,200 / 4,288 / 3,933 / 2,920 | $262 / $138 / $134 / $125 | 82.3% | $0.125 | 12.2 |
| 1,000 | dispersed | 600 | 6,000 | 7,447 | 4% / 9% | 11,069 | 22,200 / 15,562 / 15,561 / 14,253 | $262 / $222 / $222 / $215 | 29.9% | $0.215 | 76.3 |
| 10,000 | concentrated | 6,000 | 60,000 | 1,983 | 86% / 87% | 12,014 | 222,000 / 16,544 / 13,912 / 11,993 | $851 / $228 / $212 / $201 | 93.7% | $0.020 | 23.7 |
| 10,000 | dispersed | 6,000 | 60,000 | 49,121 | 21% / 34% | 85,793 | 222,000 / 117,094 / 116,799 / 83,681 | $851 / $746 / $746 / $631 | 47.4% | $0.063 | 508.2 |
| 100,000 | concentrated | 60,000 | 600,000 | 2,000 | 96% / 96% | 34,886 | 2,220,000 / 56,604 / 37,725 / 36,371 | $2,849 / $469 / $355 / $347 | 98.3% | $0.003 | 32.3 |
| 100,000 | dispersed | 60,000 | 600,000 | 99,474 | 53% / 57% | 426,431 | 2,220,000 / 541,765 / 514,773 / 403,893 | $2,849 / $1,171 / $1,144 / $1,033 | 76.8% | $0.010 | 1,122.7 |

**Quiet Nearby (founder-approved cap 2026-12-26: ≤ 12 credits per uncached request; a ceiling, not a target).**
Each request with a selected origin first serves the origin (mapping and live at most once per hour, shared with the
crowd sheet). It then enriches at most 3 of the 10 ranked alternatives that have no current live evidence, using
cached data first. Unsupported candidates in their cooldown cost 0. Alternatives with valid cached live data are
skipped. The global monthly limits still cap everything.

Usage frequency: 0, 1, 3 or 5 Quiet Nearby requests per participating user per month, on top of the base workload.
Candidate locality:

* "popular": alternatives are also popular venues, so the cache is often warm;
* "long tail": alternatives are drawn uniformly from the pool, so they are cold, lesser-known places.

Values are for the steady month: credits / Pro Usage $.

| MAU | Traffic | Candidates | QN 0/user | QN 1/user | QN 3/user | QN 5/user | QN credits per request (1 / 3 / 5) | QN requests costing 0 (3/user) | Overall cache hit (3/user) | Worst case at 12/request (3/user) |
|---:|---|---|---|---|---|---|---|---|---|---|
| 100 | concentrated | popular | 602 / $104 | 726 / $106 | 854 / $107 | 1,058 / $109 | 2.6 / 2.0 / 1.8 | 15% | 51% | +2,052 |
| 100 | concentrated | long tail | 602 / $104 | 791 / $106 | 1,142 / $109 | 1,386 / $111 | 3.8 / 3.4 / 2.9 | 4% | 43% | +2,052 |
| 100 | dispersed | popular | 1,595 / $113 | 2,148 / $118 | 3,061 / $127 | 4,026 / $135 | 8.8 / 8.5 / 8.3 | 0% | 2% | +2,052 |
| 100 | dispersed | long tail | 1,595 / $113 | 2,120 / $118 | 3,107 / $127 | 4,101 / $136 | 8.7 / 8.8 / 8.6 | 0% | 2% | +2,052 |
| 1,000 | concentrated | popular | 2,920 / $125 | 3,317 / $129 | 4,133 / $136 | 4,841 / $143 | 1.1 / 0.9 / 0.8 | 46% | 70% | +21,600 |
| 1,000 | concentrated | long tail | 2,920 / $125 | 3,822 / $133 | 5,214 / $146 | 6,180 / $155 | 1.9 / 1.5 / 1.3 | 33% | 67% | +21,600 |
| 1,000 | dispersed | popular | 14,253 / $215 | 18,068 / $237 | 25,251 / $281 | 31,096 / $316 | 7.1 / 6.7 / 6.2 | 0% | 11% | +21,600 |
| 1,000 | dispersed | long tail | 14,253 / $215 | 18,425 / $240 | 26,408 / $287 | 33,004 / $327 | 7.6 / 7.2 / 6.8 | 0% | 10% | +21,600 |
| 10,000 | concentrated | popular | 11,993 / $201 | 13,583 / $210 | 15,595 / $223 | 17,687 / $235 | 0.4 / 0.3 / 0.3 | 76% | 87% | +217,212 |
| 10,000 | concentrated | long tail | 11,993 / $201 | 15,787 / $224 | 21,488 / $258 | 24,929 / $279 | 0.8 / 0.7 / 0.5 | 61% | 84% | +217,212 |
| 10,000 | dispersed | popular | 83,681 / $631 | 97,749 / $715 | 121,353 / $750 | 141,893 / $771 | 3.5 / 2.9 / 2.6 | 3% | 34% | +217,212 |
| 10,000 | dispersed | long tail | 83,681 / $631 | 98,707 / $721 | 121,771 / $751 | 143,202 / $772 | 3.9 / 3.1 / 2.7 | 3% | 34% | +217,212 |
| 100,000 | concentrated | popular | 36,371 / $347 | 38,059 / $357 | 41,150 / $376 | 43,610 / $391 | 0.1 / 0.1 / 0.1 | 93% | 96% | +2,162,880 |
| 100,000 | concentrated | long tail | 36,371 / $347 | 43,542 / $390 | 48,625 / $421 | 50,667 / $433 | 0.3 / 0.1 / 0.1 | 89% | 96% | +2,162,880 |
| 100,000 | dispersed | popular | 403,893 / $1,033 | 493,889 / $1,123 | 648,619 / $1,278 | 773,147 / $1,402 | 1.8 / 1.6 / 1.4 | 16% | 54% | +2,162,880 |
| 100,000 | dispersed | long tail | 403,893 / $1,033 | 505,029 / $1,134 | 676,576 / $1,306 | 815,664 / $1,445 | 1.9 / 1.7 / 1.6 | 14% | 53% | +2,162,880 |

* Quiet Nearby averages **0.1-8.8 credits per request**, against the 12-credit cap. The cost falls as concentration
  and scale grow, because candidates are shared and cached. Dispersed traffic at low MAU is the expensive case:
  most candidates are first-time matches.
* At 3 requests per user per month, Quiet Nearby adds 13-95 % to the steady credits. In dollars it adds $3-14 at
  100 MAU, $11-72 at 1,000, $22-120 at 10,000 and $29-273 at 100,000.
* Naive with Quiet Nearby (3/user, no mapping or cache, 12 credits per request): 100 MAU 4,380 credits / $138; 1,000 MAU 43,800 credits / $392; 10,000 MAU 438,000 credits / $1,067; 100,000 MAU 4,380,000 credits / $5,009.
* Calibration (100 MAU, database replay through the real API, 3 seeds):
  - without Quiet Nearby: 226-344 concentrated and 907-954 dispersed; the model gives 251-359 and 1,002-1,077;
  - with 3 requests per user: 338-450 and 1,337-1,467; the model gives 340-493 and 1,538-1,640.

  The model matches or overestimates the replay, so it is conservative.

**Notes**

* Bucket lifespan: live and forecasts use the forecast bucket, which has 9,929 credits left. At 100 MAU it lasts
  ≈ 16.5 months concentrated and 6.2 months dispersed without Quiet Nearby, and 8.7 / 3.2 months with 3 requests
  per user. At 1,000 MAU it lasts 3.4 / 0.7 months, or 1.9 / 0.4 months with Quiet Nearby. The query bucket (9,999)
  is not used by the current design.
* Pro Venues ($96/month for 50 unique venues/month) is cheaper only if monthly demand stays within ≈ 50 venues.
  Basic Usage has no live data.
* Additional compute: none, on the planned host. Storage is ≈ 3 KB per mapped venue plus ≈ 0.4 KB per call per
  month of ledger, which is ≤ 1.2 GB/month in the largest case.
* Total incremental monthly cost of BestTime = the Pro Usage figures above; hosting adds ≈ $0. Plan A and Plan B are
  identical, because AWS credits do not cover BestTime.


---

### 14.4 Sprint 4 BestTime projections and incremental infrastructure (simulated, not measured)

Full results per scenario, with savings, expenditure, hosting increment and sensitivities: `crowd-intelligence/COST_RESULTS_SPRINT4.md`.

Source: `backend/scripts/besttime_cost_projection.py` (Sprint 2 model, extended), output
`docs/backend/crowd-intelligence/cost_projection_sprint4.json`, 3 seeds per row. Reproduce with
`python3 scripts/besttime_cost_projection.py --runs 3` from `backend/`. Projections of monthly volume. Not customer traffic.

Scenarios: **A** naive (no shared cache). **B** Sprint 2 as implemented (shared cache, demand-only live, 3-miss live
cooldown, 14-day week refresh, Quiet Nearby walk of 3 attempts over 10 candidates). **C** Sprint 4 as implemented (rules in
`crowd-intelligence/SPRINT4_REPORT.md` §3 to §6; cache-first Quiet Nearby with early stop, one run per origin per hour, 12-credit cap, 30-minute live
backoff after a failure, 30-day negative cache, 30-candidate walk where skipped candidates use no slot). Demand profiles:
**typical** (10 lookups per participating user per month, 35 % week views, 1 Quiet Nearby request) and **higher** (25
lookups, 50 % week views, 3 Quiet Nearby requests). Geography: concentrated (2,000 venues, Zipf 1.1) and dispersed (100,000
venues, Zipf 0.5). Each row is the steady month (second month of replay). Query credits are 0 in every row.

Credits per steady month. "C vs B" is the saving of C relative to B, so a negative value means C spends more.
Pro Usage cost includes the $99 base fee and the marginal credit tiers (price source in the script header, fetched 2026-12-25,
not rechecked in Sprint 4).

| MAU | Geography | Demand | A naive | B Sprint 2 | C Sprint 4 | C vs B | Pro Usage B (USD) | Pro Usage C (USD) |
|---:|---|---|---:|---:|---:|---:|---:|---:|
| 100 | concentrated | typical | 2,940 | 771 | 774 | -0.4 % | 105.94 | 105.97 |
| 100 | concentrated | higher | 8,160 | 1,571 | 1,827 | -16.3 % | 113.14 | 115.44 |
| 100 | dispersed | typical | 2,940 | 2,153 | 2,081 | +3.3 % | 118.38 | 117.73 |
| 100 | dispersed | higher | 8,160 | 5,585 | 5,635 | -0.9 % | 149.26 | 149.72 |
| 1,000 | concentrated | typical | 29,400 | 3,589 | 4,090 | -14.0 % | 131.30 | 135.81 |
| 1,000 | concentrated | higher | 81,600 | 7,006 | 8,132 | -16.1 % | 162.05 | 172.19 |
| 1,000 | dispersed | typical | 29,400 | 18,402 | 18,508 | -0.6 % | 239.41 | 240.05 |
| 1,000 | dispersed | higher | 81,600 | 43,503 | 43,923 | -1.0 % | 390.02 | 392.54 |
| 10,000 | concentrated | typical | 294,000 | 14,342 | 16,404 | -14.4 % | 215.05 | 227.42 |
| 10,000 | concentrated | higher | 816,000 | 23,245 | 23,174 | +0.3 % | 268.47 | 268.04 |
| 10,000 | dispersed | typical | 294,000 | 107,593 | 109,815 | -2.1 % | 736.59 | 738.82 |
| 10,000 | dispersed | higher | 816,000 | 217,227 | 226,476 | -4.3 % | 846.23 | 855.48 |
| 100,000 | concentrated | typical | 2,940,000 | 38,840 | 41,386 | -6.6 % | 362.04 | 377.32 |
| 100,000 | concentrated | higher | 8,160,000 | 48,261 | 49,647 | -2.9 % | 418.57 | 426.88 |
| 100,000 | dispersed | typical | 2,940,000 | 533,533 | 564,931 | -5.9 % | 1,162.53 | 1,193.93 |
| 100,000 | dispersed | higher | 8,160,000 | 1,001,888 | 1,084,648 | -8.3 % | 1,630.89 | 1,713.65 |

Reading the table:

- Shared caching (A to B) is the large saving: 74 % to 99 % in concentrated traffic and 29 % to 87 % in dispersed traffic
  (A to C, all rows). Sprint 4 does not change that part.
- C costs more than B in 14 of 16 rows. The extra cost is Quiet Nearby enrichment: B's three attempts include
  cooldown no-ops that cost nothing, while C's three slots are real calls. C gives the better answer: at 1,000 MAU,
  typical, concentrated, C finds a low alternative for 57 % of Quiet Nearby requests, against 11 % for B (credits per
  Quiet Nearby request 2.16 against 1.13). The founder approved the rule (S4-D1, 2026-12-27).
- In dispersed traffic, C and B find a low alternative about equally often (about 17 %). Few alternatives are cached.

Sensitivities (one parameter changed at a time; typical demand, steady month, 1,000 MAU; credits per month):

| Parameter | Value | B Sprint 2 | C Sprint 4 | Note |
|---|---|---:|---:|---|
| Base | — | 3,589 (conc.) / 18,402 (disp.) | 4,090 / 18,508 | |
| Sprint 2 app carousel calls | 3 demand calls per hero call | 4,638 / 28,997 | unchanged | Removed by Sprint 4 (task B-3, `fetch=cache`) |
| Quiet Nearby requests per user | 0 | 3,161 / 14,455 | 3,161 / 14,455 | B and C agree without Quiet Nearby |
| Quiet Nearby requests per user | 3 | 4,448 | 5,594 (7,109 without early stop) | Early stop saves about 21 % here |
| Live data share | 10 % / 60 % | 3,477 / 3,885 | 4,305 / 4,050 | |
| Provider-supported share | 30 % / 90 % | 2,364 / 4,967 | 2,975 / 5,171 | |
| Negative-cache days | 0 / 90 (30 base) | 5,541 / 3,317 | 5,922 / 3,816 | 0 means unsupported venues are re-matched on every lookup |
| Typical-week refresh | 7 / 30 days (14 base) | 3,768 / 3,418 | 4,274 / 3,903 | Planning figure; retention terms still open |
| Provider timeout share | 5 % | 3,724 | 4,218 | Timeouts charge the reservation |
| Monthly credit cap | 50 % of B steady (1,794) | 1,794 (2,859 calls blocked) | 1,794 (3,425 blocked) | Budget exhaustion; blocked count is provider calls |

Concentrated traffic is shown above. Dispersed values are in the JSON file.

**Infrastructure increment for Sprint 4 (incremental, not total ROVA hosting):**

- New paid resources: none. No new service, database, table, index, queue or job. No migration (head stays `0013`).
- Storage: ledger rows are the only growing BestTime table that scales with calls. At 100,000 MAU, dispersed, higher demand, C
  writes about 0.365 GB of ledger rows per month against 0.335 GB for B (+0.03 GB per month). At the ap-south-1 EBS gp3
  price in § 13.2 ($0.0912 per GB-month, verified 2026-12-25), the extra storage costs about $0.003 per month for each
  month of added ledger. This uses EBS as a proxy: RDS storage prices are not verified (§ 13.2). The shared PostgreSQL
  instance and its backups are already in the Sprint 2 and Sprint 3 estimates and are not counted again here.
- Compute and egress: the extra Quiet Nearby calls are provider calls, not ROVA traffic. Cache-only reads add database
  queries, not new hosting. Their hosting cost is not measured;
  sandbox latency and resource figures are in `crowd-intelligence/BENCHMARK_RESULTS.md`.
- Plan A (credits) and Plan B (no credits): the Sprint 4 increment is the same under both. Provider expenditure is the
  only cost that depends on usage.

## 15. Sprint procedure

**At sprint start (every sprint):**
1. Read this file and § 11 (open founder decisions).
2. List every external service the sprint might add. Each one gets a § 0 entry before work starts.
3. Check § 6 for credit expiry dates within 90 days.

**At sprint end (every sprint), update:**
1. § 4 inventory: new services, changed status.
2. § 13.1: actual resource consumption measured in the sprint (compute-hours, disk, transfer, DB size, CPU
   seconds).
3. § 7 and § 8: new one-time and recurring expenses (with the approval reference).
4. Savings achieved (for example, a service avoided or resized) in § 12.
5. Scaling needs: any § 9 trigger that fired, with the measurement.
6. § 11: outstanding founder decisions.
7. Re-verify prices older than 90 days that the sprint relied on, with the new fetch date.
8. § 16: a short summary entry for the sprint that points to the sections changed above.

The sprint report links the diff of this file.

---

## 16. Sprint updates

### 16.1 Sprint 1 (closed 2026-12-25)

Done by the § 15 procedure. Environment for every measurement: the Kiro sandbox (§ 13.1), not production hardware.

1. **New or changed services (§ 4).** New: the GitHub Actions workflow `docker-timezones.yml` (push/dispatch
   only, no schedule) and timezone-boundary-builder release `2026f` data (ODbL, free). Planned, not created:
   `ROVA-OpenData` on GitHub Releases (927 MiB per weekly release, $0 within GitHub limits). Evaluated, not
   created: Cloudflare R2 (preferred; validated technically). Framework entries: § 12.
2. **Actual resource consumption (§ 13.1).** B-33 refresh of 10 extracts: 35.93 GB downloaded, ≥ 3.09 importer
   CPU-hours, 2.84 wall hours of wrapper invocations, peak RSS 3.53 GB, peak temporary disk 12.72 GB, peak
   staging 8.63 GB. Development database 4.79 GB (3.06 GB after restore), dump 1.80 GB. GitHub Actions since
   2026-12-24: 6 runs, 15.8–19 min. Kiro sandbox: no ROVA-billed infrastructure cost, as reported; Kiro usage
   credits are not tracked here (§ 11 flag).
3. **One-time and recurring expenses (§ 7, § 8).** One-time: none incurred. Recurring: **$0/month actual**;
   nothing is provisioned. GitHub Actions: $0 if the account is on GitHub Free (2,000 min/month); the plan is
   not recorded. New recurring costs: none.
4. **Savings (§ 12).** No NAT gateway in the Plan A design (≈ $37/month avoided). R2 instead of S3 for map
   delivery avoids ≈ $32–419/month of egress at 10,000–100,000 MAU. The sizing kept the refresh instance at
   `m7g.large` (no upsizing) and lowered the Plan A refresh estimate from $0.7–2.8 to $0.6–1.1/month (Mumbai).
   Open data on GitHub Releases instead of object storage: $0. The full refresh ran in the approved sandbox at
   no cost instead of a temporary VM.
5. **Scaling needs (§ 9).** No trigger fired: refresh runs stayed far below 4 h (US 1.0 h on the sandbox), peak
   RSS is 41 % of 8 GiB, nearby P95 during a refresh stayed below 200 ms (maximum 168.5 ms) with 0 errors, and
   spend is $0. One new trigger was added (API latency during a refresh). Operational follow-up: set
   `--max-extracts 3` before the 12 non-India extracts fall due together (§ 13.3 A).
6. **Outstanding founder decisions (§ 11).** AWS account and Activate status; Plan A activation; the B-07
   production host (still not operational) and B-32 refresh host; the Cloudflare account and R2 checkout;
   `ROVA-OpenData` publication and its public contact e-mail; whether Kiro credits are tracked. Outside
   infrastructure: the ODbL legal review and the DPDP advice.
7. **Prices.** All prices the sprint relied on were fetched on 2026-12-25 (none is older than 90 days). Added at
   sprint end: nine EC2 sizing rows (feed publication 2026-12-24), ap-south-1 internet egress $0.1093/GB (from the
   R2 evaluation), R2 conditions, and the GitHub Actions included-compute table (re-fetched).

### 16.2 Sprint 2 (2026-12-26, BestTime integration)

Environment: Kiro sandbox (not production hardware). Real provider requests only by the coordinating agent.

1. **New or changed services (§ 4).** New: BestTime.app (free credits; framework entry: § 0 answered in
   `docs/backend/besttime/README.md` § 1: needed for crowd data where ROVA has none; no free alternative with
   comparable coverage; free credits then Pro Usage; lock-in limited to the adapter and `besttime_*` tables; fallback
   = ROVA's own crowd engine and honest `unavailable`). No new infrastructure; Redis not required.
2. **Actual resource consumption (§ 13.1).** BestTime: **71 forecast-bucket credits and 1 query credit** (provider
   balance 10,000/10,000 → 9,929/9,999). Smoke test 9 + 1 (cap 10 + 10); coverage sample 62 (ledger estimate 66;
   the difference is a conservatively counted timeout and rounding). Real requests: 5 + 2 smoke, 30 forecasts and 10 live
   in the sample. Sandbox: PostgreSQL rebuilt from Geofabrik (Sprint 1 dump not available in this sandbox):
   14 countries, 1,199,216 active venues, new dump ≈ 1.8 GB kept outside git
   (`PRODUCTION_REPRODUCIBILITY.md`, "Kiro Cloud sandbox restore").
3. **One-time and recurring expenses (§ 7, § 8).** **$0 actual.** No subscription, coupon or purchase.
   Projected BestTime recurring costs: § 14.1.
4. **Savings (§ 12).** Simulated on the 100-MAU database replay through the real code (mocked provider, 8 seeds):
   226-528 credits instead of 2,220 naive (concentrated, 76-90 % saved) and 907-1,007 (dispersed, 55-59 %). 100 concurrent requests for one
   uncached venue: 1 forecast + 1 live (tested). Real credits saved during development: all automated, concurrency
   and load tests used mocks (0 credits).
5. **Scaling needs (§ 9).** No trigger fired. Three BestTime triggers added.
6. **Closure review (2026-12-26).** Reconciled per operation: live charged to the forecast bucket; documentation
   differences (week query charged within one day, open-venue live without data apparently free, a client
   timeout charged 1) recorded in `besttime/SPRINT2_REPORT.md` § 2.4. No further real requests.
7. **Founder decisions 2026-12-26.** Backup in private `ROVA-DEV-DATA` (repository created and private; asset upload pending a repository-scoped token; restore verified
   from the verified dump: identical checksums, 152 s); Quiet Nearby cap of 12 credits per uncached request (modelled
   in § 14.1: 0.1-8.8 credits per request on average). *(Superseded for the backup by item 9.)*
8. **Outstanding founder decisions (§ 11).** BestTime paid plan choice (after free credits), coupon scope and
   redemption, sending the clarification e-mail, raising ROVA credit limits beyond the Sprint 2 allowance, and the Android `fetch=demand` update (Kiro Local).
9. **Catalogue baseline rebuild and upload (2026-12-26, founder-approved).** The dump of item 7 was lost with its
   sandbox before upload. Rebuilt in one Kiro Cloud session at $0:
   - 13 Geofabrik extracts (14 countries), 40,223,141,578 bytes in about 15 minutes. No local extracts existed to
     reuse.
   - Imports totalled 5,824 s for the successful runs (`venues/catalogue_baseline/rebuild_2026-12-26.json`).
   - Dump 1,763,946,338 bytes; upload and re-download 130 s; restore test of the downloaded copy 176 s.
   - Peak sandbox disk: about 38 GB of extracts, plus the database, plus 2 × 1.64 GiB of dump copies.
   - **0 BestTime credits** (BestTime disabled; no request). No paid infrastructure, no new service. GitHub
     release storage $0.
   - Release `catalogue-2026-12-26` in the private `ROVA-DEV-DATA` is published. The write token should be revoked
     and replaced by a read-only token.
   - Afterwards, the local dumps and the 38 GB of extracts were deleted, once the release had been re-verified.
     The release is now the only copy and the canonical development baseline. New sessions restore it before any
     re-import.
   - Credentials exposed in the session's tool output were rotated by the founder, at no cost
     (`security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md`). No BestTime request was made, and no past forecast
     is recreated.

### 16.3 Sprint 3 (2026-12-26, automatic venue presence)

Environment: Kiro sandbox (not production hardware). No BestTime request. No paid service provisioned.

1. **New or changed services (§ 4).** None. Presence uses the existing PostgreSQL/PostGIS, the API and the crowd purge.
   Device geofencing uses Google Play services `GeofencingClient`, already a dependency. No paid geofencing or location
   provider. § 4, § 7 and § 8 are unchanged, because no line item was added.
2. **Actual resource consumption (§ 13.1).** BestTime: 0 credits. Infrastructure: $0. One additive migration (`0012`).
   Measured figures are in § 13.1. Projections are in § 14.2.
3. **Scaling review points (§ 9).** Two rows added: presence submissions above 10 per second at peak, and cell requests
   above 1 per second at peak. Both are projections, not measured thresholds.
4. **Approvals (§ 11).** Plan choice (B-07) unchanged. Sprint 3 adds the approval row for B-29, B-36, B-37 and B-38.
5. **Open.** The secret-rotation code (`rotate_contributor_secret`, `backend/app/domains/users/location.py`) and the
   runbook `docs/backend/geofencing/SECRET_ROTATION.md` exist on this branch. The purge is not priced: it deletes
   transient rows only. The 100,000-user host rows are now priced in § 14.3.

### 16.4 Sprint 3 closure (2026-12-26, directive section 7)

Environment: Kiro sandbox and this repository only. No provisioning, no charge, no BestTime request. The only external
calls were official price pages (§ 14.3.9).

1. **New or changed services (§ 4).** None. No line item was added. Presence and geofence work runs on the API and
   PostgreSQL already in § 1. The PR #6 rows (§ 4 `ROVA-DEV-DATA`, § 7 catalogue storage, § 8 decisions, § 16.2 items
   7 and 9) are unchanged.
2. **Actual resource consumption (§ 13.1).** No new measurement in this step. Per-request inputs come from
   `closure/benchmarks.md`. The § 14.3 figures are planning values from the model in § 14.3.10.
3. **One-time and recurring expenses (§ 7, § 8).** No change to actual spend ($0). Planning totals (§ 14.3.5):
   Plan A before credits $56.05 to $56.54 at 100 and 1,000 MAU, $101.45 to $101.94 at 10,000 and $314.90 to $331.67
   at 100,000. Plan B cash $69.50, $69.60 and $188.86 at the same tiers. Plan A after credits is $0 cash while a credit
   balance covers the gross figure. No credit is assumed.
4. **Savings (§ 12).** Compressed geofence responses save about $42 a month at 100,000 MAU against the uncompressed
   densest-cell case (§ 14.3.8).
5. **Scaling needs (§ 9).** At 100,000 MAU the geofence trigger (more than 1 request per second at peak) is reached:
   1.9 per second typical, 5.7 high-demand. The presence trigger (more than 10 per second at peak) is reached at
   high-demand use: 27.4 per second. Both are review points. The modelled peak CPU is 1.2 to 2.6 cores.
6. **Outstanding founder decisions (§ 11).** Backup location and retention (new row); the AWS account and Activate
   status; the production host (B-07). Mumbai prices for the Application Load Balancer and Lightsail are to be read on
   the consoles before any purchase.
7. **Prices.** Re-checked on 2026-12-26 from official pages: public IPv4, Lightsail, ALB (US East rates), R2 and the
   100 GB transfer allowance. Feed rows are carried from 2026-12-25, with the same feed publication (§ 14.3.9).

### 16.5 Sprint 4 (2026-12-26, crowd intelligence, implemented on branch, not merged)

1. **New paid resources: none.** No service, database, queue, job or migration. Head stays `0013`.
2. **BestTime (simulated, § 14.4).** The frozen Sprint 4 rules spend more than Sprint 2 in 14 of 16 simulated rows (up to 16 %),
   mainly on Quiet Nearby enrichment, and find low alternatives more often in concentrated traffic. The Sprint 2 Android
   carousel calls are the largest avoidable cost, and Sprint 4 removes them. The founder approved the slot rule (S4-D1, 2026-12-27).
3. **Storage.** At 100,000 MAU, ledger growth rises by about 0.03 GB a month (C against B). Cost under EBS proxy price: about $0.003
   per month for each month of added ledger. RDS prices are not verified.
4. **Projections and sandbox benchmarks.** Projections are in `crowd-intelligence/COST_RESULTS_SPRINT4.md`. Sandbox benchmark
   results are in `crowd-intelligence/BENCHMARK_RESULTS.md` (mock provider, measured locally). No BestTime credit was used.

### 16.6 Backend P0 batch (2026-12-29, branch `backend/p0-connection-lifecycle`, not merged)

* **Services:** none added. PostgreSQL 16.10 + PostGIS 3.4.3 and py-spy were installed in the sandbox only (founder
  authorization 2026-12-29). No paid call, account or cloud resource. BestTime: 0 requests, 0 credits (mock provider).
* **Measured resource use (sandbox):** API worker RSS 152-172 MB; 1 worker saturates one CPU at about 100 req/s on the
  crowd mix, 2 workers 110-165 req/s; peak database connections 21 (1 worker) and 41 (2 workers). Details:
  `docs/backend/performance/P0_BATCH_2026-12-29.md`.
* **Sizing (estimate):** with the venue refresh on a temporary instance, 2 vCPU / 8 GiB suffices (≈ 5.2 GB needed);
  16 GiB is justified only when the refresh runs on the API host. Difference ≈ $13/month at § 14.3.5 prices.
* **Scaling triggers added:** pool checkout wait p95 > 5 ms or any `service_busy` 503 at normal load; search mean time
  > 100 ms in `pg_stat_statements`; `besttime_unreconciled_holds` > 0.
* **Expenses:** none.

### 16.7 Backend batch 2 (2026-12-29, branch `backend/perf-batch2`, not merged)

* **Services:** none added. BestTime: 0 requests, 0 credits.
* **Measured (sandbox):** API CPU per request −35 to −40 % on the crowd mix (≈ 6 ms), −21 % on the read mix
  (≈ 15 ms); 1 worker serves 155-173 req/s of the crowd mix. Search dominates database CPU (≈ 0.29 s per search).
  Details: `docs/backend/performance/BATCH2_2026-12-29.md`.
* **Sizing:** launch layout 2 vCPU / 8 GiB with the refresh on a temporary instance ≈ $56.8-57.8/month including
  snapshots (§ 11 of the batch 2 report), against ≈ $70.3-70.8 for 16 GiB with the refresh on the host. Upgrade
  triggers listed there.
* **Expenses:** none.

### 16.8 Backend batch 3 (2026-12-30, branch `backend/perf-batch3`, not merged)

* **Services:** none added. BestTime: 0 requests, 0 credits.
* **Measured (sandbox):** launch request mix ≈ 12-16 ms API and 26-38 ms PostgreSQL CPU per request; PostgreSQL
  saturates first. gzip cuts transfer 82 % with no measurable API CPU change. Details:
  `docs/backend/performance/BATCH3_2026-12-30.md`.
* **Sizing:** 2 vCPU / 8 GiB remains the launch recommendation (memory headroom ≈ 1.5-2 GB, estimate), good to about
  5,000 DAU at the modelled holiday peak; the first upgrade is CPU (4 vCPU, ≈ $98/month), not memory.
* **Storage:** migration 0017 adds a 131 MB index to the catalogue.
* **Expenses:** none.

