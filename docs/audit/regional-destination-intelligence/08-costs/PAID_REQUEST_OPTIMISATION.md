# Paid request optimisation (Agent H)

Base `main` at `63bcb0e`, 2026-12-31. `BT/` = `backend/app/domains/crowds/besttime/`, `BE/` = `backend/app/`. Branches
were read with `git show` and `git diff` only. No test that needs PostgreSQL was run (no PostGIS installed in this
sandbox).

## 1. Can 100 users share one paid observation?

**Technically yes, on `main`, for one destination record within one clock hour. Whether BestTime permits it is
not established.** 100 concurrent demands for a destination with no mapping make 1 `forecast_new` and 1 `live`
(3 credits); for a mapped venue, 1 `live`. Later users in the same local hour make none.

Permission: BestTime's public terms and documentation neither permit nor forbid showing one fetched observation to
many users from a shared cache. That it is permitted is a HYPOTHESIS (consistent with display in a functional UI) and
REQUIRES AUTHORISED PROVIDER VALIDATION (`../03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3; clarification
e-mail still unsent, `docs/backend/besttime/SPRINT2_REPORT.md:14`). Every strategy except A in
`REFRESH_STRATEGY_COMPARISON.md` depends on this permission, because users read a shared cache.

If BestTime required one retrieval per user view, strategy A would apply (ESTIMATED, footprint A, typical use):
20,493, 204,930 and 2,049,300 credits a month at 100, 1,000 and 10,000 DAU, or $252, $834 and $2,678 on Pro Usage
(COST-11). On a Pro Venues tier the fee would stay flat ($119 for 100 venues), since forecasts, queries and live are
unlimited for package venues (DOCUMENTED, pricing page), but at 10,000 DAU the assumed-peak load of about 280 requests
a minute is close to BestTime's 300-a-minute limit and heavy, festival and viral use exceed it
(`REFRESH_STRATEGY_COMPARISON.md` section 2). Whether a per-user rule would also allow unlimited Pro Venues calls is
itself unknown. Added in correction round 1 (J-21).

| Mechanism | Code |
|---|---|
| Cache read before anything else; live valid to the end of the clock hour, at most 60 min | `BT/service.py:941-1008`, `498-538` |
| In-process followers await the leader's future | `BT/service.py:333-340` |
| Cross-process: a `besttime_inflight` row (upsert only if expired, TTL 85 s); followers poll up to 25 s, then read the cache; they never pay | `BT/service.py:286-369`; `BE/core/config.py:141` |
| The leader re-reads the cache before paying | `BT/service.py:640-645`, `842-846`, `896-900` |

Evidence: STATICALLY VERIFIED. The repository test `test_hundred_concurrent_requests_one_upstream_call`
(`backend/tests/besttime/test_service.py:232-239`) asserts exactly this but was not run here. ROVA's batch-3 report
records "100 identical demands 2 calls / 3 credits" with a mock provider
(`origin/backend/perf-batch3:docs/backend/performance/BATCH3_2026-12-30.md` § 6; DOCUMENTED, ROVA record).

Exceptions, where 100 users can cause more than one paid call or get nothing:

| Case | Effect | Evidence |
|---|---|---|
| Two catalogue records of one place that are not recognised as aliases | Each pays; the second ends `ambiguous` with no data (BT-003) | `../03-besttime/EXISTING_INTEGRATION_AUDIT.md` § 7 |
| Requests straddle the clock hour (10:59 and 11:00) | Two live calls, by design | `BT/service.py:505-508` |
| The leader hits its own per-user or per-IP trigger limit | Every follower waiting on it gets `request_limited` for that moment (nothing is spent; the next request retries). Still on `perf-batch3` | `BT/service.py:333-340`, `905-906` |
| A forecast runs longer than 25 s | Followers answer `pending`; no second charge | `BT/service.py:353-362` |
| A call times out after sending (`main`) | Full reservation counted; after 30 min the venue may be paid again. #11 holds the venue until a person reconciles | `BT/service.py:450-465`; branch `fix/sprint4-5-validation-defects` |
| Different destinations (the list, map or heatmap) | Cache only, never paid | `BE/domains/crowds/router.py:255-343` |

## 2. The named risks

| Risk | Current handling | Remaining gap | Credit effect |
|---|---|---|---|
| Concurrent users, many viewers of one place | § 1 | Duplicates | None beyond one call per venue-hour |
| Cache stampede at the top of the hour | Single flight per venue; global cap of 8 in flight on #14 (per process 4 on `main`) | None material | – |
| Refresh deduplication and job overlap | Jobs have unique dedupe keys per period (`BE/workers/scheduler.py`), claimed with `FOR UPDATE SKIP LOCKED` (`BE/core/jobs.py`); proactive calls go through the same single flight and cache | A scheduled week refresh (not built) must use the same single flight | – |
| Failed requests | 5xx and connect failures 0 credits; timeouts counted in full; 30 min venue backoff; circuit opens after 5 failures | 401/403/429 charge rule undocumented (BT-005) | Model uses 2 % waste |
| Retry amplification | The adapter retries only after a connect failure (`BT/client.py:474-485`); user retries hit the cache or the backoff | Android retry and pull-to-refresh send `fetch=demand` again; the cache absorbs it | None for mapped, cached venues |
| Location-based prefetching | None: carousel pages and area changes are `fetch=cache` (`QuietNearbyViewModel.kt:163-166`, `318`) | Keep it that way | 0 |
| Automatic Android refresh | First Quiet Nearby load of each ViewModel and every network reconnect send `fetch=demand` for the hero (`QuietNearbyViewModel.kt:163-196`, `core/ui/.../Reconnect.kt:9-16`); a crowd sheet sends one per instance (`CrowdInsightsViewModel.kt:140-148`) | FINDING-524 is real. Server limits make it cheap: one paid Quiet Nearby run per origin per hour, ≤ 12 credits | Removing the alternative lookups lowers B by about 16 % at 100 DAU and 0 % at 10,000 DAU (model, `qn_alt_0`) |
| Cold cache | Mapping plus live per destination on first demand | Day one needs about 234 credits for 54 destinations against a 50 daily cap | See `BUDGET_PROTECTION_AUDIT.md` |
| Expired data | Live ignored; typical week shown as "usually", stale after 35 days, deleted at 60 | Nothing refreshes the week (BT-002), so after 35 to 60 days a mapped venue shows nothing until someone pays for a live call | – |
| Daily budget exhaustion | Ledger refuses before sending; users get cache and `budget_limited` until 00:00 UTC (05:30 IST) or the next month | No priority: the first callers of the day take the budget; a month cap hit early also blocks week refreshes | – |

## 3. Is PostgreSQL enough?

Yes. No case needs Redis, Kafka, Celery or a separate service.

| Need | Existing mechanism | Verdict |
|---|---|---|
| Database-backed freshness | `besttime_venues.live_valid_until`, `week_fetched_at`; mapping `retry_after` | Sufficient |
| Job queue | `jobs` table with `SKIP LOCKED` and dedupe keys | Sufficient for a scheduled week refresh |
| Transactions and coordination | `pg_advisory_xact_lock` in the ledger; `besttime_inflight` upsert | Sufficient |
| Unique refresh jobs | dedupe key `sched:{kind}:{bucket}`; per-venue single flight `week:{venue_id}` | Sufficient |
| Provider budgets | ledger with daily, monthly and total limits | Sufficient for credits; needs a venue-slot count for Pro Venues (below) |
| Request coalescing | single flight | Sufficient |
| Stale-while-revalidate | typical week while live is fetched | Permitted form exists |
| Demand-based priority | `besttime_demand_daily`, `hot` rule | Sufficient |
| Graceful degradation | `unavailable` with reason, never "quiet" | Sufficient |

Load is small: at 10,000 DAU the model gives about 67,500 demand lookups a day, each with one demand-counter write
(`record_demand`, `BT/service.py:541-547`), under 2 writes a second on average. ESTIMATED. ROVA's sandbox benchmark
measured cached crowd reads at P95 below 10 ms with one client and about 90 to 250 requests a second
(`docs/backend/crowd-intelligence/BENCHMARK_RESULTS.md`; DOCUMENTED, ROVA record). Redis is only needed if several
hosts must share rate limits, and #13 already moves the paid-trigger limits into PostgreSQL.

## 4. Optimisations, in order

Each is a recommendation for later implementation; none was made. Savings are model estimates.

| # | Change | Why | Saving or effect | Product decision? |
|---|---|---|---|---|
| 1 | Merge the protections on #11, #13 and #14 before any paid launch | Anonymous paid demand, in-memory limits, per-process circuit (BT-008) | Closes the main abuse and overspend paths | #11 changes anonymous behaviour (already decided in that PR) |
| 2 | Allow paid calls only for the curated launch destinations | With the full catalogue loaded, any of 5,361 MH and BLR records can be paid for; under Pro Venues each new one takes a slot (COST-05) | Keeps the model's bounds true | Yes, defines the footprint |
| 3 | Refresh typical weeks on schedule, every 14 days, mapped venues only | BT-002 | About 140 credits a month at 32 venues; $0 on Pro Venues | No (keeps ROVA's stated lifetimes) |
| 4 | Do not retry a `rejected` match with the same query (BT-011) | Pays again for the same wrong answer | Up to 2 credits per such venue per month | No: aligns code with ADR-B034 |
| 5 | Resolve duplicate records before mapping | BT-003 | Up to 2 credits and one slot per duplicate; also fixes FINDING-3501 | Yes, curation |
| 6 | Followers should not inherit the leader's `request_limited` | § 1 | Better data for concurrent users; no extra cost beyond the one call | No |
| 7 | Android: reconnect and first load read the cache; demand only on an explicit user action | FINDING-524 | Small at scale; reduces anonymous demand and budget burn during cold start | Yes: users would see cached data until they ask |
| 8 | Size `besttime_*_limit` settings from the calculator, with a margin, after the founder approves a plan | COST-03 | Prevents a silent stop on day 2 | Yes: money |
| 9 | Add a monthly distinct-venue counter with a stop before the package limit | Pro Venues slots are not credits | Prevents over-limit behaviour that is undocumented | No |
| 10 | Count Pro CDN cache hits as free only after the balance confirms it | Endpoint availability undocumented | none assumed | No |

Not recommended: Venue Filter or Venue Search for launch (unbounded credit cost,
`../03-besttime/CREDIT_CONSUMPTION_MATRIX.md` § 5); skipping venue types without validation; a shorter negative cache.
