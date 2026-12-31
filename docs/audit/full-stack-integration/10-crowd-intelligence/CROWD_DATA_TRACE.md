# Crowd data trace (spec §20)

Snapshot `21b66d1`. Report owner: Agent G. This file follows crowd data from each producer to every screen that shows it. It incorporates Agent E's contract analysis (`TMP/crowd/E_CROWD_CONTRACT_NOTES.md`, tests TEST-2502, TEST-2503, TEST-2507; field mismatches CONTRACT-2700, 2701, 2705), Agent B's crowd evidence (`TMP/B/crowd_evidence.md`, `02-backend/BUSINESS_LOGIC_INVENTORY.md`), Agent D's notes (`TMP/crowd/D.md`) and Agent A's findings. Their finding IDs are cited, not re-filed. G's own runtime evidence is TEST-3502, 3503, 3508, 3510, 3512 and 3515.

Companion files: `CROWD_TRUSTWORTHINESS_AUDIT.md` (answers to every §20 point), `QUIET_ALTERNATIVE_AUDIT.md`, `CROWD_FINDINGS.json`.

## 1. Producers

| Producer | Write path | Stored in | Published as | On by default in live? |
|---|---|---|---|---|
| Authorized source (operator counts) | `POST /api/v1/ingest/crowd-readings` → `crowd_source_readings` → `engine.refresh_conditions` (`backend/app/domains/crowds/engine.py:180`) | `crowd_source_readings`, `crowd_conditions` | `status=observed`, `basis=authorized_source`, `estimated_visitors` = the count, valid 5 to 240 min | Route exists; **no source contracted** (FINDING-1002) |
| ROVA contributors (window pipeline) | `POST /crowds/observations` → `crowd_observations` (no coordinates, daily hash, 48 h) → `aggregate_window` (k = 10) → `refresh_conditions` | `crowd_aggregates`, `crowd_conditions` | `status=estimated`, `basis=rova_contributor_sample`, level = percentile of the venue's own 28 days | **Off** (`legacy_coordinate_observations_enabled=false`, `backend/app/core/config.py:79`) |
| Venue presence (Sprint 3) | `POST /crowds/presence` → `presence_events`, `venue_presence` | presence tables only | `GET /crowds/presence` band, `display_disabled` by default; never writes `crowd_conditions` | Display off |
| BestTime (paid) | `fetch=demand` on `/crowds/conditions`, `/crowds/typical-week`, `/quiet-nearby` → `besttime.ensure_fresh` | `besttime_venues.live`, `.week`, mappings, credit ledger | live: `status=estimated`, `basis=provider_live`, `source=besttime`, `confidence=null`; typical week only as `typical` on an `unavailable` condition | **Off** (`besttime_enabled=false`, `config.py:107`) |
| Demo simulation | `app/demo/simulation.py` writes contributor observations and history; the real engine computes levels | same as contributors | `basis=simulated` | Demo mode only; refused in live (`backend/app/core/mode.py`) |
| Predictions (Plus) | `engine.train_destination` from `crowd_aggregates` (6 weeks minimum, hold-out validation) | `crowd_prediction_models`, `crowd_predictions` | `GET /crowds/predictions` windows and best time | Needs contributor history, so none in live (FINDING-1003, 2001) |

**At the snapshot's default live configuration no producer of a current level is active** (FINDING-1002, P1). Every crowd read then returns `unavailable`. G confirmed this on an empty live database and on synthetic destinations without crowd rows (TEST-3500, TEST-3503: `unavailable/no_recent_data`, and `provider_disabled` for a demand request).

## 2. Read path on the server

`engine.conditions_for` (`backend/app/domains/crowds/engine.py:311-348`) builds one condition per destination:

1. Start from `unavailable/no_recent_data` for every id (line 313).
2. A `crowd_conditions` row whose `valid_until` has passed becomes `unavailable/stale` (lines 318-320); otherwise it is published with `source=rova`.
3. Unless the row is from an operator or the demo (`OPERATOR_BASES`), the BestTime cache is consulted (`besttime/read.py:96-147`): a current live reading replaces a contributor estimate; `closed`, `typically_closed`, `live_unavailable`, mapping-state reasons (`unsupported_venue`, `ambiguous_match`, `provider_outage`) and the `typical` pattern fill in when nothing current exists.
4. This function never calls the provider. Only an explicit `fetch=demand` for one destination can (`backend/app/domains/crowds/router.py:145-208`, `433-539`).

