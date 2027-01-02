# Fallback strategy for Quiet Nearby

Agent F. Audit base `main` at `63bcb0e`. Current behaviour is STATICALLY VERIFIED from source (no device or backend
test was run; see `QUIET_ALTERNATIVE_AUDIT.md` section 2). Proposed behaviour and wording are HYPOTHESIS and need
product-owner approval; strings below are drafts, not approved copy.

Path prefixes: `BE/` = `backend/app/`; `AQ/` = `android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/`;
`STR` = `android/feature/quietnearby/src/main/res/values/strings.xml`.

## 1. The default launch state is a fallback

No Maharashtra or Bengaluru destination has crowd data (`QUIET_ALTERNATIVE_AUDIT.md` QA-01). Until an authorised
BestTime validation maps some destinations, **every** Quiet Nearby response in the launch regions is case 3 below
(`availability = unverified_only`). Case 3 is therefore the launch experience, not an edge case. VERIFIED (absence).

What the server returns in each case (`BE/domains/crowds/quiet.py:80-128`, `BE/domains/crowds/router.py:523-529`):

| `availability` | Meaning |
|---|---|
| `available` | At least one alternative has current evidence (`verified_quieter` or `verified_low`) |
| `unverified_only` | Alternatives exist, none with current evidence |
| `no_candidates` | Nothing left after exclusions (closed, busier, not low) or nothing in range |

