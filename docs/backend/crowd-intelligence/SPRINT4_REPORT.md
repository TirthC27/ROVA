# Sprint 4 report: crowd intelligence, data fallback and Quiet Nearby

**Status: technically complete (Sprint 4 closure), merged into `main` as `4162975` (PR #8).** S4-D1 approved by the founder
on 2026-12-27. Base `0a09253` (PR #7). Commits, CI results and the closure record are in section 18. Release gates in
section 17 and `docs/BLOCKERS.md` remain open.

Founder follow-up (S4-D1 approved on 2026-12-27; query reduction, multi-worker benchmark and recommendation-efficiency
summary) is recorded in sections 2, 5, 11 to 13 and 16 to 17.

Labels used below:

- **Implemented**: code and tests are committed on the branch.
- **Measured**: taken from a run in the development sandbox with a mock provider.
- **Simulated**: produced by the cost model from assumed demand. Not customer traffic.
- **Projected**: monthly figures derived from the simulation with the published BestTime price formula.
- **Externally blocked**: needs a founder, legal, provider, device or production decision.

This report is the single place that lists the Sprint 4 rules and results. ADR-B034 records the decision, and the
other documents link here instead of repeating it.

## 1. Existing functionality reused

Implemented before Sprint 4 and kept unchanged unless section 2 says otherwise:

- BestTime adapter, shared venue cache (`besttime_venues`), venue mappings, single-flight markers
  (`besttime_inflight`) and the PostgreSQL credit ledger (`besttime_usage`). Sprint 2 design:
  [`../besttime/README.md`](../besttime/README.md).
- `GET /crowds/conditions` (`fetch=cache|demand`), `GET /crowds/typical-week`, `GET /quiet-nearby`, heatmap
  `provider_cells`. `conditions_for` is the single source selector.
- First-party presence, venue geofences and heartbeat from Sprint 3:
  [`../geofencing/SPRINT3_REPORT.md`](../geofencing/SPRINT3_REPORT.md).
- Free and Plus entitlements: typical week is free, crowd predictions are Plus (`403 plus_required`).
- Daily and monthly credit limits, the 30 triggers per user per day, the 30 per IP per hour, and advisory-lock
  reservations. No limit was raised.
- Stack: FastAPI, PostgreSQL with PostGIS, SQLAlchemy, Pydantic, Compose, Kotlin and Compose on Android. No new
  service, database, queue or Redis dependency.
- Venue catalogue: 1,199,311 active venues, 604,905 flagged eligible for automatic geofences and 581,922 served (the 2,500 m radius cap removes 22,983; Sprint 4.5 DEF-07),
  migration head `0013`. No migration was added in Sprint 4, and no venue ID was changed.

## 2. New functionality implemented

Implemented on the branch. Commit shas are listed in section 9.

| Area | What changed |
|---|---|
| Contract | Version 0.11.0. 0.10.0 added `CrowdCondition.typical`, the `typically_closed` reason and `fetch` on `GET /quiet-nearby`; 0.11.0 makes that `fetch` default to `cache` (section 10). |
| Source selection | `conditions_for` applies the precedence in section 3. A usable cached typical week is attached as `typical` inside an `unavailable` condition. |
| Closed state | A provider reading that says closed gives `closed`. A closed state derived from the cached week gives `typically_closed`, and yields to any unexpired provider reading. |
| Failure handling | Live failure backoff of 30 minutes per venue. Unsupported and ambiguous venues retry only when their query changes or an operator resets them. |
| Quiet Nearby | Cache first. One provider run per origin per local hour. Up to three enrichment slots and a 12-credit runtime cap per request. Early stop. `fetch=cache` makes no provider call. |
| Budget guard | Runtime 12-credit guard counts the origin and all alternatives. Reservations are never refunded. |
| Concurrency | Identical concurrent demands make one retrieval. Concurrent Quiet Nearby requests for one origin reserve at most 12 credits in total. |
| Android | Destination crowd state shows live, typical, closed, typically closed, temporarily unavailable and unavailable as separate labels. Provider data is requested only when one destination sheet opens, or for the Quiet Nearby hero. Carousel prefetch and swipes use `fetch=cache`. |
| Quiet Nearby query | `GET /quiet-nearby` loads its alternatives in one query (section 11). Follow-up `5c9d0cb` cut the empty-cache worst case from 180 to 122 statements, with batched reads and one budget statement under the same lock. |
| Tooling | `backend/scripts/besttime_cost_projection.py` (Scenarios A, B, C), `backend/scripts/crowd_benchmark.py`, `backend/tests/test_sprint4_regressions.py` (31 tests; 26 was an earlier count, Sprint 4.5 DEF-24). |

Not implemented: community crowd display on a public endpoint (stays off), any ROVA-generated prediction, any LLM or
machine-learning step, any new provider or paid resource.

## 3. Final crowd-source selection rules

One selector, `conditions_for`, applies these rules in order. The first match wins.

1. An unexpired ROVA row with basis `authorized_source` or `simulated`.
2. A matched venue with an unexpired BestTime live reading: `live`.
3. An unexpired ROVA `rova_contributor_sample` row (legacy path, off by default).
4. A matched venue with an unexpired provider reading that says closed: `closed`.
5. No unexpired provider reading, and the cached week says closed for this venue-local hour: `typically_closed`.
6. A matched venue with a usable cached week and a value above 0 for this local hour: `unavailable`, with `typical`
   attached. Typical data is never returned as `live`.
7. Otherwise `unavailable`, with a reason.

A usable cached week has a matched mapping, `forecast_status=ok`, 7 days of 24 hours, a valid timezone, and a
`week_fetched_at` no older than 35 days. A value of 0 means neither closed nor typical, because it can mean closed.
No source is merged with another, and no weighted score is computed. Community presence stays on its own endpoint.

Source terms in responses: `basis` (`provider_live`, `authorized_source`, `simulated`, `rova_contributor_sample`,
`typical`), `source`, `relative_busyness`, `retrieved_at` and `valid_until`. Each condition has its own `valid_until`.

## 4. Fallback behaviour

- A condition past its `valid_until` is shown as unavailable on every surface. Typical data keeps its own
  `typical.valid_until`.
- A failed provider call never writes zero or a quiet value. The cache keeps its previous content.
- After a failed live call, the same venue gets no new live request for 30 minutes
  (`besttime_temporary_cooldown_minutes`). The 24-hour cooldown after three misses stays.
- When the budget blocks retrieval, cached live and typical data keep being served. A demanded venue with no cached
  data reports `budget_limited`.
- Typical and closed states are labelled as usual patterns, never as live readings.

## 5. Quiet Nearby optimization

- Step 0: one provider run per origin per local hour, reserved through `besttime_inflight`. A cache hit or a blocked
  request does not use up the hour for other users.
- Cache evaluation first. If a low live alternative is already cached, no alternative is enriched.
- Candidates are walked in rank order from a list of up to 30, independent of `limit`. A candidate that cannot make a
  live call (ineligible category, blocked mapping, backoff, unexpired reading, or closed) uses no slot.
- Up to three enrichment slots (`besttime_quiet_nearby_max_enrichments`). Enrichment stops at the first low live
  alternative, at the slot limit, at a budget or provider-disabled stop, or at a failed call of this request.
- Ranking: verified tiers are unchanged. Among unverified alternatives, a typical low level scores above a typical
  moderate or high level, and both score below live data. Typical is never compared with live data or with the origin.
- `fetch=cache` makes no provider call. Only the Quiet Nearby hero sends `fetch=demand`.

**Trade-off (decision S4-D1, approved by the founder on 2026-12-27).** Because a candidate with no possible live call
uses no slot, the three paid slots buy real provider calls. Sprint 2 spent slots on cooldown no-ops that cost nothing.
The simulation shows that this rule costs more credits than Sprint 2 in 14 of 16 rows, and finds a low alternative
more often in concentrated traffic (57 % against 11 % at 1,000 MAU, typical). The founder's decision: keep the current
rule, do not revert to Sprint 2, accept the extra credit use within the existing hard budget controls, and improve
efficiency without reducing recommendation quality. Production credit limits are unchanged. The 3-slot, 12-credit,
cache-first, early-stop, transactional-reservation and cache-only fallback rules all stay.

## 6. Feature-level credit rules

| Action | Provider call allowed |
|---|---|
| Launch, home, Explore, cards, scrolling, map, heatmap, search, nearby lists, geofence cells, presence, background work | No |
| Opening one destination's crowd information (Crowd Insights sheet) | Yes, `fetch=demand`, one venue per open |
| Quiet Nearby hero (first load, pull-to-refresh, retry) | Yes, `fetch=demand` |
| Quiet Nearby carousel prefetch, swipes and area reloads | No, `fetch=cache` |
| Typical week | Through the existing endpoint. Free. No new screen |
| Crowd predictions | Plus only. No provider call (ROVA data only, existing rule) |

Query credits: no flow calls `query_week` or Venue Search. The model keeps query credits at 0 in every scenario.

## 7. Provider credit protection

- Shared cache across all users and processes. Live readings are valid to the end of the venue-local clock hour, capped
  by `besttime_live_max_age_minutes`. Closed readings are kept up to 12 hours. No refresh before the hour ends.
- Typical week: refresh due at 14 days (7 for hot venues), stale at 35 days, purged at 60 days, as before. The 30-day
  figure from the brief is not adopted while BestTime retention terms are open.
- Unsupported venues are re-matched after 30 days, and ambiguous or invalidated venues only when the query changed or an
  operator reset them. Free validated alias reuse stays allowed.
- Budget levels: the 12-credit per-request guard, 3 slots, one run per origin per hour, the existing daily and monthly
  credit limits, and the existing account and IP triggers. Budget exhaustion serves cached data.
- Concurrency: single-flight with a recheck after the lock is acquired. Enrichment calls run sequentially on one
  database session.
- Test evidence: section 13 (regression tests with a fake provider, and the BestTime service tests). Sandbox
  measurements: section 11.

## 8. First-party privacy preservation

Unchanged from Sprint 3: presence, geofencing, consent, the adults-only declaration (`age_18_or_over`), the
10-contributor threshold, the 45-minute expiry, one presence per account, secret rotation, and account deletion.
Presence and geofence endpoints never call the provider. Public community display stays disabled
(`presence_public_enabled=false`, `app/core/config.py`). Community activity appears only as band text
("participating ROVA users") and never as a total footfall figure. Presence regression tests:
`backend/tests/test_sprint4_regressions.py`.

## 9. Actual files changed

Commits on `backend/sprint4-crowd-intelligence` since `0a09253` (55 files, +13,716 / −443 lines, no migration):

| Area | Commits | Files |
|---|---|---|
| Contract 0.10.0 | `e160a4e`, `064d377`, `207326e` | `contracts/openapi.yaml`, `contracts/openapi.sha256`, `android/contract/CONTRACT_PIN`, Android DTOs and mappers |
| Backend logic (Agent A) | `c838267`, `6ed4dff` | `backend/app/domains/crowds/{engine,quiet,router,schemas}.py`, `crowds/besttime/{read,service}.py`, `discovery/service.py`, `app/main.py`, `tests/besttime/test_service.py` |
| Android (Agent B) | `d18e2e2`, `b6152b0`, `a4786e2` | `android/core/{model,network,data,designsystem}` and `android/feature/{quietnearby,destination,wishlist}` |
| Integration | `9c00686`, `6b5629e`, `6174ffa`, `0173bfc`, `fee6989` | merges, regression test completion, `retrieved_at` description, contract republished at 0.10.0, status records |
| Cost model and benchmark (Agent C) | `c558c76`, `26b7b96`, `617f9f1`, `cf51bcd` | `backend/scripts/besttime_cost_projection.py`, `backend/scripts/crowd_benchmark.py`, `backend/tests/test_sprint4_regressions.py` |
| Results (Stage E) | `e465f50`, `e7bd72a`, `658d6be`, `7d6176d` | Quiet Nearby single-query fix, `crowd-intelligence/` benchmark and cost results, JSON artifacts |
| Documentation | `fd9bb8b`, `1d415a5`, and this step's commit | this report, cost policy §14.4 and §16.5, ADR-B034, status, blockers, READMEs |
| Stage F record | `dbb0484` | empty commit recording verification of `7d6176d` |
| Follow-up (founder brief) | `5c9d0cb` query reduction; `f181baa` fetch tests; `42c2408` multi-worker benchmark; `9191e45` cost efficiency tables; `d9c2d9a` map formatting; `2908294` integration record; this step's commit | `crowds/besttime/{credits,service}.py`, `crowds/{quiet,router}.py`, `discovery/service.py`; `tests/test_sprint4_regressions.py`, `tests/test_contract.py`; `CrowdRepositoriesTest.kt`; `scripts/{bench_server,multiworker_bench,multiworker_budget_check,besttime_cost_projection}.py`; `maps/{packaging,router}.py`; `crowd-intelligence/` docs and JSON. No migration, no contract change |

Committed JSON artifacts are small: `cost_projection_sprint4.json` (about 280 KB, full model output) and
`benchmark_results_sprint4.json` (about 9 KB). No database dump, extract or credential is committed.

## 10. API contract changes

Contract **0.9.0 to 0.10.0**, additive. Hash `0acb8b1f8ac86f3469c4068b0c1a9adaedd408fad3c72a54bd4e6b7b2cadb306`.
Operation count stays 78; no operation, enum value or field was removed.

- `CrowdCondition.typical` (`TypicalNow`: `level`, `relative_busyness`, `hour_start`, `valid_until`, `retrieved_at`).
  Set only when `status=unavailable`. Older clients ignore it, and never show it as live.
- `GET /quiet-nearby`: new query parameter `fetch` (`cache` or `demand`, default `demand` in 0.10.0, `cache` since
  0.11.0). Any other value returns 422 `validation_failed`.
- Reason `typically_closed`. `closed` now means that the provider's live reading says closed.
- The `retrieved_at` description was corrected in Stage D, and 0.10.0 was republished before any release. The schema did
  not change.
- Synchronised: `contracts/openapi.sha256`, `android/contract/CONTRACT_PIN`, `docs/backend/API_ROUTES.md` (generated),
  `docs/INTEGRATION_MATRIX.md`. `export_openapi.py --check` and `gen_api_docs.py --check` pass.

Contract **0.10.0 to 0.11.0** (closure, 2026-12-27), a behavioural change. Hash
`1c0c4f33d3bc3774329eb31291e5e0519556d92a4af84151f23236aa36a668aa`. The default of `fetch` on `GET /quiet-nearby`
changed from `demand` to `cache`, so a request without `fetch` can no longer spend BestTime credits. No schema, path or
enum changed.

- Current Android sends `fetch` on every Quiet Nearby call (`demand` for the hero, `cache` otherwise), so its behaviour
  is unchanged.
- Development builds older than Sprint 4, including the demo APK attached to the GitHub release `v0.1.0`, never send
  `fetch`. They keep working, but Quiet Nearby now gives them cached data only, for the hero as well as the carousel.
- Checked on 2026-12-27: the GitHub repository lists no deployments or environments, no production host exists
  (BLOCKERS B-07), the release build has no API base URL, and there is no release signing (A-RELEASE-01).
- Paid enrichment keeps the existing authorization model: these are free endpoints open to signed-out users, limited
  by the per-user and per-IP trigger limits, the 12-credit cap, the hourly marker and the daily and monthly budgets.

## 11. Measured benchmarks

**Measured in the development sandbox with a mock provider (300 ms per call, zero BestTime requests).** Conditions,
tables and reproduce command: [`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md). Raw numbers:
`benchmark_results_sprint4_multiworker.json` (current). The earlier single-process run is kept as a superseded baseline in
`BENCHMARK_RESULTS.md` and `benchmark_results_sprint4.json`.

The current run (follow-up, code `5c9d0cb`, harness `42c2408`) has the load generator in its own process. The API ran
with 1, 2 or 4 uvicorn workers on an 8-vCPU host shared with PostgreSQL 16 and the load generator. Database: a clone of
the development catalogue, dropped after the run. One run per cell.

| Measure (P95, concentrated / dispersed) | 1 worker | 2 workers | 4 workers | Target | Outcome |
|---|---|---|---|---|---|
| Cached crowd state, 1 client | 8 / 7 ms | 7 / 8 ms | 8 / 7 ms | under 100 ms | Met |
| Cache-only Quiet Nearby, 1 client | 165 / 149 ms | 160 / 153 ms | 164 / 157 ms | under 250 ms | Met |
| Cached crowd state, 10 clients | 184 / 189 ms | 175 / 153 ms | 30 / 50 ms | under 100 ms | Met with 4 workers only |
| Cache-only Quiet Nearby, 10 clients | 308 / 294 ms | 280 / 258 ms | 247 / 242 ms | under 250 ms | Met with 4 workers only, little margin |
| Cached crowd state, 50 clients | 1,388 / 1,198 ms | 775 / 448 ms | 302 / 359 ms | under 100 ms | Missed |
| Cache-only Quiet Nearby, 50 clients | 1,677 / 1,188 ms | 1,196 / 835 ms | 585 / 592 ms | under 250 ms | Missed |
| Cached crowd state, 100 clients | 2,998 / 3,056 ms | 1,675 / 1,341 ms | 708 / 2,214 ms | under 100 ms | Missed |
| Cache-only Quiet Nearby, 100 clients | 3,060 / 3,328 ms | 1,965 / 1,590 ms | 1,072 / 2,205 ms | under 250 ms | Missed |
| Requests per second, 1 / 10 / 50 / 100 clients (concentrated) | 57 / 96 / 90 / 92 | 59 / 108 / 116 / 134 | 59 / 246 / 190 / 207 | n/a | n/a |

Measured bottleneck and capacity (details in `BENCHMARK_RESULTS.md`):

- **Cached reads.** One worker is pinned at one CPU from 10 clients up and serves 89 to 100 req/s. Cache-only Quiet Nearby
  costs most of that CPU. It was not profiled.
- **Uneven workers.** Kept-alive connections stay on the worker that accepted them. One 4-worker run split 1,540, 200,
  160 and 100 requests, so multi-worker cells vary by up to 2x between runs.
- **Empty cache (paid path).** The limit is `besttime_max_concurrency=4` per process, not CPU. One worker made 12.4 to 13.0
  provider calls per second at 10 to 100 clients.
- **Resources.** Final run, 100 clients, concentrated: API CPU 99 % (1 worker), 156 % (2 workers), 277 % (4 workers);
  API resident memory about 170 MB, 370 MB and 680 MB; database connections peaked at 20, 40 and 68 (limit 100).
  Load generator at most 37 % of one CPU. Errors: none in any run.
- **Empty-cache latency.** P95 at 1 / 10 / 50 / 100 clients, 1 worker: 2.8 / 6.1 / 27.0 / 32.8 s. With 4 workers:
  2.9 / 3.7 / 10.6 / 24.7 s.

**Query reduction, before and after (1 worker, same harness).** The empty-cache worst request fell from 180 to 122
database statements. Cache-only Quiet Nearby fell from 16 to 11 statements on average, and a cached crowd state read from
4 to 3. Throughput was 5 to 22 % higher after. Median cache-only latency was lower in seven of the eight traffic-by-client
cells. P95 differences are mostly within run-to-run variation. Empty-cache latency is unchanged within noise, because
provider time dominates.

**Fixed earlier:** `GET /quiet-nearby` issued one query per alternative. The fix loads them in one query (queries per
request 25 to 16 cache-only, 80 to 71 on demand). Regression test:
`test_quiet_nearby_query_count_does_not_grow_with_the_number_of_alternatives`.

**Concurrency and budget (multi-worker).** 15 of 15 scenarios passed at 1, 2 and 4 workers. No Quiet Nearby request
exceeded 12 credits. Daily (37), monthly (31) and total monthly (29) limits in the scratch database were filled exactly
and never exceeded. 100 identical demands for one venue made 2 provider calls. The scratch ledger started empty, so the
check does not cover spend carried over from earlier days of a month.

**Not measured:** network latency, real provider latency, a load balancer that spreads requests per request, physical
devices, and 100,000 concurrent users.

## 12. Financial projections

**Simulated and projected, not measured.** Full results for all 16 population, geography and demand rows, savings,
expenditure, hosting increment, cache effectiveness and sensitivities: [`COST_RESULTS_SPRINT4.md`](COST_RESULTS_SPRINT4.md).
Model output: `cost_projection_sprint4.json` (3 seeds per row). Policy tables: `INFRASTRUCTURE_COST_POLICY.md` §14.4 and §16.5.

Scenarios: **A** naive (no shared cache), **B** Sprint 2 as implemented, **C** Sprint 4 as implemented. Steady month,
typical demand, credits per month:

| MAU | Geography | A naive | B Sprint 2 | C Sprint 4 | C saved vs A | C vs B |
|---:|---|---:|---:|---:|---:|---:|
| 1,000 | Concentrated | 29,400 | 3,589 | 4,090 | 86.1 % | −14.0 % |
| 1,000 | Dispersed | 29,400 | 18,402 | 18,508 | 37.0 % | −0.6 % |
| 100,000 | Concentrated | 2,940,000 | 38,840 | 41,386 | 98.6 % | −6.6 % |
| 100,000 | Dispersed | 2,940,000 | 533,533 | 564,931 | 80.8 % | −5.9 % |

A negative value in "C vs B" means C spends more than B.

- Shared caching (A to B and A to C) gives most of the saving. C spends more than B in 14 of 16 rows, by up to 16 %
  (S4-D1, approved by the founder on 2026-12-27). At 1,000 MAU, typical, concentrated traffic, C finds a low alternative for 57 % of Quiet Nearby
  requests, against 11 % for B.
- Recommendation efficiency (simulated; `COST_RESULTS_SPRINT4.md` section 3b). C finds a successful supported
  alternative more often than B in 14 of 16 rows, and its credits per success are lower in 12 of 16. Concentrated traffic
  gains most. Dispersed traffic gains little at 100 and 1,000 MAU. These are relative-activity assumptions, not verified
  visitor headcounts.
- Cost per successful supported recommendation (follow-up summary, `COST_RESULTS_SPRINT4.md` section 3c.2). At 1,000 MAU,
  typical, concentrated traffic, Sprint 4 gives 3.77 credits and $0.034 per success, against 10.71 credits and $0.096 for
  Sprint 2. The query work does not change credits, so these figures stand.
- The largest avoidable cost sits in the Sprint 2 app, not in the server model. Sprint 2 sent one demand
  `/quiet-nearby` per carousel favourite. With three such calls per hero call, B rises by 58 % in dispersed traffic
  (18,402 to 28,997 credits). Sprint 4 removes those calls (section 6).
- Query credits are 0 in every scenario. Provider expenditure uses the BestTime Pro Usage formula with prices recorded
  in the script header (fetched 2026-12-25, not rechecked in Sprint 4). No coupon or startup credit is assumed.
- Infrastructure increment (C over B): no new paid resource, service, table, index, queue or job. Extra ledger storage
  at 100,000 MAU, dispersed, higher demand is about 0.03 GB per month. The projected cost is about $0.003 per month for
  each month of added ledger, using the EBS proxy price (RDS prices not verified). Plan A and Plan B are the same for
  this increment, and their hosting estimates stay in the Sprint 3 closure (INFRASTRUCTURE_COST_POLICY.md §14.3).

## 13. Test results

Sprint 4 checks were run on `7d6176d` (Stage F). The follow-up checks ran at `2908294` (integration) and earlier
follow-up commits, as listed below.

| Check | Result | Evidence |
|---|---|---|
| Full backend suite, `pytest -q -W default -rs --group ingest`, at `2908294` | 517 passed, 0 failed, 2 skipped, 2 deselected (perf and live markers) | Integration record, `2908294` |
| Catalogue tests against the restored `rova` database (the 2 skipped above) | 2 passed | Integration record |
| Sprint 4 regressions, including `test_omitted_fetch_is_cache_only_on_conditions_and_typical_week` (new) | Passed in the full run | `f181baa`, `2908294` |
| Credit ledger and operation cap: concurrent budget, 12-credit cap, hourly and daily/monthly limits | Passed in the full run. Multi-worker check 15 of 15 on `5c9d0cb`. Not rerun at `2908294`, because no application code changed since | `42c2408` |
| Multi-worker budget check at 1, 2 and 4 workers | 15 of 15 scenarios pass | `BENCHMARK_RESULTS.md` |
| `export_openapi.py --check` (contract) | Up to date, 0.10.0 | `2908294` |
| `gen_api_docs.py --check` | `API_ROUTES.md` up to date | `2908294` |
| `ruff check app tests scripts migrations` | Pass | `2908294` |
| `ruff format --check` on the two migrations | Both failed at `2908294`. Formatted in the closure commit after an AST comparison (`ast.dump` identical before and after); `ruff check migrations` passes. CI does not run this check | Closure commit |
| Map files `packaging.py`, `router.py` (formatting only) | Formatted in an isolated commit. Syntax tree identical | `d9c2d9a` |
| Android unit tests after the fetch change | core:data 108, feature:quietnearby 25, core:network 59, core:entitlements 6; 0 failures. Not rerun at `2908294`, because `android/` has not changed since `f181baa` | Follow-up test record |
| Android full suite (Stage F, before the follow-up) | 833 tests, 0 failures, 3 skipped | `VERIFY.md` |
| Emulator, instrumented, visual Beach and Mountain, device, lint, release and private-flavor checks | **Not run** (no emulator or device) | Section 16 |
| BestTime calls and credits during the follow-up | 0 | Mock provider only |

CI results for the pull request and the final branch head are in section 18.

## 14. Kiro model allocation

Models configured in the workflow definition for each step. The platform did not expose verification of actual
routing, so these are configured models, not confirmed ones.

- **claude-haiku-5.5**: setup, a-inventory, c-setup, c-tests, e-cost, g-docs, g-pr.
- **claude-sonnet-5.6**: a-db, a-plan, b-design, b-freeze, c-backend, c-android, d-integrate, e-bench, f-verify, f-fix, g-ci.
- **claude-opus-5.5**: b-review and f-review.

Separate from the workflow list: the Stage C test and documentation agent was assigned a lightweight role with Sonnet
escalation (three escalation items, E1 to E3, were handled at Stage D).

## 15. Actual Kiro credit consumption

Not available. The platform did not expose actual credit consumption for this sprint, so none is recorded.

## 16. Remaining technical limitations

- **Worker count and scale.** The Dockerfile starts one worker. Multi-worker results come from an 8-vCPU host shared with
  PostgreSQL and the load generator. Network latency, real provider latency, production host sizing and 100,000
  concurrent users are not measured. Targets at 10 clients and above are met only with 4 workers (section 11).
- **Per-process limits with more than one worker.** The circuit breaker, the provider concurrency limit and, without
  Redis, the in-memory trigger limits (`besttime_user_daily_triggers`, `besttime_ip_hourly_triggers`) are per process
  (`app/core/ratelimit.py`). With N workers they can be up to N times looser. This comes from the code and was not
  measured. The credit budget, the 12-credit cap and the reservation lock are in PostgreSQL and hold across workers.
  Set `ROVA_REDIS_URL` before running more than one worker. Redis is a cost decision. The cost policy does not price
  multi-worker hosting.
- **Database connections.** Each worker may open 10 + 10 connections. The final run peaked at 68 of PostgreSQL's
  `max_connections=100` (4 workers, 100 clients). An earlier run peaked at 80. Five or more workers at the current pool
  settings could exhaust the database connections.
- **Quiet Nearby query count.** The worst empty-cache request fell from 180 to 122 statements (-32 %), short of the
  50 % target (90). In that request, 76 of the 122 statements belong to the 4 forecast and 4 live paid calls. They are
  the advisory lock, usage sum, reservation, completion, single-flight and leader re-check statements that keep credit
  accounting and concurrency protection intact. Options that would remove about 8, 4 or 3 more (a check-and-insert in
  one statement, `RETURNING` instead of a read-back, batched counters) change accounting or concurrency code for
  little latency gain. They were not taken.
- **Cached-read CPU.** Cache-only Quiet Nearby uses most of one worker's CPU at 10 clients and above. It was not
  profiled.
- **Provider.** The benchmark used a mock provider (300 ms per call). Real latency, 429 behaviour and provider
  availability are not measured. The cost model does not simulate 429 responses or closed-hour skips for unknown weeks.
- **Cost model.** It uses a fixed random candidate list per origin, not the real PostGIS ordering. The live-low share
  is an assumption (`--live-low-share`, default 0.33). Typical-week levels are not simulated, and typical-low
  alternatives do not count as early stops. The simulation keeps enriching after a failed provider call, which the
  backend does not do. This affects only the failure-share sensitivity.
- **Quiet Nearby cost.** The frozen slot rule costs more credits than Sprint 2 in 14 of 16 simulated rows. Credits per
  successful supported recommendation are lower in 12 of 16 rows (`COST_RESULTS_SPRINT4.md` sections 3b and 3c). The
  founder approved this trade-off (S4-D1, 2026-12-27).
- **Quiet Nearby ranking.** Fixed in `5c9d0cb`: `quiet.rank` now reads only the primary photo URL for each candidate
  (`discovery.primary_photos`), instead of building a full summary for up to 200 candidates.
- **Older clients.** A build older than Sprint 4 omits `fetch`. Since contract 0.11.0 that means `cache`, so it cannot
  spend credits and gets no on-demand Quiet Nearby data (section 10).
- **Android.** Unit tests and APK builds pass. No emulator, instrumented test, or visual check of the Beach and Mountain
  crowd states ran. The checks are open items in `PHYSICAL_DEVICE_CHECKLIST.md` (S4-B1). Fixed-height cards may clip
  longer labels.
- **Typical data.** Typical values are usual patterns from the cached week, not live readings, and their accuracy is not
  validated against real visits.
- **Lint.** `app/domains/maps/{packaging,router}.py` were formatted in `d9c2d9a`, with no code change. The two migrations that
  failed `ruff format --check` were formatted in the closure commit with an identical AST.
- **Environment and licences.** The Android SDK licence acceptance occurred during this sprint, when the SDK was installed
  in the sandbox. No further external licence terms, commercial agreements or subscriptions have been accepted. Any such
  acceptance needs explicit founder authorization.
- **Stale wording.** The S4-D1 lines in `INFRASTRUCTURE_COST_POLICY.md` (two places) and `besttime/README.md` were
  corrected in the closure commit. They now record the founder approval of 2026-12-27.

## 17. Remaining external release gates

Sprint 4 closes no Sprint 3 gate (task section 22). These stay open, with their BLOCKERS.md records:

- Physical-device geofence verification (B-35).
- Google Play background-location declaration and data safety review (B-36).
- Privacy disclosure and legal review; adults-only eligibility and age assurance (B-37).
- Founder approval for background release and associated boundaries (B-38).
- Production background-monitoring authorization.
- Hosting selection.
- Credential rotation before production.
- BestTime storage, retention and commercial-use clarifications (S4-B4). The 30-day typical-week figure stays a
  planning target.
- OpenStreetMap publication and licensing approvals, where outstanding.

Sprint 4 items still open:

- S4-D1 is approved (founder, 2026-12-27). The rule stays; efficiency work continues without reducing quality.
- S4-B1: device verification of the Android crowd states.
- S4-B3: public community reporting stays disabled (`presence_public_enabled=false`) until B-37 and B-38 are closed.

Multi-worker operation, before any production change:

- Per-process limits (circuit breaker, provider concurrency, trigger limits) need a decision, such as Redis, with its cost.
- The database connection budget needs a decision (section 16).
- Host sizing for more than one worker has not been priced or approved.

Pull request, CI and the closure record: section 18.

## 18. Sprint 4 closure

- **Decisions.** S4-D1 approved by the founder (2026-12-27). The frozen slot rule and the Quiet Nearby algorithm stay.
  The 32 % empty-cache query reduction is accepted. The original 50 % target is not pursued where that would reduce
  credit-accounting or concurrency protection. No Redis or other new infrastructure was added.
- **Compatibility fix (contract 0.11.0, `88e1c1d`).** An omitted `fetch` on Quiet Nearby is `cache` (cache-only), so it
  cannot spend credits. Explicit `demand` is required for paid enrichment. Current Android always sends `fetch` (`demand` for the hero,
  `cache` for carousel prefetch). Old builds that omit `fetch` (the `v0.1.0` demo APK, and any build before Sprint 4) now
  get cached data only. Regression test: `test_old_carousel_prefetch_without_fetch_consumes_no_credits`.
- **Commits.** All Sprint 4 commits, `761423d` through `7947ffa`, are pushed to `origin/backend/sprint4-crowd-intelligence`.
  PR #8 was merged into `main` as merge commit `4162975c7438836d38c9a3f837f79ca444918c2c` (parents `0a09253` and
  `7947ffa`). The merge tree is identical to the PR head.
- **Final CI** (workflow `backend`; each run success, 518 passed, 2 skipped, 2 deselected):
  - PR head `7947ffa`, pull_request event: run 52096078549.
  - PR head `7947ffa`, push event: run 52096072293.
  - `main` `4162975`, push event: run 52096649738.
  - `docker-timezones` was not triggered. No Android CI workflow exists.
- **CI before the closure.** `761423d`: backend pull-request run 52027434248 and push run 52027404276 both succeeded, each
  with 512 passed, 2 skipped, 2 deselected. `5d47f3e`: both backend CI runs passed.
- **Test record for `88e1c1d`** (as recorded in its commit message, not rerun at closure): backend 518 passed, 2 skipped,
  2 deselected; catalogue tests 2 passed; `export_openapi.py --check` and `gen_api_docs.py --check` pass; Android 833 tests,
  0 failures, 3 skipped.
- **Final query counts** (`.agents/sprint4/followup/QUERY_ANALYSIS.md`, mock provider, same inputs before and after):

  | Path | Before (`761423d`) | After | Change |
  |---|---:|---:|---:|
  | Quiet Nearby, empty cache, worst of 20 requests | 180 | 122 | -32 % |
  | Quiet Nearby, empty cache, average | 144.9 | 99.8 | -31 % |
  | Quiet Nearby, warm neighbourhood | 71 | 36 | -49 % |
  | Quiet Nearby, cache-only | 16 | 11 | -31 % |

  The 50 % target for the worst request (90 statements) is not met. 76 of the 122 statements belong to the paid calls
  (advisory lock, usage sum, reservation, completion, single-flight and leader re-check). Recommendation success and
  spend are unchanged: 11 verified alternatives, 136 provider calls, 204 credits, maximum 12 credits per request.
- **Production worker configuration.** Keep one worker (`backend/Dockerfile` runs uvicorn without `--workers`). Do not
  enable multiple production workers until the circuit breaker, the provider concurrency limit and the in-memory trigger
  limits are shared and validated. Do not provision Redis now. The PostgreSQL credit ledger is unchanged. Evaluate
  additional infrastructure only when measured production traffic shows a need. The 1, 2 and 4-worker benchmark (section 11)
  is capacity-planning evidence, not production deployment authorization.
- **Remaining production scaling limitations.** Section 16: per-process limits with more than one worker (not measured),
  database connections (68 of 100 at peak with 4 workers), host sizing not priced, mock provider only (no real latency or
  429 behaviour), cached-read CPU not profiled, and latency targets at 50 and 100 clients missed at every worker count.
- **Release gates (still open).** Section 17: B-35 physical-device geofence, B-36 Google Play background-location
  declaration, B-37 privacy and legal review and adults-only eligibility, B-38 founder approval for background release,
  production background-monitoring authorization, hosting selection, credential rotation before production, S4-B4 BestTime
  storage and commercial-use clarifications, OpenStreetMap approvals where outstanding, S4-B1 device check of crowd states,
  S4-B3 public reporting disabled, and the Google Play, legal, provider-contract and deployment approvals. Sprint 4 closes
  none of them.
- **Spend during closure.** No real BestTime request and no credit. No paid service or infrastructure purchased.
