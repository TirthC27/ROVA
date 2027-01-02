# Quiet alternative audit (spec §20)

Snapshot `21b66d1`. Report owner: Agent G. Covers how Quiet Nearby picks, labels, orders and displays quieter alternatives, from the backend ranking to the three cards on screen. Contract evidence is Agent E's (TEST-2503: 5 alternatives, photo attribution gap FINDING-2500); ranking logic was first described by Agent B (`02-backend/BUSINESS_LOGIC_INVENTORY.md`, FINDING-1004). Runtime here: TEST-3502 (synthetic live fixtures), TEST-3510 and TEST-3512 (demo fixture sweep), TEST-3508 and TEST-3515 (Android client stack).

## 1. How an alternative reaches the screen

| Step | Code | Behaviour |
|---|---|---|
| 1. Hero | `QuietNearbyViewModel.load` (`android/feature/quietnearby/.../QuietNearbyViewModel.kt:188-259`), line 215 | First Explore Nearby Favourite with a credited photo, else the first favourite. Favourites need 3 distinct users (`community_min_cohort`) |
| 2. Request | `NetworkCrowdRepository.quietNearby` (`android/core/data/.../crowd/CrowdRepositories.kt:91-103`) | With a hero: `destination_id` and `fetch` only. Without: the area point as `lat`/`lon`. No `radius_m` or `limit`, so the server defaults apply (15 km, 10) |
| 3. Candidates | `quiet.candidates` (`backend/app/domains/crowds/quiet.py:53-63`) | The 200 nearest active destinations within the radius of the origin, minus the origin |
| 4. Crowd | `engine.conditions_for` (`engine.py:311-348`) | Cache only; demand enrichment of up to 3 alternatives only if BestTime is configured and nothing verified was found (`router.py:470-509`) |
| 5. Exclusion | `quiet.rank` (`quiet.py:81-104`) | Drop: closed by "verified" hours or by the provider; typically closed unless verified open; any candidate with current evidence that is not lower than the origin (when comparable) or not low (when not) |
| 6. Verification | `quiet.py:88-123` | `verified_quieter` (both current and comparable, candidate lower); `verified_low` (candidate low, origin not comparable or unknown); `unverified` (no current evidence) |
| 7. Score and order | `quiet.py:126-167` | 0.45 crowd + 0.25 proximity + 0.20 category similarity + 0.10 theme; verified before unverified, then score, then id |
| 8. Android mapping | `QuietAlternativeDto.toDomainOrNull` (`android/core/network/.../mapper/CrowdMappers.kt:159-190`) | Unknown verification → `UNVERIFIED`; "less crowded" reasons kept only for `verified_quieter`; `distance_m` → `distanceMeters`; bare `primary_photo_url` without credit |
| 9. Cards | `buildContent` (`QuietNearbyViewModel.kt:413-441`), `toItem` (lines 451-480), `withPhotos` (lines 262-292) | Takes the first 3 after removing the hero; label QUIETER only with usable current evidence; LOW_NOW only if the level is low; fetches each destination for a credited photo; moves unverified and photo-less cards down |
| 10. Display | `AlternativeCard` (`QuietNearbyScreen.kt:509-533`) | Label row, name, distance ("X km"), BestTime credit. Server reasons and open/closed state are not shown |

## 2. Rules checked at runtime

**Synthetic live fixtures (TEST-3502).** Origin "Obs Beach", observed moderate from an authorized source. The server returned 10 alternatives (its default limit):

| Alternative | Server | Crowd | `distance_m` | Android label | Note |
|---|---|---|---|---|---|
| Unknown Hours Beach | verified_quieter | estimated low, contributor | 455 | QUIETER | |
| Twin Beach | verified_quieter | estimated low, contributor | 479 | QUIETER | duplicate |
| Twin Beach | verified_quieter | estimated low, contributor | 479 | QUIETER | duplicate, 25 m away |
| Est Beach | verified_quieter | estimated low, contributor | 1279 | QUIETER | compared with an authorized observation (FINDING-1004) |
| No Timezone Fort | verified_quieter | estimated low | 515 | QUIETER | hours say closed now, but no time zone, so not excluded |
| Hours Open Fort | verified_quieter | estimated low | 551 | QUIETER | reason "Open now (verified hours)" from OSM-style hours (FINDING-1006) |
| BT Live Waterfall | verified_low | live low (BestTime) | 2169 | LOW_NOW | never "quieter than" |
| NoData Viewpoint | unverified | none | 147 | UNVERIFIED | |
| Stale Fort | unverified | expired | 857 | UNVERIFIED | |
| Gem Falls | unverified | none | 3022 | UNVERIFIED | a Hidden Gem, offered to a free user |

Excluded as required: "Closed Temple" (provider closed), "Hours Closed Museum" ("verified" hours closed), "Far Beach" (17 km). "Typical Park" was cut by the limit of 10, not by a rule. Android would show the first three after the hero: Unknown Hours Beach and both Twin Beach rows, i.e. two cards for one place.

