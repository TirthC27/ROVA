# Sprint 4 report: crowd intelligence, data fallback and Quiet Nearby

**Status: in progress (draft).** Branch `backend/sprint4-crowd-intelligence`, base `0a09253` (PR #7). This file
follows the section order of the founder brief (task section 20). Each part states what is implemented, measured,
simulated or pending. Nothing here is a measured result unless the table says "measured". Sections marked **pending**
are filled in Stages D to G.

Authoritative design: the Sprint 4 contract freeze (2026-12-26, contract 0.10.0, no migration, head `0013`). It is a
workflow working document and is not committed. ADR-B034 records its decisions, and this report summarises them.

## 1. Existing functionality reused

- BestTime adapter, shared venue cache (`besttime_venues`), venue mappings, single-flight markers and the PostgreSQL
  credit ledger (`besttime_usage`), from Sprint 2 ([`besttime/README.md`](../besttime/README.md)).
- `GET /crowds/conditions` with `fetch=cache|demand`, `GET /crowds/typical-week`, `GET /quiet-nearby`, heatmap
  `provider_cells`, `conditions_for` as the single source selector.
- First-party presence and geofencing from Sprint 3, unchanged ([`../geofencing/SPRINT3_REPORT.md`](../geofencing/SPRINT3_REPORT.md)).
- Free and Plus entitlements as enforced today: typical week free, crowd predictions Plus.
- Existing stack only: FastAPI, PostgreSQL with PostGIS, Pydantic, SQLAlchemy, Compose and Kotlin/Compose on Android.

## 2. New functionality implemented

**Pending.** Stage C prepared the cost model, benchmark script and regression tests. The backend source selection and
Quiet Nearby changes (task A1 to A5) and the Android changes (B-1 to B-6) are not yet committed.

| Item | Owner | State |
|---|---|---|
| Contract 0.10.0 (`TypicalNow`, `CrowdCondition.typical`, `fetch` on quiet-nearby) | Coordinator | Committed (`e160a4e`, `064d377`, `207326e`) |
| Typical-now fallback, cache-derived closed, typically-closed reason | Agent A (A1) | Done (`c838267`) |
| Live failure backoff, retry on changed query, 12-credit runtime guard | Agent A (A2, A3) | Done (`c838267`) |
| Cache-first Quiet Nearby, early stop, `fetch=cache` | Agent A (A4, A5) | Done (`6ed4dff`) |
| Android display states and fetch boundaries | Agent B | Done (`d18e2e2`, `b6152b0`, `a4786e2`) |
| Regression tests (task section 18) | Agent C, coordinator | Pass (26 tests) |
| Cost model Scenarios A, B, C | Agent C | Done (simulated) |
| Benchmarks (task section 16) | Agent C, Stage E | Run (section 11) |

## 3. Final crowd-source selection rules

Defined in the freeze, section 2. One selector, `conditions_for`, with first-match precedence:

1. Unexpired ROVA row with basis `authorized_source` or `simulated`.
2. Matched venue with an unexpired available BestTime live reading: live.
3. Unexpired ROVA `rova_contributor_sample` row (legacy path, off by default).
4. Matched venue with an unexpired provider reading that says closed: closed.
5. No unexpired provider reading, and the cached week says closed this local hour: `typically_closed`.
6. Matched venue with a usable cached week and a value above 0 for this local hour: typical, inside an
   `unavailable` condition.
7. Otherwise unavailable, with a reason.

No source is merged with another, and no weighted score is produced. Community presence stays on its own endpoint.

## 4. Fallback behaviour

- Expired live readings are never shown as current. Typical data expires with its own `valid_until`.
- Failed provider calls never write zero or quiet values. The cache keeps its previous content.
- After a failed live call, the same venue gets no new live request for 30 minutes (`besttime_temporary_cooldown_minutes`).
- When the budget blocks retrieval, cached live and typical data keep being served. A demanded venue without them
  reports `budget_limited`.
- Typical and closed states are labelled as usual patterns, never as live data.

## 5. Quiet Nearby optimization

Per the freeze, section 6:

- One provider run per origin per local hour (marker in `besttime_inflight`).
- Cache evaluation first. If a low live alternative is already cached, no alternative is enriched.
- Up to three enrichment slots. Candidates that cannot make a live call use no slot. Enrichment stops at the first
  low live alternative.
- Runtime 12-credit cap per request, counting the origin and all alternatives, with reservations never refunded.
- `fetch=cache` makes no provider call. Only the hero card of Quiet Nearby sends `fetch=demand`.

**Trade-off found by the simulation.** Under the frozen rule, a skipped candidate uses no slot,
so Sprint 4 spends its three slots on real provider calls, where Sprint 2 spent slots on cooldown no-ops. The
simulated effect is shown in section 12. The coordinator kept the rule (BLOCKERS S4-D1); the founder may reverse it.

## 6. Feature-level credit rules

| Action | Provider call allowed |
|---|---|
| Launch, home, Explore, cards, scrolling, map, heatmap, search, nearby lists, geofence cells, presence, background work | No |
| Opening one destination's crowd information | Yes, `fetch=demand`, once per sheet |
| Quiet Nearby hero (first load, pull-to-refresh, retry) | Yes, `fetch=demand` |
| Quiet Nearby carousel prefetch and swipes | No, `fetch=cache` |
| Typical week on demand | Yes, through the existing endpoint; no new screen |

Query credits: no flow calls `query_week` or Venue Search. The simulation keeps query credits at 0 in every scenario.

## 7. Provider credit protection

- Shared cache across users. Live valid to the end of the venue-local clock hour. Typical week refreshed after 14 days
  (unchanged). Unsupported venues re-matched after 30 days only when the query changed or an operator resets them.
- Budget levels as in the freeze, section 7. The existing 30 triggers per user per day, the 30 per IP per hour,
  the daily and monthly credit limits and the advisory-lock reservations are unchanged. No limit was raised.
- Concurrency: single-flight with a recheck after acquiring the lock. Identical concurrent demands make one retrieval.
- Test status: the regression tests and the BestTime service tests pass with a fake provider (section 13).

## 8. First-party privacy preservation

No change to presence, geofencing, consent, adult gating, the 10-contributor threshold, the 45-minute expiry, one
presence per account, secret rotation or deletion. Public community display stays disabled (`presence_public_enabled=false`).
Presence and geofence endpoints never reach the provider. Community activity is shown only as a band with the words
"participating ROVA users", and never as a total. The presence regression tests are in
`backend/tests/test_sprint4_regressions.py`.

## 9. Actual files changed

Backend logic (`c838267`, `6ed4dff`): `crowds/{engine,quiet,router}.py`, `crowds/besttime/{read,service}.py`,
`discovery/service.py`, `tests/besttime/test_service.py`. Android (`d18e2e2`, `b6152b0`, `a4786e2`): 24 files in
`core/{model,network,data,designsystem}` and `feature/{quietnearby,destination,wishlist}`.

Tests, cost model and scripts (Agent C):

| Commit | Files |
|---|---|
| `c558c76` | `backend/scripts/besttime_cost_projection.py`, `docs/backend/crowd-intelligence/cost_projection_sprint4.json` |
| `26b7b96` | `backend/scripts/crowd_benchmark.py` |
| `cf51bcd` | `backend/tests/test_sprint4_regressions.py` |

Stage D corrected the `CrowdCondition.retrieved_at` description and the regression tests.

## 10. API contract changes

Contract **0.9.0 to 0.10.0**, additive, committed by the coordinator:

- `CrowdCondition.typical` (`TypicalNow`: level, relative_busyness, hour_start, valid_until, retrieved_at), set only
  when `status=unavailable`.
- `fetch` query parameter on `GET /quiet-nearby` (`cache` or `demand`, default `demand`).
- `typically_closed` as a new `reason` value. No new operation, enum or removed field. Operation count stays 78.
- Stage D corrected the `retrieved_at` description and republished 0.10.0 before release (no schema change).
- Synchronised: `openapi.sha256`, `android/contract/CONTRACT_PIN`, `API_ROUTES.md`, `INTEGRATION_MATRIX.md`.

## 11. Measured benchmarks

Measured in the sandbox with a mock provider; details, conditions and the reproduce command are in
[`BENCHMARK_RESULTS.md`](BENCHMARK_RESULTS.md).

- One client: destination crowd state P95 6 ms, cache-only Quiet Nearby P95 146 to 150 ms. Both targets met.
- 10 to 100 clients on one app process: 81 to 96 req/s, and both targets missed because requests queue (at 100
  clients P95 is 3.0 to 3.3 s for crowd state).
- Local processing P95: 111 ms for an uncached destination, 474 ms for Quiet Nearby enrichment on an empty cache.
- Deduplication, the 12-credit cap and budget exhaustion behaved as designed.
- One N+1 query in `GET /quiet-nearby` was found and fixed.

## 12. Financial projections

Simulated, not measured. Full Scenario A, B and C results for every population, geography and demand profile, with
savings, provider expenditure, hosting increment, cache effectiveness and sensitivities: [`COST_RESULTS_SPRINT4.md`](COST_RESULTS_SPRINT4.md).

Source: `cost_projection_sprint4.json`, 3 seeds per row, reproduced with
`python3 backend/scripts/besttime_cost_projection.py --runs 3`. Full tables and the sensitivity analysis:
[`INFRASTRUCTURE_COST_POLICY.md` section 14.4](../INFRASTRUCTURE_COST_POLICY.md).

Summary, steady month, typical demand, 1,000 MAU (credits per month):

| Scenario | Concentrated | Dispersed |
|---|---|---|
| A, naive (per user, no shared cache) | 29,400 | 29,400 |
| B, Sprint 2 (shared cache, demand, budgets) | 3,589 | 18,402 |
| C, Sprint 4 (frozen rules) | 4,090 | 18,508 |

- Against the naive scenario, Scenario C saves 74 % to 99 % of credits in concentrated traffic and 29 % to 87 % in
  dispersed traffic, across all 16 rows. That saving comes from the shared cache, which Sprint 2 already has.
- Scenario C spends more than B in 14 of 16 rows, by 0.4 % to 16.3 %. It spends less in two rows (by 3.3 % and 0.3 %).
  At 1,000 MAU with typical demand, concentrated traffic, C finds a low alternative for 57 % of Quiet Nearby requests,
  against 11 % for B.
- The largest real saving comes from the app, not from the server model. The Sprint 2 Android app sent one
  demand `/quiet-nearby` per carousel favourite. With three such calls per hero call, B rises by 58 % in dispersed
  traffic (18,402 to 28,997 credits). Task B-3 removes those calls.
- Query credits: 0 in all scenarios. Projected provider expenditure is the Pro Usage tier formula, with prices from the
  BestTime pricing page as recorded in the script header (fetched 2026-12-25, not rechecked in Sprint 4). No coupon is
  assumed. No paid resource was provisioned.
- Infrastructure: no new service, table, index or job. Ledger growth for C at 100,000 MAU, dispersed, higher demand, is
  about 0.37 GB per month (ledger rows are kept).

## 13. Test results

| Suite | Result |
|---|---|
| Focused backend suites (BestTime, crowds, presence, geofences, auth, billing, discovery, venue API, engagement, contract, demo live, Sprint 4) | Stage D: 304 passed, 2 skipped. Full suite pending Stage F |
| `test_sprint4_regressions.py` | 25 passed (in the run above) |
| Contract checks (OpenAPI checksum, Android pin) | Done in Stage B (`e160a4e`, `064d377`). Re-run in Stage F |
| Android unit tests (core network, data, designsystem; feature quietnearby, destination, wishlist) | 296 passed (Stage C). `:core:network` rerun after the contract republish: pass |
| Debug APK builds | `:app:assembleDemoDebug` passed (Stage C). Private flavor and release not built |
| Cost model reproduction (Sprint 2 rows) | Pass: identical to `docs/backend/besttime/cost_projection.json` (naive 2,220; B 707 and 602; shared 742 for 100 MAU concentrated) |
| Ruff (scripts and new tests) | Pass |

## 14. Kiro model allocation

The workflow assigns Agent C to the lightweight role (cost model, scripts, documentation) with Sonnet escalation. The
platform does not expose which model served each step, so the actual routing is **not verified**. Escalation items are
listed in CHECKPOINTS.md.

## 15. Actual Kiro credit consumption

Not available from this environment. Not recorded.

## 16. Remaining technical limitations

- The cost model uses a fixed random candidate list per origin, not the real PostGIS ordering. It does not model
  429 responses, closed-hour skips for unknown weeks, or Android carousel behaviour except as a sensitivity.
  The live-low share is an assumption (`--live-low-share`, default 0.33).
- Typical-week levels are not modelled by the simulation. Typical-low alternatives do not count as early stops.
- Unlike the backend, the simulation keeps enriching after a failed provider call. This affects only the
  failure-share sensitivity.
- Concurrency at 100 clients is measured in one process with an in-process ASGI transport. It is not a multi-process
  or network test.

## 17. Remaining external release gates

Unchanged from Sprint 3 and kept open (task section 22; BLOCKERS.md):

- Physical-device geofence verification (B-35).
- Google Play background-location declaration and data safety review (B-36).
- Privacy disclosure and legal review; adults-only eligibility and age assurance (B-37).
- Founder approval for background release and associated boundaries (B-38).
- Production background monitoring authorization; hosting selection; credential rotation before production.
- BestTime storage, retention and commercial-use clarifications. The 30-day typical-week figure stays a planning target.
- OpenStreetMap publication and licensing approvals where outstanding.

Public community reporting stays disabled until the validation and founder or legal decisions above are complete.