Levels and validity per basis (detail in `02-backend/BUSINESS_LOGIC_INVENTORY.md`):

| Basis | Level rule | Code | Valid until |
|---|---|---|---|
| `authorized_source` | source level, else visitors/capacity < 0.4 low, < 0.75 moderate | `engine.py:171-177` | observed + 5 to 240 min |
| `rova_contributor_sample` / `simulated` | percentile of the venue's own 28 days ≤ 0.4 low, ≤ 0.8 moderate | `engine.py:102-103` | window end + 60 min |
| `provider_live` | busyness ≤ 40 low, ≤ 75 moderate, as % of the venue's own busiest hour | `besttime/read.py:35-42` | end of the venue's local hour, at most 60 min |

All three are relative to the venue itself except an authorized count with a capacity. `docs/backend/CROWD_METHODOLOGY.md:8` states the contributor level is "relative busyness at this place compared with its own recent history".

## 3. Wire fields

Agent E verified all 13 `CrowdCondition` and 5 `TypicalNow` fields match on name, type, nullability and enum values (contract 0.11.0; `backend/app/domains/crowds/schemas.py:15-75`; `android/core/network/.../dto/CommonDtos.kt:146-171`). The fields that carry trust:

| Field | Meaning | Note |
|---|---|---|
| `status` | `observed`, `estimated`, `predicted`, `unavailable` | Conditions never carry `predicted`; it exists for forecasts |
| `basis` | how it was obtained | 5 values incl. `simulated` |
| `source` | `rova` or `besttime` | drives the BestTime credit |
| `level` | `low`, `moderate`, `high` or null | null whenever unavailable |
| `confidence` | ROVA only; null for BestTime | |
| `as_of` | observation time; for BestTime the start of the provider hour | |
| `retrieved_at` | when ROVA fetched the provider value | null for ROVA rows |
| `valid_until` | end of validity | the client must honour it, independently of response reuse |
| `estimated_visitors` | observed counts only; DB check `estimate_only_observed` | |
| `relative_busyness` | BestTime % of the venue's peak; live can exceed 100 | never displayed |
| `typical` | usual level this hour, only when unavailable | |
| `reason` | why there is no current value | |

Response-level `freshness` (`generated_at`, `stale_after`, `max_age_seconds`: 300 s for discovery, 120 s for crowd responses) is a reuse hint for the whole response. It is not the validity of the crowd value inside it; each embedded condition keeps its own `valid_until`. Agent H owns the freshness analysis; G observed that `/explore` sends `max_age_seconds=300` and no `Cache-Control` or `ETag` header (TEST-3500, 3510).

## 4. Android path

| Step | Code | What it does |
|---|---|---|
| DTO | `CrowdConditionDto` (`CommonDtos.kt:146-171`) | unknown enum values decode to `UNKNOWN` |
| Mapper | `CrowdConditionDto?.toDomain()` (`android/core/network/.../mapper/CommonMappers.kt:143-178`) | null crowd → `unavailable(not_provided)`; unknown status → `UNAVAILABLE` (`unknown_status`); visitors kept only for `OBSERVED`; `occupancyPercent` always null |
| Display state | `CrowdCondition?.displayState(now)` (`android/core/model/.../Crowd.kt:122-140`) | current level only if not expired and usable; `provider_live` → `Live`, every other current basis → `Rova(level)`; otherwise `Typical`, `Closed`, `TypicallyClosed`, `TemporarilyUnavailable` or `Unavailable` |
| Credit | `creditsBestTime()` (`Crowd.kt:142-146`) | BestTime credit next to Live and Typical |
| Destination page | `crowdDisplay` (`feature/destination/.../DestinationViewModel.kt:42-52`), `CrowdStatus` (`DestinationScreen.kt:341-356`) | "Live crowd activity", "Estimated" or "Predicted" label plus credit; `simulated` computed but never rendered (FINDING-525) |
| Quiet Nearby hero and cards | `CrowdFacts.kt`, `CrowdViews.kt`; `QuietAlternative.toItem` (`QuietNearbyViewModel.kt:451-480`) | hero badge and compact chips show the level without "estimated" (FINDING-513); "quieter" only for `verified_quieter` with usable evidence |
| Related cards, map discovery | `RelatedDestinationCard` (`DestinationScreen.kt:359-381`); map polls every 300 s (A) | |
| Saved places | `OfflineFirstWishlistRepository` row mapping | crowd sent by the server is dropped (FINDING-516) |
| Crowd insights | `CrowdInsightsViewModel` → `requestCondition` with `fetch=demand` (`CrowdRepositories.kt:81-89`); Plus forecast | demand on every open (FINDING-524) |
| Cache | crowd reads are never cached; crowd embedded in cached explore and destination copies keeps its `valid_until` | expiry only re-evaluated on recomposition (FINDING-514) |

