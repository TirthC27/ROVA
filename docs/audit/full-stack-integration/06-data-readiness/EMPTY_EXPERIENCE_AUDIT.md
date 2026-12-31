# Empty experience audit (Agent F)

Snapshot `21b66d1`. Server behaviour is runtime verified on `rova_audit_f` with synthetic rows (TEST-3000 to TEST-3007). Android behaviour is read from source only (TEST-3009 BLOCKED: no SDK). Hidden Gems is deferred and excluded from every count.

## 1. Scenarios for "the first real user"

- **Scenario A, as deployable today:** migrated live database, nothing loaded (FINDING-1518).
- **Scenario B, catalogue only:** canonical OSM catalogue and timezones restored, no photos, descriptions, users, tips, footprints, crowd source or map packages. Location granted, inside a launch area.

## 2. Section status for the first real user

| # | Section | Scenario A | Scenario B | Evidence |
|---|---|---|---|---|
| 1 | Quiet Nearby hero and carousel | Empty (whole screen shows the empty state) | **Empty**: no favourites, so no hero, crowd insights, navigate or save | TEST-3000, 3002; `QuietNearbyViewModel.kt:212-230` |
| 2 | Quiet Nearby alternatives | Empty (`no_candidates`) | **Partial**: up to 3 places labelled unverified, no photo, crowd unavailable | TEST-3002 (10 returned, Android shows 3) |
| 3 | Crowd level on places | Empty | **Empty** ("unavailable", reason `no_recent_data`) | TEST-3002; FINDING-1002 |
| 4 | Crowd predictions (Plus) | Empty | **Empty** (`insufficient_history`) | FINDING-2001 |
| 5 | Destination photos | n/a (no destinations) | **Empty** (0 photos) | TEST-3002; FINDING-3000 |
| 6 | Destination description | n/a | **Empty** | TEST-3002; FINDING-3000 |
| 7 | Opening hours | n/a | **Partial**: `unknown` unless OSM had a parseable value | TEST-3002; FINDING-1006 |
| 8 | Related places on detail | n/a | Populated (5 of max 6 in the probe) | TEST-3002 |
| 9 | Community summary on detail | n/a | **Empty** (suppressed below 3 users) | TEST-3002 |
| 10 | Local Awareness feed | Empty | **Empty** | TEST-3000 |
| 11 | Community Footprints feed | Empty | **Empty** | TEST-3000 |
| 12 | Offline Maps region list | Empty | **Empty** (no published package) | TEST-3000; FINDING-3003 |
| 13 | Search | Empty (0 results) | Populated for catalogue names | TEST-3000, 3006 |
| 14 | Map discovery | Empty | Populated with points (no photos) | static, `GET /destinations` |
| 15 | Explore | Static only: hero artwork and 3 entry cards; destination sections are never rendered | Same | `ExploreScreen.kt:157-170`; FINDING-510 |
| 16 | Help topics | **Empty** answers (7 raw codes) | Same | FINDING-2013 |
| 17 | Creator programme | Closed (terms unpublished) | Same | FINDING-1024 |
| 18 | Plus plans | Populated (3 plans); purchase unavailable in live | Same | FINDING-507 |

Personal sections that are empty by nature for any new user and need a clear empty state, not content: Wishlist, Notifications inbox, Points wallet, My Footprints, Profile counts (5).

**Count for the first real user (scenario B):** 10 content sections empty (rows 1, 3, 4, 5, 6, 9, 10, 11, 12, 16), 2 partial (rows 2, 7), 1 closed (row 17), plus the 5 personal sections. In scenario A, every discovery surface is empty (TEST-3000).

## 3. Section 16 conditions

| Condition | What becomes empty or degraded | Evidence |
|---|---|---|
| No real users | Nearby Favourites, Quiet Nearby hero and carousel, community summaries, Local Awareness, Community Footprints | TEST-3002 |
| One real user | Same as no users, except that user's own shared footprint appears as one anonymous item; favourites need 3 distinct users | TEST-3003, 3004 |
| No posts (tips, footprints) | Local Awareness and Community Footprints show their empty states; Explore cards still link to them | TEST-3000 |
| Limited destination information | Detail page shows name, category and map only; no description; hours unknown | TEST-3002 |
| Destination lacks imagery | Cards and hero show "photo unavailable" (photos shown only with credit, `CrowdFacts.kt:49`); Quiet Nearby makes one detail request per alternative trying to find a credited photo (FINDING-523) | TEST-3002 |
| No live crowd information | Crowd "unavailable" everywhere; Quiet Nearby alternatives labelled unverified, never "quieter" | TEST-3002; B and D crowd notes |
| No quieter alternative | `unverified_only` when places exist; `no_candidates` when none within 15 km; with neither hero nor alternatives the Quiet Nearby screen shows its empty state | TEST-3002, 3006; `QuietNearbyViewModel.kt:226-228` |
| Search outside launch coverage | 0 search results; Explore `no_destinations_in_area`; Quiet Nearby `no_candidates`. Nothing tells the user the area is not covered yet | TEST-3006 |
| Location denied | Explore returns `location_not_provided` and Android shows the choose-area state; Quiet Nearby, Local Awareness and Community Footprints APIs answer 422 `location_required`, which Android maps to the area-required state | TEST-3001; `ExploreViewModel.kt:131-135` |

## 4. What content can and cannot fix

| Gap | Fixable by seeding? |
|---|---|
| Photos, descriptions (rows 5, 6) | Yes, editorial import (FINDING-3000) |
| Offline Maps (row 12) | Yes, operator build (FINDING-3003) |
| Help answers (row 16), legal docs | Yes, editorial and legal content |
| Local Awareness (row 10) | Only as labelled editorial tips after schema prerequisites (FINDING-1503) |
| Hero, community summary, favourites (rows 1, 9) | No. Needs real users or a product decision on a non-community hero fallback (FINDING-3001) |
| Crowd and predictions (rows 3, 4) | No. Needs a crowd source (FINDING-1002); never seed |
| Community Footprints (row 11) | No. Verified visits only |
| Explore destinations (row 15) | No. Android integration decision (FINDING-510) |
| "Area not covered" message | No. Copy and API design (Workflow 3) |
