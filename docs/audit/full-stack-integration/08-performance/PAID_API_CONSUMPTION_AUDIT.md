# Paid API consumption audit (Agent H)

Snapshot `21b66d1`. **No paid provider was called.** All provider behaviour below was observed with the repository's own fake BestTime clients (`backend/tests/besttime/test_service.py` `FakeClient`, `PerVenueClient`) installed through `service.set_client()`, against a disposable PostGIS database, with the real BestTime base URL replaced by a closed local port (TEST-4000 to TEST-4011). "Credits" are the ledger's counted credits for fake calls, using the repository's cost table, not money spent.

## 1. Paid providers in the code

| Provider | Paid? | Called from | Can a user action trigger it? |
|---|---|---|---|
| BestTime (crowd forecasts and live busyness) | Yes, credits (free credits first, `INFRASTRUCTURE_COST_POLICY.md:406-408`) | only `besttime.service.ensure_fresh()` (`service.py:941`), reached from `GET /crowds/conditions?fetch=demand` (one id), `GET /crowds/typical-week?fetch=demand`, `GET /quiet-nearby?destination_id&fetch=demand`, and the disabled proactive job | Yes, on demand only |
| Google Play Developer API, FCM, S3/R2 | account or metered | billing verification, push, storage | not on read paths audited here |
| Wikidata / Wikimedia Commons (photo enrichment) | free public | admin-queued ingestion job, disabled (`ROVA_WIKIDATA_INGESTION_ENABLED=false`, `discovery/ingestion.py:1-8,322-325`) | No. App photo loads go straight from the device to the stored photo URL; no server photo lookup happens at request time |
| MapTiler (Android satellite layer) | metered | Android map style | Not analysed at runtime (needs a device); no server involvement |

## 2. Guardrails that exist (verified)

| Guardrail | Where | Verified by |
|---|---|---|
| Lists, maps, search, carousel and Quiet Nearby without a selected destination read the cache only | `crowds/router.py:145-169,434-449`; `engine.conditions_for` | TEST-4009: 15 non-demand reads with the provider enabled, 0 calls |
| `fetch=demand` accepted for exactly one destination | `router.py:162-168` | Agent E TEST-2502; repository test `test_demand_requires_single_destination` |
| Shared cache per venue and hour; single flight across requests and processes | `service.py:286-372` | TEST-4007 (8 users, 1 + 1 calls), TEST-4010 (duplicates, 1 + 1), repository test with 100 concurrent requests |
| Quiet Nearby: one provider run per origin per local hour; at most 12 credits per run; stops at the first quiet alternative | `router.py:470-509`, `service.py:1014-1024,1058-1079` | TEST-4001 (3 refreshes in the hour: 0 calls), TEST-4006 (8 calls = 12 credits cap) |
| Hard credit budget in PostgreSQL (daily, monthly, total), reserved before each call | `credits.py`, `config.py:128-133` | TEST-4003 (stops at 50 credits) |
| Per-user (30/day) and per-IP (30/hour) billable-trigger limits | `service.py:588-600`, `config.py:135-136` | TEST-4002 (request_limited after 15 venues) |
| Cooldowns: unsupported/ambiguous venue 30 days, failed call 30 min per venue, circuit breaker after 5 failures for 300 s | `service.py:111-136,450-466,941-972` | TEST-4004 |
| Typically-closed hour: no live call | `service.py:990-1004` | repository test `test_closed_hour_skips_live_request` |
| Provider disabled unless enabled with both keys | `service.py:84-90` | P0 TEST-002, Agent E |

## 3. Can a paid lookup be triggered by …