**Demo fixture sweep (TEST-3512).** Every destination with a current level (55) was used as an origin with Android's request shape:

| Check | Result |
|---|---|
| Responses / alternatives | 55 / 542 |
| `verified_quieter` strictly lower than the origin | 34 of 34 |
| Mixed bases in `verified_quieter` | 0 (demo uses `simulated` everywhere, so cross-source mixing could not occur here) |
| Closed alternatives (`closed`, `typically_closed`) | 0 |
| Unverified alternatives with a "less crowded" reason | 0 |
| Verified alternatives without current evidence | 0 |
| Alternatives beyond 15 km | 0 |
| `distance_m` different from `distance_from_origin_m` | 0 of 542 (all measured from the origin) |
| Same-name pair in one response | 23 responses |
| Same-name pair in the three cards Android shows | 2 (two "Aguada Beach" rows 136 m apart, for origins Candolim Beach and Aguada Rocky Beach) |
| Hidden Gems offered to a free user | 10 alternatives |
| Availability | 51 `unverified_only`, 4 `available` |

`unverified_only` dominates because 51 of the 55 origins were themselves "low": no candidate can be strictly lower, so every candidate with evidence is excluded and only places without evidence remain. Android then may add a nearby low favourite as LOW_NOW (`QuietNearbyViewModel.kt:281-291`).

## 3. Defects

| ID | Severity | Problem | Evidence |
|---|---|---|---|
| **FINDING-3500** | P1 (P2 until Phase 5 round 1) | With a hero, `distance_m` is measured from the hero, but the card prints it as "X km" like the user's distance. Demo: Cola Beach "2.3 km" is 7.9 km from the user; Firefly beach "3.6 km" is 2.0 km | TEST-3510, 3512, 3508, 3515 |
| **FINDING-3501** | P2 | Duplicate rows for one place are ranked separately; two can fill two of the three cards | TEST-3502, 3512 |
| FINDING-1004 | P2 | `verified_quieter` compares levels that are each relative to their own venue (contributor percentiles, authorized ratios). Only BestTime is kept out of comparisons | TEST-3502; B TEST-1016 |
| FINDING-2500 | P2 | No photo attribution on alternatives, so Android fetches each destination: one Quiet Nearby load made 9 requests (synthetic) and 11 (demo) | TEST-3502, 3510 |
| FINDING-511 / 3001 | P2 / P1 | Hero depends on Nearby Favourites, empty at launch | F TEST-3004 |
| FINDING-513 | P2 | Estimated levels carry no "estimated" qualifier on the hero and cards | static (A) |
| FINDING-1006 / 1512 | P2 | Exclusion of closed places and "Open now (verified hours)" rely on unchecked OpenStreetMap hours | TEST-3502; static (B, C) |
| FINDING-1002 | P1 | No current crowd source by default, so every alternative is unverified at launch | TEST-3500 |
| FINDING-1506 | P2 | Only the 200 nearest destinations are considered | C TEST-1513 |

## 4. Observations without a finding

- **Missing time zone.** A destination with hours but no time zone gets `open_now = null`, so it cannot be excluded when closed (TEST-3502). This is safe only if time zone areas are loaded before venues (FINDING-1518 load order).
- **Android re-sort.** Within the three cards, items with a photo move above items without one (`QuietNearbyViewModel.kt:278`), so a better-scored quieter place can appear below a worse one with a photo.
- **Server reasons are not shown.** `reasons[].text` ("Typically quiet at this hour", "Also a beach", "Open now (verified hours)") is mapped but not drawn. The label row carries the claim instead.
- **"Low crowd now" for BestTime.** The server text for a BestTime `verified_low` is "Quieter than usual for this place right now (BestTime.app)"; Android drops it and shows "Low crowd now". Every level in the app is venue-relative, so this is consistent with the methodology, but the user is not told.
- **Hidden Gems in alternatives.** Gems are offered to free users by name in Quiet Nearby and search, while the Explore hero hides their names from free users. Hidden Gems is deferred; this is recorded in `TMP/hidden-gems/G.md` for the product owner, not as a defect.
- **Hero distance with a chosen area.** For a manual area the hero's distance is measured from the area's point, not from the user (FINDING-3502 covers the area scope).

## 5. Recommendations (documentation only)

1. Android: label alternative distances with their reference when the request used `destination_id` (FINDING-3500).
2. Catalogue: merge duplicate places before seeding; then add a same-name-within-300 m guard in `quiet.rank` (FINDING-3501).
3. Backend: limit `verified_quieter` to sources whose levels are comparable across venues, as already done for BestTime (FINDING-1004). Until then, prefer "low right now" wording for contributor estimates.
4. Contract: add photo attribution to `QuietAlternative` (FINDING-2500; an unmerged branch already does).
5. Keep the current honesty rules: no "quieter" without current evidence on both sides, unverified places clearly labelled, unknown never quiet. They held in every run.
