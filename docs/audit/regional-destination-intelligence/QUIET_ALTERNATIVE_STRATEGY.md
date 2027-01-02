# Quiet alternative strategy

Consolidation of Agent F (with Agent E) and the independent review. Audit date 2026-12-31 (sandbox clock). Base `main`
at `63bcb0e`. Counts use real catalogue records; distances are straight line, never road distance or travel time.

## 1. Answer

At launch, Quiet Nearby can list nearby places but cannot show a quieter one. None of the 170 computed launch
candidates has an alternative with usable crowd data (VERIFIED absence). With no crowd data, 52 of the 153 first-three
slots for Scenario A are unusable: the place itself, a different kind of experience or a low-quality record
(SIMULATED on real records).

## 2. Claims ROVA may make

| Claim | Evidence required | Available today |
|---|---|---|
| "Quieter than usual for this time" | Live versus typical at the same venue (BestTime delta) | Stored, never used |
| "Low for this place right now" | Venue-relative level `low` | Yes (`verified_low`) |
| "Less crowded than X" | Absolute counts at both places and comparable usable area | No source, no area model |
| "Fewer visitors than X" | Absolute counts at both, same window | No feed |
| "A good alternative" | Compatible, near, open and quality gates, plus one of the first two | Gates do not exist |
| "No current crowd data" | – | Yes |

A café at 30 % of its peak and a garden at 30 % of its peak get the same level and say nothing about how many people
either holds. Never present "less busy than X" from venue-relative data.

## 3. Current behaviour and defects

Quiet Nearby takes the nearest 200 active records within 15 km, any category, then scores
`0.45 crowd + 0.25 proximity + 0.20 category similarity + 0.10 theme` (STATICALLY VERIFIED).

| Finding | State on `main` |
|---|---|
| FINDING-1004 (venue-relative levels compared) | Open for contributor and mixed operator bases; also open on branches #11, #14, #15 |
| FINDING-3500 (distance from the hero shown as the user's) | Open: bare "km" |
| FINDING-3501 (duplicates as alternatives) | Open: the origin itself is among the first three for 11 of 51 Scenario A origins (SIMULATED) |
| FINDING-4000 (sequential provider calls) | Present; #11 onwards bound it at 18 s but keep calls sequential |
| FINDING-1006 (OSM hours shown as verified) | Open; drives "Open now (verified hours)" |
| Nearest-200 cap | Sets the search area (2.7 to 10.8 km in A) and drops 30 % of valid alternative pairs |

Similarity groups put temples with forts and palaces, and markets with museums, so a convent can be offered for
Bangalore Palace and labelled "Similar type".

## 4. Which destinations have enough alternatives (brief question 19)

No destination has a verified quieter alternative. As discovery alternatives with only the curated set published
(VERIFIED counts, HYPOTHESIS compatibility rules):

| Scenario A, existing records (51) | Destinations |
|---|---|
| 3 or more compatible alternatives (11) | Bandra Fort, Bangalore Palace, Bangalore Fort, Tippu's Summer Palace, Jawaharlal Nehru Planetarium, Karnataka Government Museum, Museum of Art and Photography, National Gallery of Modern Art (Bengaluru), Visvesvaraya Museum, Vidhana Soudha, Ramakrishna Math |
| 1 or 2 (30) | Juhu, Carter Road and Girgaum beaches, Marine Drive, Nariman Point, Gateway of India, Cubbon Park, Lalbagh, most central Bengaluru malls and others |
| None (10) | Bandstand promenade, ISKCON Juhu, Mount Mary Church, Haji Ali Dargah, Jio World Drive, NMACC, Crawford Market, Byculla Zoo, KR City Market, Russel Market |

The 3 new candidates have no record and were not computed. Several of the "3 or more" set are places that should not
be substituted (Bangalore Palace, Vidhana Soudha), so the usable number is lower. With the full catalogue as the pool,
47 of 51 reach 3 compatible survivors, but they are unenriched and, for heritage, mostly statues.

## 5. Recommended pipeline (not implemented)

1. Remove the origin's own records, sub-features and duplicates.
2. Gate before the 200 cap: published, experience-compatible, within a context radius, travel-feasible (no water or
   ghat crossing without a reviewed link), not closed or restricted, visit-grade, comparable size.
3. Assign the claim tier; order within a tier by experience match, distance or extra travel, freshness, size.
4. At most three alternatives with their reason, source, age and distance reference.
5. Spend paid enrichment only on candidates that passed the gates.

Changing the candidate rule reopens the founder-approved rule in ADR-B034: product decision.

Mark pilgrimage sites and flagship places (Gateway of India, Elephanta, Ajanta, Ellora, CSMT, Shaniwar Wada,
Bangalore Palace, Vidhana Soudha) as **non-substitutable** and offer a better time to visit instead (product
decision).

## 6. Search radius

Starting values, HYPOTHESIS, to apply **only together with the travel-feasibility gate and a cap on extra distance for
the user** (review finding J-23; unresolved disagreement D3 for the 20 km and 30 km values).

| Context | Type | Radius |
|---|---|---|
| City | Malls, culture, parks, lakes, religious, attractions, viewpoints | 5 km |
| City | Markets, shopping streets | 3 km |
| City | Heritage | 10 km |
| City | Zoo, theme park, aquarium | 15 km |
| City | Beaches, national parks, waterfalls, hill walks | 20 km |
| Getaway town | Viewpoints, waterfalls, lakes, attractions | 10 km |
| Getaway town | Heritage, coast | 20 km |
| Excursion (needs approval) | All | 30 km |

Straight line across a creek or harbour badly understates travel (Versova to Madh, Elephanta). Road travel time is
UNAVAILABLE and would need a new routing source, which is out of scope.

## 7. Fallbacks

At launch every response is "no current crowd data". In order: the origin's usual quieter hours (labelled "usual
pattern"), a crowd alert, up to three compatible places labelled "No crowd data", other place types only in a separate
titled list if approved, then an honest empty state naming the reason. Add a visible banner; today the only warning is
behind an information icon. Never widen the radius silently and never show a distance without its reference.

Future concentration risk (everyone sent to the same quiet place) is noted only: keep ranking server-side and count
aggregate impressions later if needed. No redistribution is proposed. Hidden Gems stays UNDER DEVELOPMENT — INTENTIONALLY
DEFERRED.

## 8. Verdict

| Area | Verdict | Why | Smallest actions to the next level |
|---|---|---|---|
| Quiet alternatives readiness | **NOT READY** | FINDING-1004, 3500 and 3501 open; no crowd data on any side; no compatibility gate | Publish a curated, de-duplicated set; gate before the cap; fix the three findings; add the banner; then claims can reach "low for this place" where BestTime covers |

The committed density matrix predates two privacy corrections. A re-run with the corrected flags changes 10 of 184
rows by one survivor each and no verdict (SIMULATED). Sources: `06-recommendations/`, `05-crowd-intelligence/`, `11-review/`.
