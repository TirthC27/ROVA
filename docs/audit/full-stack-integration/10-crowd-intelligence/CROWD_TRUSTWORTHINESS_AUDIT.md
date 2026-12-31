# Crowd trustworthiness audit (spec §20)

Snapshot `21b66d1`. Report owner: Agent G. Contract-level evidence is Agent E's (`TMP/crowd/E_CROWD_CONTRACT_NOTES.md`, TEST-2507); backend logic is Agent B's (`02-backend/BUSINESS_LOGIC_INVENTORY.md`, TEST-1016, 1024, 1025); UI findings are Agent A's. G added runtime traces over real HTTP and the Android client stack (TEST-3502, 3503, 3508, 3510, 3512, 3515). The data path itself is in `CROWD_DATA_TRACE.md`.

## 1. Verdict

**The crowd values the system can show are labelled honestly, but at the snapshot's default live configuration there are none to show.** No unknown, missing or expired value became "low", zero or "live" in any run. The trust problems are elsewhere:

1. **Launch defect, P1:** no current crowd source is enabled by default (FINDING-1002). Without a product decision on BestTime keys and budget or an authorized source, the core proposition "understand how crowded a destination is" is unavailable, and Quiet Nearby can only list unverified places.
2. **Launch defects, P2:** comparisons across venues on venue-relative scales (FINDING-1004), alternative distances measured from the hero but shown as the user's (**FINDING-3500**, raised to P1 and launch-blocking in Phase 5 round 1), duplicate places as alternatives (**FINDING-3501**), estimated values unqualified on Quiet Nearby (FINDING-513), expiry not re-checked while a screen stays open (FINDING-514), unchecked OpenStreetMap hours labelled verified (FINDING-1006, 1512).
3. **Product decisions:** Plus crowd predictions cannot be produced in live (FINDING-1003, 2001); onboarding and Quiet Nearby promise live, real-time insight (**FINDING-3503**).

No crowd finding is P0. FINDING-1004 would become materially misleading (P0 class, as Agent B notes) once the contributor pipeline or a second ROVA source is switched on without fixing it.

## 2. Section 20 verification points

| Point | What the system does | Evidence | Holds? | Finding |
|---|---|---|---|---|
| Source identification | `source` (`rova`/`besttime`) and `basis` (5 values) on every condition; BestTime credited next to Live and Typical values; `attributions` lists BestTime when used | E TEST-2502; G TEST-3503, 3508 | Yes | |
| Source, observation and retrieval timestamps | `as_of` = observation (for BestTime, the start of the provider hour), `retrieved_at` = provider fetch time, `valid_until` = end of validity | `besttime/read.py:132-147`; TEST-3503 | Yes. For BestTime "as of" shows the hour start, which is earlier than the fetch, so it is conservative | |
| Confidence | `low`/`medium`/`high` for ROVA data; null for BestTime. Ranking treats null as 0.85 (`quiet.py:94`) | TEST-3503 | Yes | |
| Estimated vs live | `status` keeps observed/estimated; `basis=provider_live` drives the Live label. The destination page says "Estimated"; the Quiet Nearby hero and cards do not | `DestinationScreen.kt:341-356`; `CrowdViews.kt:77-92,126-149` | Partly | FINDING-513 |
| Expiration | Server turns expired rows into `stale`; BestTime live is used only while `live_valid_until > now`; Android `displayState` ends current display at `valid_until` | `engine.py:318-320`; `read.py:106`; `Crowd.kt:122-140`; TEST-3508 "after" column | Server yes. Android only when the composable recomposes; `valid_until=null` would be current forever | FINDING-514, 2503 |
| Provider failure handling | Mapping-state and failure reasons (`provider_outage`, `budget_limited`, `request_limited`, `pending`, `provider_error`) become "temporarily unavailable"; circuit breaker, back-off and credit ledger in the backend | `Crowd.kt:119`; B's inventory; TEST-3503 (`provider_disabled`) | Yes in code and with the provider disabled. A real outage was not run | |
| Missing data | Always `unavailable` with a reason; never a default level or number | TEST-3500, 3503, 3512; E TEST-2507 | Yes | |
| Score ranges | `relative_busyness` 1-100 for typical, can exceed 100 for live; never displayed. `estimated_visitors` only for observed (DB check). Ranking score 0-1, not displayed | `models.py:160`; Android has no renderer for either | Yes | |
| Level thresholds | Three rules: authorized ratio < 0.4 / < 0.75; contributor percentile ≤ 0.4 / ≤ 0.8; BestTime ≤ 40 / ≤ 75 % of peak | `engine.py:102-103,171-177`; `read.py:35-42` | Consistent within each source; "low" means a different thing per source | FINDING-1004 (comparison) |
| Unit consistency | Metres on the wire, km with one decimal on screen; the stored `distance_unit` preference has no setting and no effect, so km is used everywhere | `CrowdViews.kt:181` | Yes | |
| Time zones | Hours and "open now" use the venue time zone; BestTime hour windows use the venue zone, falling back to UTC for the demand hour marker when the zone is missing (`router.py:481`). Without a zone, `open_now` is null | `discovery/service.py:224-249`; TEST-3502 ("No Timezone Fort") | Correct when zones are loaded; depends on load order | FINDING-1518 |
| Quiet alternative selection | See `QUIET_ALTERNATIVE_AUDIT.md` | TEST-3502, 3512 | Partly | 1004, 3500, 3501 |
| Destination availability | Only active destinations are candidates; an inactive origin gives 404 | `crowds/router.py:452-463` | Yes | |
| Distances | Alternative distance is from the hero when the request has `destination_id`; shown without a reference | TEST-3510: Cola Beach "2.3 km", 7.9 km from the user | No | **FINDING-3500** |
| Opening hours | Places closed by "verified" hours are excluded; parsed OpenStreetMap hours count as verified; cards show no open/closed state | TEST-3502; `quiet.py:83-86,144-145` | Partly | FINDING-1006, 1512 |
| Recommendation ordering | Server: verified first, then score, then id (`quiet.py:166-167`). Android takes the first 3 after removing the hero, then moves unverified and photo-less items down (`QuietNearbyViewModel.kt:278`) | TEST-3512 | Yes, with the Android re-sort described in the quiet audit | |

