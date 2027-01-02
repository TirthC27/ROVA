# Handoff to the full-stack integration audit

From the regional destination intelligence audit (Agent K). Self-contained. No credentials are included.

## 0. Context

* Base read: `main` at `63bcb0e` (contract 0.11.0, `minSdk` 33). `android/ui-refresh` is contained in `main`. Audit date
  2026-12-31 (sandbox clock).
* Your audit read `main` at `21b66d1`, before the Android UI refresh. The status column below was re-checked on `63bcb0e`
  by reading source (STATICALLY VERIFIED). No server with a database, Android build or device was run.
* Open and unmerged: PR #11 (`fix/sprint4-5-validation-defects`, contract 0.12.0), #13
  (`backend/p0-connection-lifecycle`), #14 (`backend/perf-batch2`, 0.13.0), #15 (`backend/perf-batch3`, 0.14.0), stacked in
  that order; #12 and #16 are documentation. `main` migrations end at `0013`; the stack adds `0014` to `0017`. The branches
  carry older Android code than `main`.
* Launch scope: 54 destinations in South Mumbai, Bandra-Juhu, Central Bengaluru and Lalbagh-Basavanagudi-Jayanagar.

## 1. Your findings, current status

| Finding | State on `main` | State on the branches | Where |
|---|---|---|---|
| 510 Explore shows no destinations | **Open.** `ExploreHome.sections` is filled and never read | Unchanged | `ExploreViewModel.kt:312-317`; `ExploreScreen.kt:165-198` |
| 513 Estimates unqualified | Partly fixed (typical, closed, live worded apart); "for this place" still missing | – | `core/designsystem/.../Crowd.kt:68-111` |
| 524 Routine opens trigger paid lookups | **Open** | – | `QuietNearbyViewModel.kt:163-196`; `CrowdInsightsViewModel.kt:140-148` |
| 1004 Venue-relative levels compared | **Open** for contributor and mixed bases; only `provider_live` excluded | Open on #11, #14, #15 | `crowds/quiet.py:89-91`; `tests/test_crowds.py:178-211` asserts the defect |
| 1006 OSM hours as verified | **Open** | Open on #15 | `venues/upsert.py:211-212`; `discovery/service.py:224-249` |
| 1010 Anonymous paid demand | **Open** | Fixed on #11 | `crowds/router.py:191-203` |
| 3500 Hero distance shown as user's | **Open** | Backend unchanged on #15 | `CrowdRepositories.kt:96-99`; `QuietNearbyScreen.kt:454-455, 578` |
| 3501 Duplicates as alternatives | **Open** | Open on #15 | `quiet.py:53-168` |
| 4000 Sequential provider calls | **Open** | 18 s deadline on #11 onwards; calls still sequential | `besttime/service.py:1058-1079` |

Do not execute the earlier conclusions without these states.

## 2. Missing destination capabilities

| Capability | State | Needed for launch |
|---|---|---|
| Publish a selected set | None. Every `active` record is served; refresh adds new active ones | Yes: publication table or allow-list |
| Editorial write path (description, photo, hours, name) | None. Admin `PATCH` sets only `status`, `is_hidden_gem` (`admin/router.py:288-320`) | Yes: import command |
| Name and category overrides | None; OSM refresh rewrites `name`, `category`, location, boundary, eligibility | Yes |
| Search over `alt_names`, `localized_names` | Stored, not searched (`discovery/service.py:480-512`); 82 Maharashtra names have no Latin letters | Yes |
| Supported areas | No concept in backend or app | Yes |
| Editorial review state | Only `hours_verified_at` | Yes (in the publication record) |
| Quiet Nearby featured place without 3 community savers | None (`community_min_cohort = 3`) | Yes |
| "Quieter nearby" from a destination page | No entry, although the contract accepts `destination_id` | Recommended |
| Experience type, size class, non-substitutable flag, seasonal restriction | None | Recommended for Quiet Nearby; curated set only |
| Temporary closure | None; `status = inactive` hides the place and survives refresh | Operational rule at launch |
| Photo hosting and thumbnails for editorial images | Local disk only; no editorial upload; S3 not built | Yes |
| Photo credit on list surfaces | Only the detail page credits photos | Yes if CC BY or BY-SA photos are used |
| Cafés, restaurants, streets | Import rules exclude cafés and restaurants; streets have no record | Streets: owner decision; cafés: not for launch |

The catalogue holds 4,231 Maharashtra and 1,130 Bengaluru-city records with 0 descriptions and 0 photos (VERIFIED). 14
records look like private homes or addresses and are withheld by name; more non-visitor records exist (CAT-09). Launch
with an allow-list.

## 3. Geographic calculation issues

