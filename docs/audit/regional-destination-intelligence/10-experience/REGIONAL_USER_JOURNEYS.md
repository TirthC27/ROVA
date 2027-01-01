# Regional user journeys

`main` at `63bcb0e`, 2026-12-31. **These are walkthroughs of source code and an offline simulation. They are not
executed device tests, and no user location was used.** Origins are synthetic points.

## 1. Method for the simulated lists

The script `.agents/tasks/rova-regional-destination-audit/agent-x/first_user_sim.py` replicates
`/quiet-nearby?lat&lon` when no place has crowd data: candidates within 15 km, capped at the nearest 200, scored
`0.45 × 0.2 + 0.25 × proximity + 0.20 × 0.3 + 0.10 × theme match` (`backend/app/domains/crowds/quiet.py:53-168`).
Inputs are the Phase 0 catalogue extract and Agent B's shortlist. Distances are haversine, not PostGIS. Opening hours
are ignored, so some rows might be excluded on a real server. SIMULATED.

"Full" = every catalogue record active. "A" and "A+B" = only Agent B's wave A, or waves A and B, active. Which is
published is a product decision.

## 2. Juhu Beach (19.103, 72.825)

| Pool | Candidates (farthest) | First tiles, beach theme | First tiles, mountain theme |
|---|---|---|---|
| Full | 200 (6.5 km) | Juhu Beach 0.1 km; Juhu Beach 2.2 km; Danda 2.4; Versova 3.2; Carter Road 3.8 | Gilbert Hill 2.5 km; Juhu Beach 0.1; Birla Garden 0.2; [withheld: private residence, OSM `[withheld-residence-03]`] 0.3 |
| A | 16 (13.9 km) | Juhu Beach 0.1; Carter Road 3.8; ISKCON Juhu 1.1; Bandra Talao 5.3 | Juhu Beach 0.1; ISKCON Juhu 1.1; Carter Road 3.8 |
| A+B | 24 (14.4 km) | Juhu Beach 0.1; Versova 3.2; Carter Road 3.8; Mahim 6.7 | Juhu Beach 0.1; ISKCON Juhu 1.1; Versova 3.2 |

Every tile reads "No data · N km".

Journey today:

| Step | User does | Sees | User's question answered? |
|---|---|---|---|
| 1 | Signs in, finishes setup, allows location | Explore home without places | No |
| 2 | Opens Quiet Nearby | "Nearby Alternatives": Juhu Beach and others, "No data" | No |
| 3 | Taps Juhu Beach | Detail: placeholder photo, "Crowd data unavailable", map | No |
| 4 | Taps "View crowd insights" | A demand request. If BestTime has the beach: a level. Otherwise unavailable or "temporarily unavailable". ROVA's probes found no beach forecast (0 of 4, DOCUMENTED) | Probably no |
| 5 | Looks for "quieter nearby" from this page | No such action | No |

## 3. Central Pune (18.519, 73.855)

| Pool | Candidates (farthest) | First tiles |
|---|---|---|
| Full | 200 (5.6 km) | Shaniwar Wada 0.1; SaniwarWadaEntryGarden 0.2; Lal Mahal 0.2; Jijamata Udyan 0.2; Kasba Ganpati 0.2 (mountain theme puts Vetal Tekdi, 4.2 km, first) |
| A | **0** | none: "No popular places found" |
| A+B | 15 (8.1 km) | Shaniwar Wada 0.1; Lal Mahal 0.2; Kasba Ganpati 0.2; Mahatma Phule Mandai 0.7; Kelkar Museum 0.9; Pataleshwar 1.0 |

Journey today under the recommended first wave (A): Explore shows no places → Quiet Nearby shows "No popular places
found" → the only next step is choosing another area, and nothing names a supported one. Typing "Mumbai" works and
returns a point about 17 km north of CSMT; typing "Bombay" does not
(`R/09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 3, SIMULATED).

## 4. Church Street, Bengaluru (12.975, 77.605; synthetic point, no catalogue record)

| Pool | Candidates (farthest) | First tiles (same for both themes) |
|---|---|---|
| Full | 200 (3.0 km) | Shrungar Shopping Center 0.1; Rangoli Metro Art Center 0.2; BLR Design Centre 0.3; The Evening Post Office 0.3; Rest House Park 0.3 |
| A | 23 (5.5 km) | Saint Mark's Cathedral 0.5; Garuda Mall 0.7; Museum of Art and Photography 0.9; Visvesvaraya Museum 0.9; Government Museum 1.0 |
| A+B | 38 (7.0 km) | Same first tiles as A |

Journey today: as Juhu steps 1-5. The curated list is recognisable and relevant for browsing, but no tile says
anything about crowds, and nothing about Church Street itself exists to check.

## 5. Other entry paths

| Path | Journey | Ends in |
|---|---|---|
| Knows the place name | Explore → search icon → "Cubbon Park" → detail → Crowd insights | Level only if mapped; no quieter-nearby action |
| Denied location (scenario 6) | Explore prompt → Choose area → type "Bengaluru" → first result is a district 35 km from the centre | Quiet Nearby empty (0 wave A places within 25 km, `R/09-seeding/` section 3) |
| Outside launch area (scenario 7) | Explore home (no hint) → Quiet Nearby | Uncurated places (full) or "No popular places found" (curated) |
| Returns at the weekend (9) | Quiet Nearby | Same list; places known to be busy are removed without saying so |
| Wants an alert when quiet | Quiet Nearby → no hero → no control. Notification settings says to use "a place's crowd details", which has none | Dead end |

## 6. When a hero appears

A place becomes a "Nearby Favourite" once 3 distinct accounts save it or leave a community footprint there, within 25
km of the origin (`backend/app/domains/discovery/router.py:111-119`; `service.py:447-469`). From then on the tab shows
the hero card with its crowd badge, the favourites row, the map link and the alert control, and the alternatives are
computed from the hero, not from the user. Their distances then print from the hero as a bare "km" (FINDING-3500).
The first paid Quiet Nearby lookup also starts only then (up to 12 credits per origin and hour).

## 7. Target journey (proposed, not built; needs product-owner approval)

| Step | User sees | Depends on (section 5 of `FIRST_USER_EXPERIENCE_AUDIT.md`) |
|---|---|---|
| 1 | Explore lists curated places near them, each with a level, "Typically …" or "No crowd data" | 1, 8 |
| 2 | Outside a supported area: a plain message and the supported areas | 6 |
| 3 | Opens a place: photo, description, crowd now or usual pattern with its source and time | 7, 8 |
| 4 | Taps "Quieter nearby" | 3 |
| 5 | Sees up to three similar places, labelled by evidence; if none has data, the banner says so and offers a better time or an alert | 4, 5 |

Acceptance check for this journey, to run on a device later: from a fresh install near each launch cluster, a user
reaches a crowd statement or an explicit "no crowd data" for a curated place within two taps, and no screen calls a
place quieter without current evidence on both sides.