## 3. Section 20 questions

| Question | Answer | Evidence |
|---|---|---|
| Does unknown crowd become quiet? | **No.** Unknown status or level maps to `UNAVAILABLE`/`UNKNOWN` and displays as "Crowd data unavailable"; unverified alternatives say "crowd information unavailable" and never carry "less crowded" | `CommonMappers.kt:143-178`; `CrowdMappers.kt:166-170`; TEST-3503, 3512 (0 unverified with "less crowded"); E TEST-2507 |
| Does a missing score become zero? | **No.** There are no default crowd numbers; `coerceInputValues=false`; `occupancyPercent` is always null | E TEST-2500/2503; TEST-3508 |
| Does an expired observation stay labelled live? | **Not on the server**: expired rows are served as `stale` and an expired BestTime reading is not used. **On the device, possibly**: expiry is evaluated only on recomposition, and only map discovery refreshes on a timer | TEST-3503; FINDING-514 (device check BLOCKED, TEST-3516) |
| Does an estimate appear verified? | **In two places.** Quiet Nearby's hero and cards show an estimated level with no qualifier (FINDING-513). The "Quieter Alternative" label, from `verified_quieter`, can rest on a contributor estimate compared with an authorized observation (FINDING-1004; reproduced in TEST-3502). In demo builds simulated values carry no label (FINDING-525). BestTime readings have `status=estimated` but are displayed as "Live crowd activity", which matches BestTime's live product and is credited | TEST-3502, 3515 |
| Does a closed destination get recommended? | **Not when ROVA knows it is closed**: provider-closed, typically closed (unless verified open) and closed by "verified" hours are excluded. **It can be** when hours are missing, when a destination has hours but no time zone, or when unchecked OpenStreetMap hours are wrong. The cards show no open/closed state | TEST-3502; FINDING-1006, 1512, 1518 |
| Does a distant destination appear nearby? | **Yes.** Alternatives within 15 km of the hero are labelled with that distance as if it were from the user; the hero itself can be up to 25 km from the user. With a chosen area, the search circle can include places outside the area | **FINDING-3500**; **FINDING-3502**; FINDING-1029 (related places) |
| Can an alternative count as quieter by incompatible metrics? | **Yes.** BestTime is excluded from comparisons (`quiet.py:91`), but contributor percentiles and authorized ratios are compared with each other, and two contributor percentiles are each relative to their own venue | FINDING-1004; TEST-3502; B TEST-1016 |
| Can a recommendation be produced without sufficient source information? | **Yes, by design, and it is labelled.** With no current evidence the server returns the nearest places as `unverified_only`, and Android says "No verified quieter place right now. These nearby places have no current crowd evidence." In the demo, 51 of 55 origins got only unverified alternatives because every comparable candidate was not lower. At launch with no crowd source, every Quiet Nearby list will be of this kind | TEST-3512; FINDING-1002, 3503 |
| Can duplicate places appear as separate alternatives? | **Yes.** No de-duplication; demo duplicates appeared in 23 of 55 responses and twice in the three cards shown | **FINDING-3501**; TEST-3512 |