| Issue | Detail | Evidence |
|---|---|---|
| Straight line from a representative point | No boundary distance, no road or water awareness. Harbour and ghat crossings look near | `core/geo.py:13-22` |
| Nearest-200 cap sets the real radius | With the full catalogue the 15 km default never applies: 2.7 to 10.8 km for wave A origins; 30 % of valid alternative pairs fall outside (VERIFIED computation). A published set of 54 or 113 removes this | `quiet.py:57` |
| Hero requests measure from the hero | Printed as bare "km" (3500) | §1 |
| Approximate location unlabelled | Coarse fixes can be off by more than 1 km (LOC-010) | `CommonMappers.kt:189-210` |
| Default radii | All 200 or 400 m. 326 MH and 119 BLR polygons reach beyond the radius from the point (ESTIMATED) | `venues/upsert.py:213` |
| Footprint check ignores the polygon | A visitor inside Cubbon Park or Lalbagh can be rejected (only 20 % and 14 % of those polygons lie within 200 m of the point) | `engagement/router.py:253` |
| Observation attribution by radius, not polygon | Misses large venues, can hit neighbours (37 % MH, 44 % BLR have another venue within 200 m) | `crowds/engine.py:71-78` |
| Presence edge rule | At 50 m accuracy 80.5 % (MH) and 85.3 % (BLR) of eligible venues can never be selected (ESTIMATED; no device data) | `VenueShape.kt:151-163` |
| Manual area centres | "Bengaluru" resolves to a district point 35 km away with no launch destination in range; "Bangalore" and "Bombay" find unrelated places (SIMULATED) | `discovery/service.py` `search` |
| Radius values for alternatives | 5 km city, 10 km city heritage, 20 km coast, 3 km shopping streets, proposed (HYPOTHESIS). The 20 km coast and 30 km excursion values are disputed (D3) and need a travel gate and user-distance cap | `06-recommendations/GEOGRAPHIC_RADIUS_STRATEGY.md` |

No schema or index change is needed for geography at this launch.

## 4. Required API and client corrections

| Priority | Correction | Contract change |
|---|---|---|
| 1 | Publication filter on: discovery list and search, related places, Quiet Nearby, crowd list and heatmap (`crowds/router.py:178, 270, 320`), geofence cells (`discovery/geofences.py:32`), observation attribution (`crowds/engine.py:75`), and the paid demand routes | none |
| 1 | Explore renders `discover` and `no_destinations_in_area` (510) | none |
| 1 | Unreviewed hours return `unknown` (1006) | none |
| 1 | Quiet Nearby never offers the origin's duplicate, sub-feature or same-name neighbour (3501). For 11 of 51 wave A origins the origin itself is among the first three (SIMULATED) | none |
| 1 | Distances name their reference (3500) | none (Android) |
| 1 | `verified_quieter` only for absolute, same-kind evidence (1004) | none |
| 2 | Visible unverified banner and "Typically …" on tiles; the strings exist and are unused | none |
| 2 | "Quieter than usual" only when live is below typical for the hour, else "Low for this place right now"; same wording in alerts (`engine.py:530`) | none |
| 2 | `budget_limited` shown as temporary only for mapped venues | none (server reason choice) |
| 2 | Destination page asks for current data or offers "Check now" (today it shows cache only) | none |
| 2 | Supported-area state: `availability.reason = "area_not_supported"` | free string |
| 2 | Cache-first Android first load and reconnect (524, 4000) | none |
| 3 | Footprint verification against the polygon (owner decision) | none |
| 3 | Copy: notification settings point to a control that does not exist; onboarding offers crowd consent with no control | none |

Ordering constraint: a featured place for Quiet Nearby turns on its paid path (no featured place means no paid call
today). Ship it only after identity suppression and paid-call limits.

## 5. Crowd data semantics

| Kind | Unit | Comparable across venues | Maximum claim | Lifetime |
|---|---|---|---|---|
| Authorised count (`authorized_source`) | People, or level against stated capacity | Only counts of the same kind and window | Fuller or emptier against capacity; "lower attendance" with counts | 5 to 240 min. No feed exists for the launch regions |
| BestTime live (`provider_live`) | % of this venue's busiest typical hour, can exceed 100 | No | Level for this place now; above or below usual for this hour | End of the clock hour, at most 60 min |
| BestTime typical week (`typical`) | Same scale | No | Usual pattern, labelled | Refresh due 14 days, usable to 35, deleted at 60 |
| Contributor sample | Percentile of this venue's own publishable windows | No | Nothing customer-facing until validated; quiet windows are under-represented (CI-02) | 60 min |
| Venue presence | Banded distinct participants | No | Nothing customer-facing; not consumed anywhere | 45 min |