What Android `main` shows: a "Nearby Alternatives" heading with an info dialog ("No data means there is no recent,
reliable crowd reading. These places are nearby, but may be just as busy."), tiles with a crowd word or "No data",
or the note "No alternatives found nearby." / "Alternatives could not be loaded."
(`AQ/QuietNearbyScreen.kt:400-412`, `449-459`; `STR:50-51`). The prepared strings for the three labels and for
`unverified_only` (`STR:46-49`) are not referenced anywhere.

## 2. Cases

### Case 1: no quieter alternative exists

*Data exists for some nearby places, but none qualifies as quieter or low.*

| | |
|---|---|
| Today | Busier and non-low places with evidence are removed (`quiet.py:97-98`, `116-117`); places without data remain. Result is `unverified_only` or `no_candidates`. Android shows "No data" tiles or "No alternatives found nearby." without saying a check was made |
| Risk | The user cannot tell "we checked and nothing is quieter" from "we know nothing" |
| Proposed | 1. Say so: "No quieter place found nearby right now." 2. Offer the origin's quieter hours today from the typical week: "Usually quieter after 17:00 (usual pattern)". 3. Offer the existing crowd alert ("Tell me when it becomes quiet", `STR:37-38`). 4. Below, nearby places without data, labelled "No crowd data" |
| Dependencies | The typical week exists server-side (`GET /crowds/typical-week`, `router.py:212`), but Android never calls it and the week is never refreshed from Android (Agent C BT-002). Alerts fire only on current low evidence (`STR:38`; `BE/domains/crowds/engine.py:488`), which no launch destination has |

### Case 2: no compatible alternative exists

*Places exist nearby, but none offers a similar experience.*

| | |
|---|---|
| Today | No compatibility filter: a convent is offered for a palace, a pocket park for Cubbon Park, a statue for Gateway of India (`QUIET_ALTERNATIVE_AUDIT.md` section 7.3) |
| Risk | Recommendations look careless; trust falls |
| Proposed | 1. "No similar places nearby." 2. The origin's quieter hours (case 1, step 2). 3. Optionally, a separate, clearly titled "Other places nearby" list of different types, never labelled as alternatives. **[product decision]** |
| Applies to | Scenario-A destinations with no compatible curated alternative: Bandstand promenade, ISKCON Juhu, Jio World Drive, Mount Mary Church, NMACC, Crawford Market, Byculla Zoo, Haji Ali, KR City Market, Russel Market (`ALTERNATIVE_DENSITY_MATRIX.csv`, `curated_pool_verdict = NONE`); all non-substitutable sites (`RANKING_RECOMMENDATIONS.md` section 5) |

### Case 3: no reliable crowd data exists

*Compatible places exist; none has current evidence. This is every launch destination today.*

| | |
|---|---|
| Today | Server: `unverified`, reason "No current crowd data; shown as a nearby alternative only" (`quiet.py:118-128`). Android: tiles with "No data", an info dialog, no banner |
| Risk | The screen is called Quiet Nearby; a list of unlabelled nearby places implies they are quieter. A typical "usually quiet" value can be read as current |
| Proposed | 1. Banner: "No live crowd data for these places yet." (the unused `qn_alternatives_unverified_only` text is close). 2. Each tile: "No crowd data" and, if available, "Usually quiet at this hour (usual pattern)". 3. Order by compatibility and distance only. 4. Show at most three. 5. On the hero, show "Crowd data unavailable" rather than a level. **[product decision]** on whether to show the list at all |
| Do not | Show a crowd colour, a "Quiet" word or a "quieter" label on a tile without current evidence |

### Case 4: every nearby destination is crowded

*Current evidence shows nearby compatible places as busy as or busier than the origin.*

| | |
|---|---|
| Today | Those places are excluded; only places without data remain, so a place with no information is shown in preference to a known-busy one, with no explanation |
| Risk | The user travels to an unknown place that is likely busy too |
| Proposed | 1. "Nearby places with crowd data are busy right now." 2. The origin's and the area's quieter hours. 3. Places without data only under "No crowd data". 4. Never present "less busy than X" from venue-relative data (`CROWD_COMPARABILITY.md` section 3) |
| Dependencies | A count of excluded-because-busy candidates in the response (not returned today) so the client can tell case 4 from case 3. Contract addition: **[product decision]** with the integration owner |

### Case 5: all relevant destinations are closed

| | |
|---|---|
| Today | Closed places are excluded (`quiet.py:82-86`); if none remain, `no_candidates` and "No alternatives found nearby." with no reason. Hours exist for few places: 401 of 2,967 surviving origin–alternative pairs for the launch candidates have parsed OSM hours (`surviving_with_parsed_osm_hours`), and those are published as "verified" (FINDING-1006). For the other 86 % open status is unknown, so closed places are **not** excluded |
| Risk | Two-way: a place shown as open on unreviewed OSM hours is closed; a place with unknown hours is recommended at night. Seasonal closures (monsoon orders in Lonavala, Matheran toy train, Alibaug ferries; Agent B G7) are not modelled at all |
| Proposed | 1. "Similar places nearby are closed now. [Name] opens at 09:00 (hours from OpenStreetMap)." 2. Tiles with unknown hours say "Hours not confirmed". 3. After local closing hours for most of a category (for example museums at night), hide the list and show the next opening. 4. Seasonal and temporary restrictions as curated fields for the launch set (`RANKING_RECOMMENDATIONS.md` section 6) |
| Dependencies | Reviewed hours and a status distinct from OSM (FINDING-1006; Agent A CAT-08) |

### Case 6: the user has denied location permission

| | |
|---|---|
| Today | Without a hero, Quiet Nearby asks for an area: "Choose an area. ROVA needs your location or a chosen area to show crowd insight. Nothing is assumed." (`STR:11-13`; `AQ/QuietNearbyViewModel.kt:231-237`). A manual area sends its centre point (`android/core/network/src/main/kotlin/com/rova/core/network/mapper/CommonMappers.kt:202-206`). With a hero, location is not used at all (`android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-99`). Agent D rates the privacy design sound (LOC-014) |
| Risk | Distances from a manual area's centre and from a hero are shown as a bare "km", read as "from me" (FINDING-3500; Agent D LOC-010 for approximate fixes) |
| Proposed | 1. Keep the current flow; it never assumes a location. 2. Label distances by reference: "from Bandra (area centre)", "from Juhu Beach". 3. Offer the destination-based path ("Pick a place to compare") which needs no location. 4. Never infer "near you" without a current fix |

## 3. Other failure states

| State | Today | Proposed |
|---|---|---|
| Provider outage, budget or request limit | Alternatives still listed, unverified (`backend/tests/test_sprint4_regressions.py:297` name: `test_quiet_nearby_still_lists_alternatives_when_besttime_is_down`) | Same as case 3; do not mention credits or budgets to users |
| Slow provider path (FINDING-4000) | First open waits on `/explore` then `/quiet-nearby?fetch=demand`; after Android's 30 s timeout the section shows "Alternatives could not be loaded." (Agent C section 11) | Render the cached answer first, refine in the background (integration audit resolution) |
| Origin outside the launch footprint | `no_candidates` if nothing is published nearby | "ROVA does not cover this area yet" instead of "No alternatives found nearby" |
| Origin is a non-substitutable site | Treated like any other | Skip alternatives; show quieter hours and the alert (case 1, steps 2-3) |

## 4. Order of fallbacks

When no tier 1 to 3 alternative exists (`RANKING_RECOMMENDATIONS.md` section 3, Stage 2):

1. Better time at the origin (typical week, labelled "usual pattern").
2. Crowd alert for the origin.
3. Compatible nearby places without data, labelled, at most three.
4. Different-type places nearby, only in a separately titled list (if approved).
5. Honest empty state naming the reason (closed, not covered, no similar place).

Never: widen the radius silently, show a place as quieter without comparable evidence, or show a distance without
its reference.