| Trigger | Answer | Evidence |
|---|---|---|
| **Prefetching** | **No.** Every prefetch (Quiet Nearby carousel pages, Hidden Gems next page, list pagination, photo fan-out) is cache-only, and the server ignores `fetch=demand` without a selected destination | `QuietNearbyViewModel.kt:187,243`; TEST-4009, TEST-4001 |
| **Recomposition** | **No.** Demand requests are made from ViewModel `init`, `refresh()` and `retry()`, never from a composable or `LaunchedEffect` | `QuietNearbyViewModel.kt:152-185`; `CrowdInsightsViewModel.kt:89-99,145-154` (static) |
| **Navigation** | **Yes, bounded.** Each new Quiet Nearby ViewModel sends demand on its first load (first tab visit, after process death); each crowd-sheet open sends demand. Returning to a retained tab does not. Server cost: at most one run per origin per hour (Quiet Nearby) and one live call per venue per local hour (crowd sheet) | FINDING-524 (Agent A); TEST-4001: 3 sheet opens in the hour, 0 calls after the first |
| **Refresh** | **Yes, bounded.** Every Quiet Nearby pull-to-refresh and retry sends demand; the hourly marker makes repeats free within the hour | TEST-4001 (0 calls for 3 refreshes; 4 credits after the hour changed) |
| **Duplicates** | **No extra calls.** Sequential and concurrent duplicates: 1 forecast_new + 1 live | TEST-4010 |
| **Automatic retries** | **No extra calls.** The app has no automatic retry loop for demand; OkHttp's `retryOnConnectionFailure` resend is absorbed by single flight and the cache; the proactive job (disabled) stops on budget or outage | `RovaHttpClients.kt:44`; TEST-4010; `workers/tasks.py:126-143` |
| **Simultaneous users** | **One call per venue**, shared by all users. The shared budget is also shared: once it is used up, every user gets `budget_limited` | TEST-4007; TEST-4003; FINDING-4001 |
| **Failed requests** | **Yes, bounded.** A call that times out after sending is counted at its full reservation (conservative); a server error is free. After one failure the venue is in a 30-minute backoff; after 5 failures the circuit opens | TEST-4004: forecast error 6 requests → 1 call; live timeout → 1 call counted 1 credit, 5 retries → 0 calls; 8 failing venues → 5 calls |
| **Photo enrichment** | **No paid call.** Photo enrichment is the free Wikidata/Commons job, admin-queued and disabled; request-time photo handling makes no outbound call | `discovery/ingestion.py`; `admin/router.py:690-712` |
| **Anonymous callers** | **Yes.** `fetch=demand` works without sign-in and spends the shared budget | FINDING-1010 (Agent B, TEST-1024); per-IP limit can be bypassed with `X-Forwarded-For` in the shipped container (FINDING-1011) |
| **Typical-week screen** | Android never calls `GET /crowds/typical-week` (no screen); if a screen is added, `fetch=demand` costs a forecast (TEST-4009: 1 forecast_new) | Agent A API_REQUIREMENTS |

## 4. Paid-API consumption risks

| # | Risk | Status | Finding |
|---|---|---|---|
| 1 | Anonymous callers can trigger paid lookups and drain the shared budget | open | FINDING-1010 (P2, Agent B) |
| 2 | Per-IP trigger limit bypass with a forged `X-Forwarded-For` | open | FINDING-1011 (P2, Agent B) |
| 3 | Android sends demand on every Quiet Nearby first load, refresh and retry, and on every crowd-sheet open, with no client-side check of the held value's age | open, bounded by server markers (measured 0 extra calls within the hour) | FINDING-524 (P2, Agent A) |
| 4 | Demand counter counts every request, so one client can make a venue "hot" (matters when typical-week demand or the proactive plan is used) | open, no cost with current app and defaults | FINDING-4002 (P3) |
| 5 | Default limits are a validation allowance: about 15 first-time lookups per user or IP per hour, 16 per day for everyone, about 33 per month | open, product decision | FINDING-4001 (P2) |

Five risks in total: four can cause consumption that is not needed (1-4), and one is a budget-sizing risk that makes crowd data unavailable rather than overspending (5). **No uncontrolled consumption was found**: every path observed stops at the PostgreSQL budget.

Per-process note: the per-user and per-IP trigger counters are in process memory unless Redis is configured (`core/ratelimit.py:67-72`); with several API processes each process allows its own 30. The credit budget itself is global (PostgreSQL advisory lock, `credits.py:1-20`).

## 5. Credit arithmetic (static, from the repository's cost table)

Costs reserved per call (`credits.py:56-59`): forecast_new 2, forecast_refresh 2, live 1, query_week 1; a forecast that BestTime cannot produce is charged 1.

| Action | Credits | Notes |
|---|---|---|
| First crowd-sheet open of an unmapped venue | 3 | forecast_new + live (TEST-4002: 15 venues = 45) |
| Re-open in the same local hour | 0 | TEST-4001, TEST-4005 |
| Re-open in a later hour | 1 | live (TEST-4005) |
| Quiet Nearby demand, nothing cached, no quiet alternative | ≤ 12 | origin + 3 alternatives (TEST-4006) |
| Quiet Nearby demand, cached verified alternative | origin live only | `router.py:493-504` |
| Default daily forecast bucket | 50 | about 16 first-time venues (TEST-4003) |
| Default monthly forecast bucket | 100 | about 33 first-time venues, or 100 hourly live refreshes |

## 6. Recommendations (keep the architecture)

1. Keep the cache-first, demand-only design, the PostgreSQL ledger and the hourly marker. They held in every measured case; replacing them with new infrastructure is not justified.
2. Android: send `fetch=demand` only when the value on screen is missing or past `valid_until`, and render the cache-mode result first (FINDING-524, FINDING-4000).
3. Product owner: decide whether anonymous users may trigger paid lookups (FINDING-1010) and approve launch limits (FINDING-4001).
4. Backend: count hotness by distinct users (FINDING-4002); fix the proxy-header trust (FINDING-1011).
5. If production runs more than one API process, either configure the existing optional Redis rate-limit store or lower the per-process trigger limits accordingly; this is a configuration choice, not new architecture.

## 7. Not verified

- Real BestTime latency, credit charges and live availability (TEST-4016 NOT EXECUTED: forbidden).
- MapTiler usage by the Android map (needs a device).
- Behaviour with several API processes.