Rules to keep: one displayed value has one source and one scale; precedence, never averaging; missing data is never
quiet; participating users are never turned into attendance; a typical value never appears as current; "quieter than X"
needs absolute counts on both sides (density also needs usable area). ROVA's levels (≤ 40 low, ≤ 75 moderate) are its own
cut-offs; BestTime publishes no confidence or accuracy. The fixed confidence values in code have no recorded derivation
(CI-08), and k = 10 is a disclosure threshold, not a sample-size test (CI-12). Expired and never-fetched live readings are
indistinguishable (CI-07); adding `last_valid_at` would be a contract addition.

Launch reality: no launch destination has a BestTime mapping, so every Quiet Nearby answer is `unverified_only` or empty
until an authorised validation maps some (VERIFIED absence).

## 6. Provider request optimisation

* Already on `main`: single flight per operation and venue, shared cache, PostgreSQL ledger with daily, monthly and total
  limits, per-venue backoff and negative cache, Quiet Nearby capped at 12 credits and one paid run per origin per hour.
* 100 users on one destination in one clock hour cost at most 3 credits (statically verified; the repository test
  `test_hundred_concurrent_requests_one_upstream_call` was not run). **Whether BestTime permits showing one fetched
  observation to many users is not stated in its public terms** (HYPOTHESIS; written answer needed). If per-user retrieval
  were required, 54 destinations would cost about 20,500, 205,000 and 2,049,000 credits a month at 100, 1,000 and 10,000
  DAU (ESTIMATED).
* Integrate #11, #13 and #14 before any paid launch (BT-008).
* Restrict paid calls to published destinations (COST-05).
* Refresh typical weeks every 14 days for mapped venues; Android never calls `typical-week`, so weeks expire (BT-002).
* Size ledger limits from an approved budget: today's 100 forecast-bucket credits a month would stop on day 2 at 100 DAU
  (ESTIMATED).
* Do not retry rejected matches (BT-011); resolve duplicates before mapping (BT-003); add a distinct-venue counter if Pro
  Venues is bought.
* PostgreSQL is enough. No Redis, Kafka, Celery or new service.
* Modelled cost with sharing, 54 destinations: 2,362 / 4,317 / 4,425 credits a month at 100 / 1,000 / 10,000 DAU
  (ESTIMATED; assumes 60 % of destinations mapped and 30 % of those with live data, neither measured). A Pro Venues 100
  plan is a flat $119 a month before tax (DOCUMENTED; slot-counting rules unknown). The model includes Quiet Nearby
  lookups that cannot spend until a featured place exists, so it slightly overstates launch spend.

## 7. Required database dependencies

| Item | Need |
|---|---|
| Canonical dump | Load every environment from `rova_catalogue_2026-12-26.dump`; a fresh OSM import changes every UUID and orphans BestTime mappings |
| Migrations | Merge `0014` to `0017` before adding the publication table; number the new one after them |
| `destination_publication` (proposed) | `destination_id` PK/FK, `status` draft/published/hidden, `launch_wave`, `cluster_code`, display name, category and locality overrides, boundary class, hours evidence, closure rule, reviewer, date |
| Launch areas (table or configuration) | code, name, state, centre, radius or polygon, supported flag, aliases. Lonavala, Mahabaleshwar, Matheran and Alibaug have no `places` record |
| Data sources | `rova-editorial`, `rova-editorial-hours`, `rova-photography` before any content (`source_id` is NOT NULL for photos) |
| Curated boundary type | Only if hand-drawn street corridors are wanted; `boundary_type` allows `mapped`, `associated`, `none` |
| BestTime state | Mappings and ledger live only in the operational database; a restore starts empty |

Whether a schema change is strictly required is disputed (D1): a configured id list with status toggling is possible, but
it overloads "inactive" and must be re-run after every refresh.

## 8. Contract changes requiring consideration

| Change | Additive | Needed for launch |
|---|---|---|
| Stack contract versions 0.12.0 to 0.14.0 (with behaviour change for anonymous demand) | mostly | Yes if the stack is merged |
| `availability.reason = "area_not_supported"` | No schema change | Yes (clients must read it) |
| Count of candidates excluded because busy | Yes | No (needed for the "everything is busy" message) |
| Third opening-hours status (community) | Enum addition | No (`unknown` works) |
| User distance for hero requests | No, if computed on device from the returned `location` | No |
| Supported-areas endpoint | Yes | No (fixed client list first) |
| `last_valid_at`, `scale`, `cross_venue_comparable` | Yes | No |
| Attribution object `primary_photo` on alternatives | Already on #15 | Recommended (removes a per-alternative detail fetch) |
| 500 px photo variant | Yes | No |

## 9. Severity disagreements you inherit

LOC-005 (background location): high and conditional on keeping the permission, plus a fine-location declaration due
2027-01-27, or "critical" as Agent D rated it (D4). CAT-03 (park-dominated lists): P1 or P2 (D5). Both unresolved.
