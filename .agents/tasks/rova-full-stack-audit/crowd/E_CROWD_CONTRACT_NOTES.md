# Crowd contract notes from Agent E (for Agent G, report owner of 10-crowd-intelligence)

Snapshot `21b66d1`. Evidence comes from real runs, not only source reading:

- **TEST-2502** captured backend responses with 9 synthetic crowd states. They are synthetic `crowd_conditions` rows and synthetic BestTime cache rows in a disposable database. No provider was called.
- **TEST-2503 / TEST-2507** decoded those responses with the compiled Android DTOs and mappers, then evaluated `displayState()` at three moments: now, just after `valid_until`, and two hours later.

Fixtures are in `docs/audit/full-stack-integration/05-contracts/CONTRACT_TEST_FIXTURES/`:

- `crowd_conditions_all_states.json`
- `destination_detail_*.json`
- `quiet_nearby_*.json`

## 1. Crowd fields on the wire (contract 0.11.0; backend `crowds/schemas.py:15-75`; Android `dto/CommonDtos.kt:146-171`)

| Field | Backend | Android DTO | Android domain (`mapper/CommonMappers.kt:143-178`, `model/Crowd.kt`) | DB source |
|---|---|---|---|---|
| `status` | `observed \| estimated \| predicted \| unavailable`, required | `CrowdStatusDto` with UNKNOWN | `CrowdClassification`; UNKNOWN → UNAVAILABLE with reason `unknown_status` | `crowd_conditions.status` (DB allows observed/estimated/unavailable); BestTime cache → `estimated` |
| `level` | `low \| moderate \| high \| null` | nullable enum with UNKNOWN | null/UNKNOWN → `CrowdLevel.UNKNOWN`, so `isUsable` is false | `crowd_conditions.level`; `besttime_venues.live_level` |
| `basis` | `authorized_source \| rova_contributor_sample \| historical_model \| simulated \| provider_live \| null` | nullable enum | `CrowdBasis`; `provider_live` → `Live` display | `crowd_conditions.basis`; `provider_live` for BestTime |
| `source` (0.8.0, optional) | `rova \| besttime \| null` | default null | `CrowdSource` | derived: `rova` for `crowd_conditions` rows, `besttime` for the cache |
| `estimated_visitors` | int or null; DB check `estimate_only_observed` | `Int?` | kept only when OBSERVED and ≥ 0 | `crowd_conditions.estimated_visitors` |
| `confidence` | `low \| medium \| high \| null` | nullable enum | `ConfidenceLevel?` | `crowd_conditions.confidence`; always null for BestTime live |
| `reason` | free string (`no_recent_data`, `stale`, `closed`, `typically_closed`, `unsupported_venue`, `ambiguous_match`, `provider_outage`, `live_unavailable`, …) | `String?` | `unavailableReason` (`not_provided` when the crowd object is null) | `crowd_conditions.reason`; mapping-state reasons from `besttime/read.py:27-31` |
| `as_of` | datetime or null (for BestTime: provider hour start) | `String?` | `Instant?` | `crowd_conditions.as_of`; `besttime_venues.live->>'hour_start'` |
| `valid_until` | datetime or null | `String?` | `Instant?`; expiry drives `displayState` | `crowd_conditions.valid_until`; `besttime_venues.live_valid_until` |
| `retrieved_at` (0.8.0) | datetime or null | `String?` | `Instant?` | `besttime_venues.live_fetched_at` / `week_fetched_at` |
| `relative_busyness` (0.8.0) | int, `provider_live` only, venue-relative (can exceed 100) | `Int?` | kept; never shown as a visitor count | `besttime_venues.live->>'live_busyness'` |
| `typical` (0.10.0) | `TypicalNow{level, relative_busyness 1-100, hour_start, valid_until, retrieved_at}`, only when status is unavailable | `TypicalNowDto?` | used only when status=UNAVAILABLE and the level is known; shown until `typical.valid_until` | `besttime_venues.week` (JSONB), `week_fetched_at` |

Structure: all 13 CrowdCondition fields and the 5 TypicalNow fields match on wire name, type, nullability and enum values. The mapper also never invents a percentage: `occupancyPercent` is always null.

## 2. Observed end-to-end behaviour (TEST-2507)

| Synthetic state | Backend response | Android display now | After `valid_until` | +2 h |
|---|---|---|---|---|
| d1 observed, authorized source, 420 visitors, valid 30 min | observed / moderate / `source=rova`, `estimated_visitors=420` | `Rova(MODERATE)` | Unavailable | Unavailable |
| d2 contributor sample, valid 15 min | estimated / low / `rova_contributor_sample` | `Rova(LOW)` | Unavailable | Unavailable |
| d3 BestTime live, busyness 64, valid 40 min | estimated / moderate / `provider_live` / `source=besttime`, `relative_busyness=64`, `confidence=null` | `Live(MODERATE)` | Unavailable | Unavailable |
| d4 BestTime typical week only | unavailable / `no_recent_data` / `typical{moderate, 55, valid to the end of the local hour}` | `Typical(MODERATE)` | n/a (`valid_until` null) | Unavailable (typical expired) |
| d5 row expired 2 h ago | **unavailable / `stale`** (the server never serves the expired level) | Unavailable | n/a | Unavailable |
| d6 BestTime live says closed | unavailable / `closed` / `valid_until` set | `Closed` | Unavailable | Unavailable |
| d7 typical week closed this hour | unavailable / `typically_closed` | `TypicallyClosed` | Unavailable | Unavailable |
| d8 mapping state `unsupported` | unavailable / `unsupported_venue` | Unavailable | n/a | Unavailable |
| d9 no data | unavailable / `no_recent_data` | Unavailable | n/a | Unavailable |