## 4. Can the data model separate the five crowd concepts?

Architectural considerations for later workflows, not launch defects. Demand redistribution is not implemented and is not proposed here.

| Concept | Present today | Where | What is missing for it to stand on its own |
|---|---|---|---|
| Current observed crowd | Yes | `crowd_conditions` (`observed`, `authorized_source`, with `estimated_visitors`); `besttime_venues.live` | A contracted source; BestTime keys and budget |
| Current estimated crowd (ROVA contributors) | Yes, switched off | `crowd_observations` → `crowd_aggregates` → `crowd_conditions` (`estimated`) | Enabling the pipeline needs FINDING-1004 fixed first; venue presence does not feed it |
| Historical crowd | Partly | `crowd_aggregates` (15-min windows, used as a 28-day baseline and for training), `besttime_venues.week` (typical week); raw observations kept 48 h | No retained history of published conditions; retention rules missing for several tables (FINDING-1513) |
| Predicted crowd | Yes (Plus) | `crowd_prediction_models`, `crowd_predictions`; `status=predicted` in the contract | At least 6 weeks of contributor history (FINDING-1003, 2001). Conditions never carry `predicted`, which keeps forecasts out of current displays |
| User travel intent | **No** | Closest: `wishlist_items` (interest without a time) and `crowd_alert_subscriptions` ("tell me when it is quiet") | A separate intent entity (place, time window, consent), never merged into observed or estimated counts |
| Verified visits | Yes | `footprints.location_verified` (geofence plus accuracy, fix at most 30 min old); `venue_presence` and `presence_events` (dwell-confirmed, display off) | Presence is not linked to footprints; no per-visit history suitable for demand analysis |

The `status` and `basis` enums already keep observed, estimated, predicted and unavailable apart on the wire, and Android's `displayState` only lets observed or estimated current values colour a meter. Adding intent as its own entity and endpoint, rather than a new `basis`, would keep "people plan to go" from ever reading as "people are there".

## 5. Crowd findings by severity

New in this phase (in `CROWD_FINDINGS.json`):

| ID | Severity | Title |
|---|---|---|
| FINDING-3500 | P1 (P2 until Phase 5 round 1) | Quiet Nearby shows each alternative's distance from the hero as if it were the user's distance |
| FINDING-3501 | P2 | Duplicate destination records offered as separate quieter alternatives |
| FINDING-3503 | P3 | Onboarding and Quiet Nearby promise live, real-time crowd insight a default live deployment cannot supply |

Referenced, owned by other agents: P1 FINDING-1002, 1003, 2001, 2007, 3001; P2 FINDING-511, 513, 514, 516, 524, 525, 537, 1004, 1005, 1006, 1010, 1506, 1512, 2500; P3 FINDING-1022, 1513, 2501, 2503.

## 6. Not verified

- How the crowd states look on a device (TEST-2509 and TEST-3516 BLOCKED): label placement, colours, the "as of" time, and whether values change when they expire on an open screen.
- Real BestTime responses, outages, budget exhaustion and credit spending. Only synthetic cache rows and a disabled provider were used.
- The contributor pipeline end to end (observations → aggregates → conditions) in live mode; it is disabled. Demo mode exercises it with simulated contributors.
- Crowd behaviour on the real venue catalogue (private dump).
