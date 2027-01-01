# Existing ROVA BestTime integration (Agent C)

Audit base `main` at `63bcb0e` (worktree `audit/regional-destination-intelligence`; its only extra commit adds Phase 0
documents, and `git diff 63bcb0e HEAD -- backend contracts` is empty). Paths are relative to the repository root.
Branches were read with `git diff`/`git show` only. Evidence classes: section 24 of the task brief.

This report does not repeat the full-stack integration audit (PR #16). Where one of its findings is touched, the
current source state is stated in section 11.

## 1. What was run

| Check | Command | Result |
|---|---|---|
| Mocked adapter and matcher tests | `python -m pytest --noconftest -p no:cacheprovider -q tests/besttime/test_client.py tests/besttime/test_matching.py` in `backend/`, with dependencies from `uv.lock` installed into the git-ignored scratch folder `.agents/tasks/rova-regional-destination-audit/agent-c/venv` | **67 passed** in 0.71 s (log: `agent-c/pytest_besttime_main.log`) |
| Why `--noconftest` | `backend/tests/conftest.py:138-170` has session-wide autouse fixtures that run Alembic against PostgreSQL on `127.0.0.1:5432` and truncate every table after each test. That is a shared database and port, which this audit may not use. Both test files import only `client`, `matching` and `types`; `test_client.py:1` uses `httpx.MockTransport` against `https://besttime.test`; `test_matching.py:1` is pure functions | Tests ran unchanged; only the database fixtures were skipped |
| Not run | `tests/besttime/test_service.py` (needs PostGIS, `test_service.py:1-3`) and the branch-only tests (`test_ledger_recovery.py`, `test_global_in_flight.py`, and others) | Behaviour that depends on them is STATICALLY VERIFIED only |
| Static profile of the launch catalogue | `agent-c/eligibility_profile.py` runs ROVA's own `matching.build_query` and `UNSUPPORTED_CATEGORIES` over the Phase 0 India extract | Section 8.2 |
| Matcher simulation | `agent-c/matcher_simulation.py`: real catalogue rows against **synthetic** provider venues | `agent-c/matcher_simulation.json`; SIMULATED, not coverage evidence |

`git status` showed no file changed by this agent outside `03-besttime/` and the scratch folder.

## 2. Implemented provider operations

| Operation | Endpoint | Code | Called from service | Ledger reserve |
|---|---|---|---|---|
| `forecast_new` | `POST /forecasts` with name + address | `backend/app/domains/crowds/besttime/client.py:561-568` | `_match` (`service.py:613-755`) | 2 (`credits.py:56`) |
| `forecast_refresh` | `POST /forecasts` with `venue_id` | `client.py:570-573` | `_refresh_week` (`service.py:834-887`) | 2 (`credits.py:57`) |
| `live` | `POST /forecasts/live` with `venue_id` | `client.py:580-586` | `_refresh_live` (`service.py:890-929`) | 1 (`credits.py:58`) |
| `query_week` | `GET /forecasts/week` | `client.py:575-578` | **never** | 1 query (`credits.py:59`) |
| `get_venue` | `GET /venues/{id}` (sent with the private key; the docs' example uses the public key) | `client.py:588-600` | **never** | none |
| `key_status` | `GET /keys/{private key}` | `client.py:545-559` | admin reconcile only (`backend/app/domains/admin/router.py:871-886`) and the coverage script | 0 |

Venue Search, Venue Filter, Venues Update, Collections and the locations catalogue are not implemented
(`docs/backend/besttime/README.md:22`). STATICALLY VERIFIED.

The adapter retries only after a connect failure, so a request that reached BestTime is never sent twice
(`client.py:474-485`). Keys travel as query parameters and are redacted from `httpx`/`httpcore` logs
(`client.py:56-104`). STATICALLY VERIFIED; the redaction and retry rules are covered by the 67 passing tests.

## 3. What can trigger a paid call

Only `service.ensure_fresh()` reaches the provider (`service.py:941-1008`, module docstring `service.py:1-11`).

| Entry point | Condition | Trigger value | Code |
|---|---|---|---|
| `GET /crowds/conditions?fetch=demand` | exactly one `destination_id` (`router.py:163-169`) | `destination_view`, live wanted | `backend/app/domains/crowds/router.py:191-203` |
| `GET /crowds/typical-week?fetch=demand` | one destination | `typical_week`, week wanted, live not wanted | `router.py:234-245` |
| `GET /quiet-nearby?destination_id=…&fetch=demand` | origin given, BestTime configured, the origin's local hour not already claimed | `quiet_nearby`, 12-credit request cap | `router.py:470-509`; `service.py:70`, `1014-1024` |
| Worker `besttime_proactive_live` | `ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED` (default false) | demand from the job | `backend/app/workers/tasks.py:126-140`; `service.py:1119-1155`; `config.py:143` |
| `backend/scripts/besttime_coverage.py` | run by hand with `ROVA_BESTTIME_ENABLED=true` | `coverage_test` | `scripts/besttime_coverage.py:1-12`, `66-160` |

Everything else reads the shared cache only: lists, bounding boxes, heatmap (`router.py:255-343`), discovery and
search. Master switch `besttime_enabled` is false by default (`backend/app/core/config.py:107`), and
`configured()` also needs both keys (`service.py:84-90`). STATICALLY VERIFIED.

Android callers on `main` (the newest Android; the backend branches carry older Android code):

* Crowd sheet: shows the cached value, then calls `requestCondition` (`fetch=demand`) once per sheet instance
  (`android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/CrowdInsightsViewModel.kt:140-148`;
  `android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:81-83`).
* Quiet Nearby: the first load per ViewModel sends `fetch=demand`, and `retry()` and `refresh()` use the default
  `fetch = CrowdFetch.DEMAND` (`QuietNearbyViewModel.kt:163-166`, `188-202`).
* Typical week: `getTypicalWeek` is declared (`android/core/network/src/main/kotlin/com/rova/core/network/service/Services.kt:307-311`)
  but no Android code calls it (repository-wide search). STATICALLY VERIFIED.

## 4. How each kind of data is cached and expires

| Data | Stored in | Valid until | Refresh | Code |
|---|---|---|---|---|
| Mapping ROVA destination → BestTime venue | `besttime_venue_mappings`, one row per destination | indefinite while `matched` | never automatic; an `invalidated` mapping is never re-attached automatically | `models.py:82-112`; `service.py:962-969` |
| Venue metadata (name, address, point, timezone, types, dwell) | `besttime_venues` | indefinite | overwritten by the next forecast | `service.py:470-495` |
| Typical week | `besttime_venues.week` (normalised JSON) | refresh due after 14 days, or 7 days when the venue had ≥ 50 demand requests in 7 days; treated as stale after 35 days; cleared after 60 days without refresh | **only** by `typical-week?fetch=demand` | `service.py:826-831`, `978-984`; `read.py:69-89`; `service.py:1094-1098`; `config.py:115-118` |
| Live reading | `besttime_venues.live` | end of the venue's current local hour, at most 60 min; closed venue up to next opening, at most 12 h; after 3 consecutive "no live data" answers, 24 h | on demand after expiry | `service.py:498-538`; `client.py:368-385`; `config.py:120-127` |
| "Typically closed" this hour | written from the cached week, no request | end of the hour | – | `service.py:991-1005` |
| Unsupported (not forecastable, or match rejected) | mapping state | 30-day cooldown, then retried on demand with the same query (BT-011) | on demand | `service.py:684-693`, `715-727`; `config.py:122`; `service.py:951-969` |
| Ambiguous match | mapping state, candidate id kept for review, never served | 30-day cooldown; after it, retried only if the query text changed | on demand | `service.py:715-727`, `966-969`; `config.py:123` |
| Provider failure | `temporarily_unavailable` | 30 min or `Retry-After` | on demand | `service.py:660-675`; `config.py:124` |
| Retention job (hourly) | – | live readings cleared one day after expiry; weeks cleared 60 days after last fetch; demand rows deleted after 90 days | – | `service.py:1085-1108`; `backend/app/workers/scheduler.py:22` |

STATICALLY VERIFIED.

## 5. How unavailable data is represented

* No mapping, or no cached reading: the destination is returned as `unavailable`, never as quiet
  (`router.py:159-161`; `read.py:95-148`).
* Reasons: `unsupported_venue`, `ambiguous_match`, `insufficient_information`, `provider_outage`, `budget_limited`,
  `request_limited`, `pending`, `closed`, `typically_closed`, `live_unavailable`, `no_recent_data`,
  `provider_disabled`, `no_reliable_match`, `live_not_enabled` (`read.py:27-31`; `service.py:951-960`, `985-987`;
  `router.py:131-135`).
* A typical-week value is attached as `typical` inside an `unavailable` condition, never as the level
  (`read.py:117-133`).
* Provider live readings carry `status = estimated`, `basis = provider_live`, `estimated_visitors = None`,
  `confidence = None`, and `relative_busyness` (`read.py:135-148`). ROVA's levels come from its own thresholds,
  low ≤ 40, moderate ≤ 75, high above (`read.py:35-41`). BestTime publishes no such thresholds and no confidence
  value (`OFFICIAL_CAPABILITIES.md` section 2). STATICALLY VERIFIED.
* Ineligible categories (`mountain_pass`, `valley`, `river`, `forest`, `picnic_site`, `village`, `mountain_peak`,
  `hill_station`, `cave`, `island`, `bay`) never trigger a request and are marked `unsupported`
  (`matching.py:23-28`, `service.py:622-626`). A destination with neither locality nor region makes no request
  (`matching.py:321-332`, `service.py:627-637`).

## 6. Failure handling and what ROVA assumes is billed

| Failure | ROVA's `charged` flag | Ledger credits | Basis | Class |
|---|---|---|---|---|
| Connect failure before sending | False, one retry | 0 | request never reached BestTime | STATICALLY VERIFIED (`client.py:474-485`) |
| 401/403 | False | 0 | **assumption**: docs exempt only server errors | STATICALLY VERIFIED code; cost UNKNOWN (`client.py:505-510`) |
| 429 | False; circuit opens for `Retry-After` (10 s-1 h) | 0 | **assumption** | `client.py:511-515`; `service.py:122-125` |
| 5xx | False | 0 | docs: server errors free | DOCUMENTED (`client.py:516-518`) |
| Read timeout after sending | None (unknown) | full reservation (2 for a forecast) | ROVA recorded one timeout charged 1 | `client.py:486-490`; `credits.py:63-73`; `SPRINT2_REPORT.md:66` |
| Other 4xx, malformed 200 | True | 2 (forecast) or 1 (live) | conservative | `client.py:519-535`, `129-133` |
| Forecast HTTP 404 / `forecast_unavailable` | True, outcome not ok | 1 | docs: unsuccessful forecast = 1 | DOCUMENTED |
| Live with no live data at an open venue | True | 1 | ROVA recorded 0 (inferred) | over-counts by design (`SPRINT2_REPORT.md:69-81`) |

Five consecutive non-`bad_request` failures open a per-process circuit for 300 s (`service.py:111-133`;
`config.py:139-140`). A failed live or refresh call blocks that venue for 30 min through the ledger
(`service.py:450-465`). Provider outages never hide a venue (`docs/backend/besttime/README.md:182`; test name
`test_unsupported_venues_stay_in_the_catalogue`, `tests/besttime/test_service.py:575`). STATICALLY VERIFIED.

## 7. Duplicate requests, concurrency and budgets

| Protection | How | Holds across processes | Code | Class |
|---|---|---|---|---|
| Single flight per (operation, venue) | in-process future plus a `besttime_inflight` row with expiry (`timeout × 2 + 5` = 85 s by default); a leader re-reads the cache before paying | yes | `service.py:286-369`, `640-645`, `842-846`, `896-900` | STATICALLY VERIFIED; tests `test_hundred_concurrent_requests_one_upstream_call`, `test_cross_process_single_flight_waits_for_marker`, `test_late_leader_rechecks_cache_before_calling` (`test_service.py:232`, `242`, `557`) exist but were not run |
| Credit ledger | `pg_advisory_xact_lock`, daily and monthly limits per bucket plus a combined monthly limit, checked before sending; unknown outcomes count their reservation | yes | `credits.py:159-203`; defaults `config.py:129-133` | STATICALLY VERIFIED |
| Request cap | Quiet Nearby: 12 credits per request; one provider run per origin per local hour | yes (hour marker) | `service.py:70`, `1014-1024`; `router.py:473-509` | STATICALLY VERIFIED |
| Abuse limits | 30 billable triggers per user per day, 30 per IP per hour, only before a possible paid call | **no on `main`**: in-memory unless Redis is configured | `service.py:588-600`; `config.py:135-136` | STATICALLY VERIFIED |
| Concurrency | at most 4 upstream calls per process | per process only on `main` | `service.py:137-147`; `config.py:112` | STATICALLY VERIFIED |

Cases where credits can still be spent twice for one physical place, all on `main`:

1. **Two catalogue records of one place that the matcher does not treat as aliases.** Single-flight keys a match by
   ROVA destination id (`match:{dest.id}`, `service.py:729`). Alias reuse needs an already `matched` neighbour within
   3 km whose category group, distance and name agree (`service.py:785-821`; `matching.py:423-433`). Otherwise each
   record pays its own `forecast_new`. If both resolve to the same BestTime venue, the second becomes `ambiguous`
   with `provider_venue_shared` (`service.py:758-782`, at `779`), so it pays 2 credits and still shows nothing. The simulation
   found the two "Juhu Beach" records (`9828d4bf…`, `8cbcf38d…`) and the two "Bandra Fort" records (category
   `park` and `fort`) **not** aliases (`agent-c/matcher_simulation.json`, cases S8 and S9). No test covers this
   path. STATICALLY VERIFIED + SIMULATED.
2. **A record that was `unsupported` or `forecast_unavailable`** does not give its 1-credit answer to its duplicates.
   Alias reuse only copies `matched` mappings (`service.py:799`). STATICALLY VERIFIED.
3. **Cross-process follower timeout.** A follower waits at most 25 s (`config.py:141`), while a forecast may take up to
   the 40 s timeout (`config.py:111`). The follower then returns `pending` without paying (`service.py:353-362`).
   No double charge, but the user gets no data. STATICALLY VERIFIED.

## 8. Provider identities and the launch catalogue

### 8.1 Persistence

* `besttime_venues.venue_id` is the primary key; each destination has at most one mapping, whose foreign key to
  `destinations` is `ON DELETE CASCADE` (`models.py:51`, `84-90`). The check constraint
  `(state = 'matched') = (besttime_venue_id is not null)` keeps identities consistent (`models.py:110`).
* The canonical catalogue dump has no `besttime_*` table (`docs/backend/DATABASE_RESTORE.md:21`, `51`), and Phase 0
  found no BestTime id in it (`00-preflight/EXISTING_CATALOGUE_STATUS.md`, section 3). A restored database therefore
  starts with no mapping and an empty ledger (`.kiro/steering/rova-backend-rules.md:67-70`).
* A re-import from OpenStreetMap gives new destination UUIDs (`00-preflight/DATASET_DISCOVERY.md`, section 1). Any
  mappings made before that are deleted with the old rows and would have to be paid for again. BestTime documents
  that the same venue yields the same `venue_id` (`OFFICIAL_CAPABILITIES.md` section 7), so the ids would come back,
  but only through new paid forecasts.

STATICALLY VERIFIED.

### 8.2 What the matcher would send for Maharashtra and Bengaluru

Computed with ROVA's own functions over the Phase 0 extract (`agent-c/eligibility_profile.py`). VERIFIED counts;
the effect on BestTime's geocoder is a HYPOTHESIS.

| | Maharashtra | Bengaluru city |
|---|---:|---:|
| Destinations | 4,231 | 1,130 |
| Ineligible by category (no request) | 171 (cave 137, mountain_peak 19, island 7, picnic_site 6, mountain_pass 2) | 1 (picnic_site) |
| Eligible | 4,060 | 1,129 |
| Address sent = "locality, region, India" | 2,082 | 1,129 |
| Address sent = "Maharashtra, India" only (no locality) | **1,978** | 0 |
| Eligible records whose name repeats inside the region | 583 | 127 |
| Distance limit for accepting the provider point ≤ 300 m / ≤ 800 m / ≤ 1,500 m / > 1,500 m | 457 / 1,523 / 2,032 / 48 | 134 / 434 / 561 / 0 |

* Half the eligible Maharashtra records would ask BestTime's geocoder for a name in a whole state, for example
  "Lion Point, Maharashtra, India" (`matcher_simulation.json`, case S7). The matcher rejects a far-away namesake
  (`matching.py:340-372`), so this is mainly a credit risk: each wrong or failed geocode costs 1-2 credits.
* Every Bengaluru address uses the corporation names now in OSM, for example
  "Cubbon Park, Bengaluru Central City Corporation, Karnataka, India" (case S6). Whether BestTime's geocoder
  resolves these names is unknown. REQUIRES AUTHORISED PROVIDER VALIDATION.
* Bilingual OSM names are sent as they are, for example "Gateway of India - गेटवे ऑफ इंडिया". With a synthetic
  English provider name the similarity is 0.67: matched at 100 m, ambiguous at 250 m (cases S1 and S2). SIMULATED.
* No Maharashtra or Bengaluru destination has a mapping today: the dump holds none, and no live database exists
  (`docs/BLOCKERS.md:22`, B-08). VERIFIED.

## 9. Branch differences that matter (stack #11 → #13 → #14 → #15, none merged)

| Branch (PR, head) | BestTime change | Code |
|---|---|---|
| `fix/sprint4-5-validation-defects` (#11, `0159176`) | Paid demand requires a signed-in caller; anonymous `fetch=demand` gets cached data (closes FINDING-1010 on the branch). A call with an undetermined charge (timeout, transport error, crash) **holds that venue** until a person reconciles it (`credits.held`, `resolve`, `scripts/besttime_reconcile.py`). The result is saved before the ledger completion. Quiet Nearby runs its paid path in a separate task with an 18 s deadline; a started call is never cancelled. User trigger limit lowered from 30 to 12 per day. Optional protected Quiet Nearby share (off) | `git diff main origin/fix/sprint4-5-validation-defects -- backend/app/domains/crowds/besttime/credits.py backend/app/domains/crowds/besttime/service.py backend/app/domains/crowds/router.py backend/app/core/config.py` |
| `backend/p0-connection-lifecycle` (#13, `2d9e6a3`) | Trigger limits counted in PostgreSQL across workers and restarts (`enforce_persistent`, migration 0015); fails closed. A stale reservation under a later marker still holds. Followers release their connection between polls. Hourly hold report | commits `cd9341c`, `05a7f3f`, `3d0da1c`, `7a03944` |
| `backend/perf-batch2` (#14, `a3d7320`) | Global cap of 8 provider calls in flight across processes, under the ledger lock (`ProviderBusy`). Circuit state shared through the ledger. Operator view of held calls. Typical-week current hour read from a trigger-maintained array (migration 0016) | commits `0c2a3f0`, `af83e2c`, `ced6634`, `2bbd976` |
| `backend/perf-batch3` (#15, `68cbe70`) | No BestTime service change; Quiet Nearby ranking and engine changes only | `git diff --stat origin/backend/perf-batch2 origin/backend/perf-batch3 -- backend/app/domains/crowds` |

`client.py` and `matching.py` are identical on all four branches and `main`, so the 67 passing tests apply to them.
Unchanged on every branch: the typical week is refreshed only by `typical-week?fetch=demand`
(`git grep want_week origin/backend/perf-batch3`), matching is keyed by destination id, and Quiet Nearby enrichment
calls are sequential (`perf-batch3:service.py:1225-1227`). STATICALLY VERIFIED.

## 10. Findings

Ids match `BESTTIME_FINDINGS.json`. BT-006, BT-007 and BT-013 to BT-015 concern provider terms, the account and
destination types; they are described in `CACHING_AND_USAGE_RIGHTS.md`, `OFFICIAL_CAPABILITIES.md` and
`DESTINATION_TYPE_FEASIBILITY.md`.

| Id | Finding | Evidence | Class |
|---|---|---|---|
| BT-001 | No Maharashtra or Bengaluru destination has verified BestTime coverage. The only India evidence is 6 probes from 2026-12-25: 3 forecast, 2 not forecastable, 1 timeout, and 0 of 2 live requests returned live data | Section 8.2; `docs/backend/besttime/coverage_sample.json`; `SPRINT2_REPORT.md:113-131` | VERIFIED (absence) / DOCUMENTED (ROVA record) |
| BT-002 | The typical week is never refreshed from the current Android app. Only `typical-week?fetch=demand` refreshes it, and Android never calls that route. After 35 days `week_hour` returns nothing, so the typical fallback disappears and closed hours are no longer skipped before a paid live call; after 60 days the week is deleted. Live calls continue | `router.py:234-245`; `service.py:978-984`; `read.py:69-89`; `service.py:991-1011`, `1094-1098`; `Services.kt:307-311` with no caller | STATICALLY VERIFIED |
| BT-003 | Duplicate catalogue records of one place can each pay a new forecast, and the later one ends `ambiguous` with no data | Section 7, cases 1-2 | STATICALLY VERIFIED + SIMULATED |
| BT-004 | 1,978 eligible Maharashtra records (49 %) would be geocoded from "name, Maharashtra, India" only; Bengaluru records use City Corporation names; bilingual names are sent unchanged | Section 8.2 | VERIFIED (counts) / HYPOTHESIS (effect) |
| BT-005 | Credit cost rules ROVA relies on are not fully documented: refresh by venue id (1 or 2), failures other than server errors (401, 403, 429, 400) and live calls without data. ROVA treats 401/403/429 as free, which the documentation does not state | Section 6; `OFFICIAL_CAPABILITIES.md` 5.1 | DOCUMENTED / STATICALLY VERIFIED |
| BT-008 | `main` lacks the paid-call protections on #11, #13 and #14: anonymous paid demand, in-memory trigger limits, per-process circuit and concurrency, and no hold after an undetermined charge | Sections 7 and 9 | STATICALLY VERIFIED |
| BT-009 | ROVA's levels (≤ 40 low, ≤ 75 moderate) are ROVA's own cut-offs on a venue-relative scale, with no provider confidence. They describe the venue against its own peak only | `read.py:35-41`, `134-145` | STATICALLY VERIFIED |
| BT-010 | Android sends `fetch=demand` on every crowd-sheet instance and on Quiet Nearby's first load, retry and pull-to-refresh. The server limits Quiet Nearby to one paid run per origin per hour, but each crowd sheet of an unmapped venue can cost up to 3 credits | Section 3; FINDING-524 still applies on `main` | STATICALLY VERIFIED |
| BT-011 | Code and design record disagree on retries. ADR-B034 and the README say unsupported venues are retried only when their query changes (`docs/ARCHITECTURE_DECISIONS.md:791-792`; `docs/backend/besttime/README.md:191`). The code applies that rule only to `ambiguous` and `invalidated` (`service.py:966`, `1052`; same on `perf-batch3` lines 1133 and 1219). An `unsupported` mapping, which also covers a **rejected** match (`service.py:715`), is retried with the same query after its 30-day cooldown whenever a user asks: 1 credit if still not forecastable, 2 if BestTime returns the same rejected venue. The test covers only the two other states (`tests/besttime/test_service.py:741-753`) | Code lines cited | STATICALLY VERIFIED |
| BT-012 | Provider mappings live only in the operational database. A restore or re-import loses them, and rebuilding costs credits | Section 8.1 | STATICALLY VERIFIED |
| BT-016 | `query_week` and `get_venue` are implemented but unused; `get_venue` sends the private key where the docs' example uses the public key | Section 2 | STATICALLY VERIFIED (low impact) |

## 11. Earlier integration-audit findings touched here

| Finding | State on `main` | State on `perf-batch3` |
|---|---|---|
| FINDING-524 (routine opens trigger paid lookups) | Present: Android behaviour in section 3 | Android on the branch is older than `main`; not re-audited |
| FINDING-1010 (anonymous paid demand) | Present: `router.py:191-203` uses `p.user_id if p else None` | Fixed: demand requires a signed-in caller |
| FINDING-4000 (sequential provider calls in Quiet Nearby) | Present: `service.py:1058-1082` | Calls still sequential; an 18 s response deadline bounds the wait |
| FINDING-4001 (default limits run out after about 15-16 first lookups) | The arithmetic holds: 50 forecast credits a day ÷ 3 credits per first view (forecast 2 + live 1) = 16 | Same defaults; user limit 12 per day |
| FINDING-4002 (cache hits count toward "hot") | Present: `record_demand` runs before any cache check (`service.py:947`) | Same |
| FINDING-4003 (40 s timeout above Android's 30 s) | Present: `config.py:111`. The current BestTime docs no longer mention a 20 s figure | Same default; Quiet Nearby has an 18 s response deadline |
