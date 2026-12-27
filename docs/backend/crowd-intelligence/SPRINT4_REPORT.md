# Sprint 4 report: crowd intelligence, data fallback and Quiet Nearby

**Status: implemented on branch `backend/sprint4-crowd-intelligence`, not pushed, not merged.** Base `0a09253` (PR #7).
Pull request, CI results and release gates are recorded in section 17 and in `docs/BLOCKERS.md`.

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
- Venue catalogue: 1,199,311 active venues and 604,905 geofence-eligible venues in the development database,
  migration head `0013`. No migration was added in Sprint 4, and no venue ID was changed.

## 2. New functionality implemented

Implemented on the branch. Commit shas are listed in section 9.

| Area | What changed |
|---|---|
| Contract | Version 0.10.0, additive: `CrowdCondition.typical`, `typically_closed` reason, `fetch` on `GET /quiet-nearby` (section 10). |
| Source selection | `conditions_for` applies the precedence in section 3. A usable cached typical week is attached as `typical` inside an `unavailable` condition. |
| Closed state | A provider reading that says closed gives `closed`. A closed state derived from the cached week gives `typically_closed`, and yields to any unexpired provider reading. |
| Failure handling | Live failure backoff of 30 minutes per venue. Unsupported and ambiguous venues retry only when their query changes or an operator resets them. |
| Quiet Nearby | Cache first. One provider run per origin per local hour. Up to three enrichment slots and a 12-credit runtime cap per request. Early stop. `fetch=cache` makes no provider call. |
| Budget guard | Runtime 12-credit guard counts the origin and all alternatives. Reservations are never refunded. |
| Concurrency | Identical concurrent demands make one retrieval. Concurrent Quiet Nearby requests for one origin reserve at most 12 credits in total. |
| Android | Destination crowd state shows live, typical, closed, typically closed, temporarily unavailable and unavailable as separate labels. Provider data is requested only when one destination sheet opens, or for the Quiet Nearby hero. Carousel prefetch and swipes use `fetch=cache`. |
| Quiet Nearby query | `GET /quiet-nearby` loads its alternatives in one query. Before the fix it ran one query per alternative (section 11). |
| Tooling | `backend/scripts/besttime_cost_projection.py` (Scenarios A, B, C), `backend/scripts/crowd_benchmark.py`, `backend/tests/test_sprint4_regressions.py` (26 tests). |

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

Committed JSON artifacts are small: `cost_projection_sprint4.json` (about 280 KB, full model output) and
`benchmark_results_sprint4.json` (about 9 KB). No database dump, extract or credential is committed.

## 10. API contract changes

Contract **0.9.0 to 0.10.0**, additive. Hash `0acb8b1f8ac86f3469c4068b0c1a9adaedd408fad3c72a54bd4e6b7b2cadb306`.
Operation count stays 78; no operation, enum value or field was removed.

- `CrowdCondition.typical` (`TypicalNow`: `level`, `relative_busyness`, `hour_start`, `valid_until`, `retrieved_at`).
  Set only when `status=unavailable`. Older clients ignore it, and never show it as live.
- `GET /quiet-nearby`: new query parameter `fetch` (`cache` or `demand`, default `demand`). Any other value returns
  422 `validation_failed`.
- Reason `typically_closed`. `closed` now means that the provider's live reading says closed.
- The `retrieved_at` description was corrected in Stage D, and 0.10.0 was republished before any release. The schema did
  not change.
- Synchronised: `contracts/openapi.sha256`, `android/contract/CONTRACT_PIN`, `docs/backend/API_ROUTES.md` (generated),
  `docs/INTEGRATION_MATRIX.md`. `export_openapi.py --check` and `gen_api_docs.py --check` pass.

## 11. Measured benchmarks

**Measured in the development sandbox with a mock provider (300 ms per call, zero BestTime requests).** Full
conditions, tables and reproduce command: [`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md). Raw numbers:
`benchmark_results_sprint4.json`. Database: a clone of the development catalogue, dropped after the run. The
`rova` database still has empty BestTime tables.

| Measure | Result | Target | Outcome |
|---|---|---|---|
| Cached destination crowd state, 1 client | P95 6 ms | under 100 ms | Met |
| Quiet Nearby cache-only, 1 client | P95 146 to 150 ms | under 250 ms | Met |
| 10 to 100 clients, one process shared with the load generator | 81 to 96 req/s; crowd state P95 3.0 to 3.3 s at 100 clients | same targets | Missed from 10 clients |
| Uncached destination, local processing | P95 111 ms | n/a | measured |
| Quiet Nearby enrichment, empty cache, local processing | P95 474 ms; at most 12 credits | n/a | measured |
| 100 identical concurrent destination demands | 2 provider calls | one retrieval | Met |
| 50 identical concurrent Quiet Nearby demands | 8 calls, 12 credits | one run | Met |
| Forecast budget at 0 | 0 provider calls; cached data still served | no calls | Met |
| Errors in traffic phases | None | none | Met |

Single-process queueing explains the miss at 10 clients and above: the app process and the load generator share one
Python event loop. Multi-process and network runs were not measured, so the multi-client targets are open, not failed.

**Fixed during measurement:** `GET /quiet-nearby` issued one query per alternative. Queries per request fell from 25 to
16 (cache-only, 10 alternatives) and from 80 to 71 (on demand, warm neighbourhood). Regression test:
`test_quiet_nearby_query_count_does_not_grow_with_the_number_of_alternatives`. No index or migration was needed.

**Not measured:** more than one server process, network latency, real provider latency, physical devices, and
100,000 concurrent users.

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

Run on `7d6176d`. The tree at `dbb0484` is the same (`dbb0484` is an empty record commit).

| Check | Result | Evidence |
|---|---|---|
| Full backend suite (`pytest -q`, Sprint 1 to 4 regressions, mock provider) | 512 passed, 0 failed, 2 skipped, 2 deselected (perf and live markers) | `.runtime/verify/pytest.log` |
| Catalogue tests (read-only, `ROVA_CATALOGUE_DATABASE_URL`) | 2 passed (the 2 skipped above) | VERIFY.md |
| Sprint 4 regressions (`tests/test_sprint4_regressions.py`, 26 tests) | Included in the full run; passed | VERIFY.md |
| Quiet Nearby query-count fix | Included in the full run | `e465f50` |
| Concurrent and hourly Quiet Nearby tests | Repeated 3 times in Stage D, all passed | CHECKPOINTS.md |
| `ruff check app tests scripts migrations` | Pass | VERIFY.md |
| OpenAPI check and API docs check | Pass, 0.10.0 | VERIFY.md |
| Migrations (`alembic upgrade head`, `alembic check` on a test database) | Pass, no drift, head `0013` | VERIFY.md |
| Android unit tests (`testDebugUnitTest`, `testDemoDebugUnitTest`, `testLiveDebugUnitTest`, `verifyContractPin`) | 833 tests, 0 failures, 3 skipped (`core/maps`: ManifestMappingTest, LocalPlacesTest, StreetGraphTest) | VERIFY.md, `.runtime/verify/android.log` |
| Debug APKs | `app-demo-debug.apk` and `app-live-debug.apk` built | VERIFY.md |
| Cost model reproduction | Sprint 2 rows reproduced exactly (100 MAU concentrated: naive 2,220; B 707 and 602; shared 742) | `cost_projection.json` (Sprint 2), `c558c76` |
| Secret scan over the branch diff | Counts only, recorded in commit a825e81 message | step g-docs |
| Emulator, instrumented, visual, lint, release and private-flavor checks | **Not run** (no emulator or device; see section 16) | VERIFY.md |
| BestTime calls during Sprint 4 | 0. Keys unset for test runs. `besttime_usage`, `besttime_venues` and `besttime_venue_mappings` had 0 rows after the benchmark | VERIFY.md, BENCHMARK_RESULTS.md |

CI on the pull request: not yet run at the time this report was written. Section 17 lists the status.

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

- **Concurrency and scale.** Multi-client latency was measured in one process with an in-process ASGI transport and a
  shared load generator. Targets from 10 clients up are open. Network, multi-process and 100,000-user behaviour is not
  measured.
- **Provider.** The benchmark used a mock provider (300 ms per call). Real latency, 429 behaviour and provider
  availability are not measured. The cost model does not model 429 responses, or closed-hour skips for unknown weeks.
- **Cost model.** It uses a fixed random candidate list per origin, not the real PostGIS ordering. The live-low share
  is an assumption (`--live-low-share`, default 0.33). Typical-week levels are not simulated, and typical-low
  alternatives do not count as early stops. The simulation keeps enriching after a failed provider call, which the
  backend does not do. This affects only the failure-share sensitivity.
- **Quiet Nearby cost.** The frozen slot rule costs more than Sprint 2 in most simulated rows. The founder approved
  this trade-off (S4-D1, 2026-12-27).
- **Quiet Nearby ranking.** `quiet.rank` builds a full summary (places, photos, sources) for up to 200 candidates to read
  their photo URL. This is a probable CPU cost. It was not profiled.
- **Android.** Unit tests and APK builds pass. No emulator, instrumented test, or visual check of the new crowd states on
  the Beach and Mountain themes was run. Fixed-height cards may clip longer labels (BLOCKERS S4-B1).
- **Typical data.** Typical values are usual patterns from the cached week, not live readings, and their accuracy is not
  validated against real visits.
- **Lint.** `app/domains/maps/{packaging,router}.py` failed `ruff format --check`. They were fixed by formatting only, in
  commit `d9c2d9a`, with no code change (the syntax tree is identical). CI does not run that check.
- **Environment and licences.** The Android SDK licence acceptance occurred during this sprint, when the SDK was installed
  in the sandbox. No further external licence terms, commercial agreements or subscriptions have been accepted. Any
  such acceptance needs explicit founder authorization.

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

Pull request and CI: to be recorded by the Stage G steps (g-pr, g-ci). The Android CI workflow status will be stated
only if the repository has one and it has run.