Answers to the section 20 questions at the contract level, as tested:

- **Unknown crowd becoming quiet:** does not happen. An unknown status or level maps to UNAVAILABLE/UNKNOWN. The repository test `unknownEnumValuesDecodeSafely` (part of TEST-2500) also passes.
- **Missing score becoming zero:** does not happen. There are no default crowd numbers, and `RovaJson.coerceInputValues=false`.
- **Expired observation still labelled live:** not with this backend. Expired rows are converted to `stale`, and Android also expires anything past `valid_until`.
  - Remaining risk: Android treats a level with `valid_until = null` as current indefinitely (FINDING-514).
  - The backend never emits that today, but the contract does not forbid it (FINDING-2503 / CONTRACT-2705).
- **Estimated shown as verified:** the wire keeps `status=estimated` and `basis`. Android's display state merges every non-provider current value into `Rova(level)`, so whether the UI says "estimated" is a UI question (FINDING-513, Agent A).
  - Provider-live values have `status=estimated` but are shown as `Live`. This is consistent with BestTime's "live" product.
  - Note that `confidence` is null for them.

## 3. Quiet alternatives (GET /quiet-nearby, TEST-2503)

Request: origin d1 (observed moderate). Response: `availability=available` with 5 alternatives.

| Alternative | Verification | Alternative crowd | Reasons |
|---|---|---|---|
| d2 (1279 m) | `verified_quieter` | **estimated contributor-sample low** | `less_crowded`, `nearby`, `similar_category` |
| d9, d8, d5, d4 | `unverified` | unavailable | `unverified_crowd`, `nearby` |

- **Incompatible metrics:** the comparison behind d2 uses incompatible metrics (an authorized-source observation versus a contributor-sample estimate). This is a live example of FINDING-1004.
- **Closed places:** d3 (live moderate), d6 (closed) and d7 (typically closed) were not offered.
- **Unverified alternatives:** Android maps an unknown verification to UNVERIFIED and drops `less_crowded` unless the verification is `verified_quieter` (`CrowdMappers.kt:159-170`).
- **Photos:** 1 alternative had `primary_photo_url`; 0 had a credited photo after mapping. Every card needs a destination detail request for its photo: FINDING-2500 / CONTRACT-2700 (P2, tagged crowd).
- **Origin without a destination:** with lat/lon only, `origin_crowd` is null. The best alternative was `verified_low` (d2 low).

## 4. Other crowd-relevant contract facts

- **`fetch=demand` (paid-provider trigger):** Android sends it for exactly one destination (`getCrowdConditions(..., fetch="demand")`, `getQuietNearby`).
  - The backend rejects demand with two IDs (422 `demand_requires_single_destination`, TEST-2502).
  - With the provider disabled, a demand request returned the cached or unavailable state (TEST-2502, note "demand, provider disabled").
  - Credit consumption is Agent H's topic (FINDING-524, FINDING-1010).
- **Attributions:** when any item has `source=besttime`, `ConditionsResponse.attributions` includes BestTime (`https://besttime.app/terms`) (TEST-2502). Android exposes `creditsBestTime()` (`Crowd.kt:142-146`).
- **Heatmap:** `HeatCell` covers observed and estimated cells only; `provider_cells` carries BestTime values separately. Android drops cells with an unknown level.
- **Predictions (Plus):** the response decoded and mapped. It is unavailable in the synthetic data: windows 0, with a reason. See FINDING-1003 and FINDING-2001.
- **Wishlist and footprint summaries:** these carry `crowd` objects (TEST-2502: observed and estimated present). Android does not render them on saved places (FINDING-516).
- **Typical week (`GET /crowds/typical-week`):** decodes. No screen calls it (A: declared but not reached).

## 5. Finding IDs issued by Agent E with `tags.crowd = true`

| ID | Severity | Topic |
|---|---|---|
| FINDING-2500 | P2 | QuietAlternative has no photo attribution: photo fan-out, placeholders |
| FINDING-2501 | P3 | Uncalled setup grant sends the placeholder disclosure version (422) |
| FINDING-2503 | P3 | Crowd invariants (`valid_until` with level, `typical` only when unavailable, visitors only observed) are not in the contract |

Field-level mismatch records: CONTRACT-2700, CONTRACT-2701, CONTRACT-2705 (`05-contracts/FIELD_LEVEL_MISMATCHES.json`).

## 6. Not verified

- How the Android UI renders these display states on a device (TEST-2509 BLOCKED).
- Real BestTime responses. Only synthetic cache rows were used, and their shape follows `besttime/read.py`.
- Live contributor aggregation (`crowd_aggregates` → `crowd_conditions`). The `crowd_conditions` rows were inserted directly.
