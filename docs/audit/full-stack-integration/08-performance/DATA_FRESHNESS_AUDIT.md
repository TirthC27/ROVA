# Data freshness audit (Agent H)

Snapshot `21b66d1`. "Measured" means TEST-4008 (backend on a disposable PostGIS database, fake provider) printed the value. "Static" means read from source only. Android was not run (no SDK), so every Android statement is static.

## 1. The four previously referenced values

| Value as referenced | Verified? | What it actually is | Source |
|---|---|---|---|
| Explore reuse TTL 300 s | **Yes, as a server-declared response max age.** Android does not use it to skip or reuse a request | `DISCOVERY_MAX_AGE = 300`; `freshness()` sets `stale_after = generated_at + 300 s`, `max_age_seconds = 300`, `as_of = null`. Used by `GET /explore`, `GET /explore/hidden-gems`, `GET /destinations` | `backend/app/domains/discovery/service.py:44-51`; `discovery/router.py:98,155,194`; measured: `stale_after - generated_at = 300.0 s`, `as_of` null (TEST-4008) |
| Crowd endpoint reuse TTL 120 s | **Yes, as a server-declared response max age.** Android does not cache crowd responses at all | `CROWD_MAX_AGE = 120` in `_fresh()`, used by `GET /crowds/conditions`, `/crowds/heatmap`, `/quiet-nearby`. Local Awareness and Community Footprints lists also use 120 s | `backend/app/domains/crowds/router.py:58-65,208,298,537`; `discovery/local_awareness.py:217`; `engagement/router.py:452`; measured 120 for all five (TEST-4008) |
| Estimated crowd validity about 60 min | **Yes**, for ROVA contributor-sample estimates; also the cap for BestTime live readings | `crowd_condition_validity_minutes = 60`: `valid_until = as_of + 60 min`, where `as_of` is the end of the 15-minute window. BestTime live: until the end of the venue's local clock hour, capped by `besttime_live_max_age_minutes = 60` | `backend/app/core/config.py:75,120`; `crowds/engine.py:185,246-256`; `crowds/besttime/service.py:500-505`; measured: contributor estimate 60.0 min; BestTime live `as_of` = hour start, `valid_until` = hour end (TEST-4008) |
| Source-dependent validity 5-240 min | **Yes**, for authorized source readings (operator ingest) | `SourceReadingIn.valid_for_minutes: Field(ge=5, le=240)`; `valid_until = observed_at + valid_for_minutes`. Also in the contract (`contracts/openapi.yaml:11053-11057`) | `backend/app/domains/crowds/schemas.py:300`; `crowds/router.py:667`; measured: 4 and 241 rejected, 5 and 240 accepted (TEST-4008) |

None of the four numbers appears in Android code (Agent A reached the same conclusion, `01-frontend/STATE_MANAGEMENT_AUDIT.md`). The only Android "300 s" is the Map discovery crowd poll (`MapDiscoveryScreen.kt:157-163`), which is a background refresh interval, not a reuse TTL. The contract defines the `Freshness` object (`contracts/openapi.yaml:8112-8139`) but none of these durations.

## 2. The six freshness concepts, kept apart

