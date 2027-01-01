# Budget protection audit (Agent H)

Base `main` at `63bcb0e`, 2026-12-31. `BT/` = `backend/app/domains/crowds/besttime/`, `BE/` = `backend/app/`. Branches:
#11 `origin/fix/sprint4-5-validation-defects`, #13 `origin/backend/p0-connection-lifecycle`, #14
`origin/backend/perf-batch2`, #15 `origin/backend/perf-batch3` (stacked, none merged). STATICALLY VERIFIED unless said.

**Verdict for API budget readiness: NOT READY.** The hard credit cap works, but the caps cannot carry any launch
(COST-03), no paid plan or written GST and slot answers exist, and the strongest protections are unmerged.
Smallest steps to READY WITH CONDITIONS: (1) founder sets a monthly budget; (2) merge #11, #13, #14; (3) set the
ledger limits from the calculator; (4) restrict paid calls to curated destinations; (5) verify the rotated keys and the
balance.

## 1. Protections

| Protection | `main` | Added on branches | Evidence |
|---|---|---|---|
| Provider off unless enabled and both keys set | yes | – | `BE/core/config.py:107-111`; `BT/service.py:84-90` |
| Reserve before send, under `pg_advisory_xact_lock`; daily, monthly and combined limits | yes | #11 adds venue hold check inside the same lock | `BT/credits.py:159-203` |
| Unknown outcome counts the full reservation; stale reservations expire as unknown after 10 min | yes | #11: venue **held** until a person reconciles; #14: admin holds view and hourly alert | `BT/credits.py:63-73`, `249-264` |
| Budget alerts at 50, 75, 90, 100 % | log line and table only | – | `BT/credits.py:134-156` |
| Admin usage and balance reconcile | yes | #11/#14 reconcile endpoint and script | `BE/domains/admin/router.py:862-886`; `BT/report.py` |
| Per-user (30/day) and per-IP (30/hour) paid-trigger limits | **per process, in memory** | #13 in PostgreSQL; #11 user limit 12/day | `BT/service.py:588-600`; `BE/core/ratelimit.py:27-44`, `80-95` |
| Anonymous callers can trigger paid calls | **yes** | #11: signed-in only (conditions, typical week, Quiet Nearby) | `BE/domains/crowds/router.py:191-203`, `470-481`; #11 `router.py:202`, `247`, `562` |
| Single flight and shared cache | yes | – | `PAID_REQUEST_OPTIMISATION.md` § 1 |
| Upstream concurrency | 4 per process | #14 global 8 | `BT/service.py:137-147`; `BE/core/config.py:112` |
| Circuit breaker | per process | #14 shared through the ledger | `BT/service.py:111-133` |
| Failed venue backoff 30 min; negative cache 30 days; no-live pause 24 h | yes (BT-011 retries rejected matches) | – | `BE/core/config.py:122-127` |
| Quiet Nearby ≤ 12 credits, one paid run per origin per hour | yes | #11 18 s deadline; optional reserved share (off) | `BT/service.py:70`, `1014-1024` |
| Proactive live refresh off | yes | – | `BE/core/config.py:143` |

## 2. Gaps and findings

| Id | Finding | Evidence | Class |
|---|---|---|---|
| COST-03 | Default limits are far below launch need: forecast bucket 50 a day and 100 a month, combined 200. Strategy B at footprint A needs about 760 credits a month at 10 DAU and 2,400 at 100 DAU; one first mapping of 54 destinations alone needs about 86 (108 if all match). The month cap would stop calls on day 2 at 100 DAU. Live and forecasts share the forecast bucket, so live calls can starve mapping and week refresh | `BE/core/config.py:129-133`; `BT/credits.py:11-12`; `calculator/cost_model.js` | STATICALLY VERIFIED / ESTIMATED |
| COST-05 | Any `active` destination can be paid for: there is no curated or footprint allowlist, and Quiet Nearby enriches from the 200 nearest records. With the full catalogue, cost bounds come only from the ledger caps, and under Pro Venues each new venue takes a package slot | `BE/domains/crowds/router.py:191-203`, `470-505`; `../02-geography/REGIONAL_COVERAGE_STRATEGY.md` G3 | STATICALLY VERIFIED |
| COST-06 | The ledger counts credits only. It has no notion of plan, price, GST or distinct venues per month, so it cannot enforce a rupee budget or a Pro Venues limit | `BT/credits.py`, `BT/models.py:115-193` | STATICALLY VERIFIED |
| COST-07 | On `main` an anonymous caller can spend budget, and the only per-caller limit is per-IP in memory. The Docker command trusts forwarded headers from any address (`--forwarded-allow-ips=*`), so without a proxy that overwrites `X-Forwarded-For` the IP key is chosen by the caller. The global ledger is then the only hard stop: an attacker can exhaust a day or month of crowd data, not overspend past the caps | `backend/Dockerfile` CMD; `BE/core/ratelimit.py:80-82`; `BE/domains/crowds/router.py:191-203` | STATICALLY VERIFIED (config); deployment effect HYPOTHESIS |
| COST-08 | Alerts are log lines and rows; nothing notifies a person | `BT/credits.py:134-156`; no alarm is configured (no host, B-07) | STATICALLY VERIFIED |
| COST-09 | A restored database has an empty ledger and no mappings, so limits forget the month's spend and mappings are bought again (BT-012) | `.kiro/steering/rova-backend-rules.md:67-70` | STATICALLY VERIFIED |
| COST-10 | Per-IP limits are shared by all users behind one carrier-grade NAT address, which is common on Indian mobile networks. Only possible paid calls count, so the effect is small | `BT/service.py:596-598` | HYPOTHESIS |

## 3. Exhaustion behaviour

| Event | What users see | Recovery |
|---|---|---|
| Daily cap | Cached values; `budget_limited` for uncached; typical week if still usable | 00:00 UTC (05:30 IST) |
| Monthly cap | Same for the rest of the month; weeks age past 35 days (stale) and 60 (deleted) | 1st of the month, or a founder raises the limit |
| Provider credit balance empty (usage plan: not applicable; free credits: possible) | `provider_outage`-type failures, circuit opens | Purchase (founder approval) |
| Outage or 429 | Circuit open, cached values | `Retry-After` or 5 min |

Missing data is never shown as quiet (`BE/domains/crowds/schemas.py:30`), so exhaustion costs usefulness, not trust.

## 4. Limit settings by budget (recommendation, not applied)

Set credit limits from money, not the reverse: `monthly_total = credits the budget buys` (calculator `budget()`),
`daily = 2 × monthly / 30`. Under Pro Venues credits are not billed for package venues: set generous credit limits
(for example 3 × the model's need) as a runaway guard and add the venue-slot stop (COST-06).

| Budget | Plan assumed | Suggested forecast / total month | Daily forecast |
|---|---|---|---|
| ₹0 (free balance, founder-approved) | none | 300 / 300 | 100 (cold start of 54 venues) |
| ₹5,000 | Basic | ≤ 1,100 / 1,100 (no live) | 100 |
| ₹10,000 ex GST | Pro Venues 50 | 15,000 / 15,000 guard | 800 |
| ₹25,000 | Pro Venues 100 | 20,000 / 20,000 guard | 1,000 |

Each row needs founder approval before any key is used (`.kiro/steering/rova-backend-rules.md`).