## 5. Runtime trace of each crowd state

Live run, synthetic rows (TEST-3503), then decoded and evaluated by the production Android code on the JVM against the same server (TEST-3508). "After" is `displayState` one second after `valid_until`.

| Synthetic state | Server response | Android now | Android after |
|---|---|---|---|
| Observed, authorized source, 420 visitors, valid 30 min | `observed/moderate/authorized_source`, `source=rova` | `Rova(MODERATE)` | `Unavailable` |
| Contributor estimate, valid 15 min | `estimated/low/rova_contributor_sample` | `Rova(LOW)` + "Estimated" on the destination page | `Unavailable` |
| BestTime live (busyness 30), valid 40 min | `estimated/low/provider_live/besttime`, `confidence=null`, `relative_busyness=30` | `Live(LOW)` + BestTime credit | `Unavailable` |
| BestTime typical week only | `unavailable/no_recent_data` + `typical` moderate | `Typical(MODERATE)` | (no `valid_until`) |
| Row expired 2 h ago | `unavailable/stale` | `Unavailable` | n/a |
| BestTime says closed | `unavailable/closed` | `Closed` | n/a |
| No data | `unavailable/no_recent_data` | `Unavailable` | n/a |
| Demand request, provider disabled | `unavailable/provider_disabled` | `Unavailable` | n/a |

These agree with Agent E's nine-state test (TEST-2507) on a different set of synthetic rows.

Demo run (TEST-3512), conditions for all 301 active demo destinations (`fetch=cache`): 246 `unavailable`, 51 `estimated/low`, 2 `estimated/moderate`, 2 `estimated/high`, all `basis=simulated`. The JVM client mapped the demo hero to `Rova(MODERATE)` with `basis=SIMULATED` (TEST-3515); no simulated label is drawn (FINDING-525).

## 6. Where trust can be lost along the trace

| Layer | Issue | Finding | Severity |
|---|---|---|---|
| Producer | No current source in live by default | FINDING-1002 | P1 |
| Producer | Predictions sold in Plus cannot be produced in live | FINDING-1003, 2001 | P1 |
| Producer | Alerts accepted but never fire from BestTime; no push | FINDING-1005, 2007 | P2, P1 |
| Producer | Authorized readings with visitors but no capacity are accepted and never published | FINDING-1022 | P3 |
| Paid calls | Anonymous `fetch=demand`; demand on every open and refresh | FINDING-1010, 524 | P2 |
| Ranking | Venue-relative levels compared across venues | FINDING-1004 | P2 |
| Ranking | Duplicate places as separate alternatives | **FINDING-3501** | P2 |
| Contract to UI | Alternative distance from the hero shown as user distance | **FINDING-3500** | P1 (P2 until Phase 5 round 1) |
| Contract | Crowd invariants not in the contract | FINDING-2503 | P3 |
| Contract | No photo attribution on alternatives | FINDING-2500 | P2 |
| UI | Estimated unqualified on Quiet Nearby | FINDING-513 | P2 |
| UI | Expiry only on recomposition; `valid_until=null` would be current forever | FINDING-514 | P2 |
| UI | Saved places drop crowd | FINDING-516 | P2 |
| UI (demo) | Simulated values unlabelled | FINDING-525 | P2 |
| Hours | OpenStreetMap hours published as verified | FINDING-1006, 1512 | P2 |
| Copy | "Live" and "real-time" promises without a live source | **FINDING-3503** | P3 |