| # | Concept | Server (backend) | Android | Gap |
|---|---|---|---|---|
| 1 | **Network response reuse** (may the client skip a request?) | Declared per response: 300 s (discovery lists), 120 s (crowd, quiet, heatmap, community, tips). `DestinationDetail` and `SearchResponse` carry **no** `freshness` (measured, TEST-4008). No HTTP `Cache-Control` on API responses | No reuse gate and no OkHttp cache: every load calls the network (`CachedReads.read`, `CachedReads.kt:55-72`; FINDING-522). Exceptions read a cached copy without any age check: Quiet Nearby photo fan-out and Map discovery focus use `observeDestination(id).first()`, which returns a stored detail up to 7 days old without a request (`QuietNearbyViewModel.kt:268`, `MapDiscoveryScreen.kt:95`) | Declared TTLs are unused. Using them would remove the duplicate `GET /explore` of the Quiet Nearby tab (FINDING-522) |
| 2 | **UI cache reuse** (what is shown before or instead of the network) | n/a | ViewModel state survives tab switches (`saveState`/`restoreState`, `RovaAppShell.kt:240-245`). Room `cached_documents` keeps response DTOs 7 days (`CacheStore.kt:60`) and serves them only after Offline, 429 or 5xx, always labelled stale (`CachedReads.kt:149-152`). Destination detail, crowd alerts, wishlist and inbox emit the stored copy first | Explore and Quiet Nearby do not show a valid stored copy while loading (FINDING-522) |
| 3 | **Background refresh timing** | `crowd_aggregate` and `crowd_alerts` jobs every 5 min (`workers/scheduler.py:14-15`); BestTime typical week every 14 days, 7 for hot venues, only on typical-week demand (`config.py:115-117`); optional proactive live every 30 min, **disabled** (`scheduler.py:23`, `config.py:143`) | Map discovery polls `GET /crowds/conditions` (cache) every 300 s while STARTED; entitlements on every app foreground (`DefaultPlusGate.kt` init); presence check at most every 5 min on resume (`VenuePresence.kt:149-154,189`); wishlist sync worker. No resume refresh for Explore, Quiet Nearby, destination detail (FINDING-514, FINDING-521) | A new contributor or source reading reaches `crowd_conditions` up to 5 min after arrival (job period). A screen left open never re-reads |
| 4 | **Source observation validity** | Authorized readings 5-240 min. BestTime live until end of local hour (≤ 60 min; a closed venue up to 12 h; after 3 "no live data" answers, 24 h). Presence records 30 min fresh + 15 min grace (`config.py:92-93`). BestTime typical week labelled stale after 35 days (`config.py:118`) | Carried in `CrowdCondition.valid_until`, `retrieved_at`, `typical.valid_until` | none found |
| 5 | **Crowd estimate validity** | Contributor-sample estimate: window end + 60 min. BestTime "typical now": end of the local hour. Predictions: per hour window | Same field (`valid_until`); Android adds no duration of its own | none found |
| 6 | **Display expiration** | Expired rows are never served as a level: `conditions_for` returns `unavailable/stale` when `valid_until <= now` (`engine.py:318-319`; measured: a row expired 2 h ago came back `unavailable/stale`, TEST-4008) | `displayState(now)` hides a level once `valid_until` passes (`core/model/.../Crowd.kt:121-139`); `AlternativeItem.at(now)` downgrades "quieter" labels. Evaluated only when the UI recomposes (FINDING-514). A level with `valid_until = null` would stay current indefinitely; the backend never sends that today (FINDING-2503) | Time-based re-evaluation is missing on screens without a timer |

Measured example of why concepts 1 and 6 must stay separate: an Explore response generated at T carried `stale_after = T + 300 s` while one embedded crowd item had `valid_until = T + 60 s` (TEST-4008). A client that followed the documented rule "display cached data until `stale_after`" (`backend/app/core/schemas.py:40`, `docs/backend/API_ROUTES.md:23`) would show that crowd level for 240 s after it expired. The Android app does not do this, because `displayState` checks the item's own `valid_until`. The contract does not state the rule (FINDING-2503, Agent E).

## 3. Can stale crowd data be shown as live?

| Path | Answer | Evidence |
|---|---|---|
| Server response | **No.** Expired `crowd_conditions` rows become `unavailable/stale`; BestTime cache readings are used only while `live_valid_until > now`; typical-week values are never published as a current level | `engine.py:318-319`, `besttime/read.py:95-147`; TEST-4008; Agent E TEST-2507 (9 crowd states) |
| Android, fresh response | **No.** `displayState(now)` returns `Unavailable` after `valid_until` | `Crowd.kt:121-139`; Agent E TEST-2507 ran the real mapper |
| Android, cached copy (offline, 5xx, 429) | **No** for the crowd level: items keep their own `valid_until`; the document itself is labelled stale | `CachedReads.kt:149-152`; `CrowdRepositories.kt:45-50` |
| Android, screen left open or restored from the back stack after expiry | **Yes, until the next recomposition.** No timer or resume hook re-evaluates `displayState` on Quiet Nearby, destination detail or Explore. Map discovery re-polls every 300 s | FINDING-514 (Agent A, P2). Not reproduced here: needs a device (DEVICE_TEST_REQUIREMENTS.md FRESH-1) |
| Label "Live" on a BestTime reading | Shown as `Live` for the whole provider hour: `as_of` is the hour start and `valid_until` the hour end (measured), so a reading fetched at hh:05 may be labelled live until hh:59. This matches BestTime's hourly live product; whether the UI should show the age is a UI question for G/K | TEST-4008; `besttime/read.py:136-147` |
| Estimate shown as verified | Not a freshness question; Android merges contributor estimates into `Rova(level)` without a qualifier (FINDING-513, Agent A) | |

## 4. Not verified

- How long a stale value actually stays on a device screen (needs a device, FRESH-1).
- Clock skew between device and server: `displayState` uses device time against server timestamps. Not tested.
- Real BestTime `valid_until` values (fake responses only).
