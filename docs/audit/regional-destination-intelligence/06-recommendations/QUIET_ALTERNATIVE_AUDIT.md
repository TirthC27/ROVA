# Quiet alternative audit (Agent F)

Audit base `main` at `63bcb0e` (worktree `audit/regional-destination-intelligence`); branches #11, #13, #14 and #15
read with `git show` / `git grep` only. Audit date 2026-12-31 (sandbox clock). Evidence classes follow section 24
of the task brief. Builds on `00-preflight/`, `01-catalogue/`, `02-geography/`, `03-besttime/` and `04-location/`
and cites them instead of repeating their work.

Path prefixes: `BE/` = `backend/app/`; `AQ/` = `android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/`.

Companion files: `CROWD_COMPARABILITY.md`, `GEOGRAPHIC_RADIUS_STRATEGY.md`, `ALTERNATIVE_DENSITY_MATRIX.csv`,
`RANKING_RECOMMENDATIONS.md`, `FALLBACK_STRATEGY.md`.

## 1. Verdict

At launch, Quiet Nearby can show nearby places but cannot show a quieter one. No candidate launch destination has
an alternative with usable crowd data, and the ranking that orders the unverified places does not check
experience type, place identity, quality or travel feasibility.

| # | Finding | Class |
|---|---|---|
| QA-01 | 0 of 170 computed launch candidates have any alternative with usable crowd information. No BestTime mapping, operator feed or contributor history exists for Maharashtra or Bengaluru, and first-party presence feeds no crowd output | VERIFIED (absence); STATICALLY VERIFIED |
| QA-02 | FINDING-1004 is still open on `main` and on every active branch. It also extends to mixed bases (an operator reading compared with a contributor percentile). Agent E reached the same result independently by running the real `rank` on synthetic inputs (`05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md` CI-05) | STATICALLY VERIFIED; Agent E: VERIFIED (real code, synthetic inputs) |
| QA-03 | The BestTime `verified_low` reason says "Quieter than usual for this place right now" while the level only says "at most 40 % of this venue's weekly peak"; the provider's live-vs-usual delta is stored and never used. Agent E reports the same wording defect (CI-06); the unused delta is this audit's addition | STATICALLY VERIFIED |
| QA-04 | FINDING-3500 is still open on `main`: for hero requests every alternative's distance is from the hero and is printed as a bare "km" | STATICALLY VERIFIED |
| QA-05 | FINDING-3501 is still open; on real launch records the origin itself (a duplicate record or a part of it) is among the first three alternatives for 11 of 51 scenario-A origins | STATICALLY VERIFIED; SIMULATED on VERIFIED records |
| QA-06 | With no crowd data, 52 of the 153 first-three alternative slots for scenario A are unusable (the origin itself, a different experience, or a low-quality record); 29 of 51 origins are affected | SIMULATED on VERIFIED records |
| QA-07 | Paid enrichment picks candidates in that same rank order, so the same unusable candidates get first claim on the 3 paid slots: 52 of 153 targets for scenario A | STATICALLY VERIFIED; SIMULATED |
| QA-08 | The nearest-200 cap, not the 15 km radius, sets the search area: 2.7 to 10.8 km for scenario A; 379 of 1,258 valid origin–alternative pairs (30 %) fall outside it | VERIFIED (computation) |
| QA-09 | If only the curated set is published, 11 of 51 scenario-A destinations have 3 or more experience-compatible alternatives; 10 have none | VERIFIED (counts); HYPOTHESIS (rules) |
| QA-10 | Open status, accessibility, seasonal restriction and temporary closure cannot gate alternatives: 401 of 2,967 surviving origin–alternative pairs have parsed OSM hours (published as "verified", FINDING-1006), and no field exists for the rest | VERIFIED; STATICALLY VERIFIED |
| QA-11 | FINDING-4000 is still present on `main`; `perf-batch3` bounds the wait with an 18 s deadline but keeps the calls sequential | STATICALLY VERIFIED (cites Agent C) |

## 2. What was run

| Check | Result |
|---|---|
| Source reading on `main` and branch heads for `quiet.py`, `router.py`, `engine.py`, `besttime/read.py`, `besttime/service.py`, Android Quiet Nearby | Line references below |
| `agent-f/density.py` over the Phase 0 India extract (5,872 active records in Maharashtra and the Bengaluru box Agent B used) and Agent A's inventory flags | `ALTERNATIVE_DENSITY_MATRIX.csv` (184 rows, 170 computed, 14 UNAVAILABLE). Runtime about 4 s; no database, no network |
| `agent-f/summarise.py`, `cap_effect.py`, `scale_check.py`, `probe.py` | Aggregates quoted here (`agent-f/summary.txt`) |
| Backend tests | **Not run.** `tests/test_crowds.py` and `tests/besttime/test_service.py` need PostgreSQL/PostGIS on a shared port (`backend/tests/conftest.py:138-170`, per Agent C), which this audit may not use. Test bodies were read |
| Android tests | **Not run** (`ANDROID_HOME` unset, Agent D). Source read only |
| Provider calls | None. No credit used |

`git status` in the worktree shows only untracked audit folders; no file outside `06-recommendations/` and the
scratch folder was written by this agent.

## 3. What is implemented

Request path for `GET /quiet-nearby` on `main`:

1. Origin: `destination_id` gives the hero's point; otherwise `lat`/`lon` (`BE/domains/crowds/router.py:451-467`).
   The user's location is not used when a hero is given.
2. Candidates: the nearest 200 active records within `radius_m` (default 15,000), any category
   (`BE/domains/crowds/quiet.py:53-63`; `router.py:440`).
3. Exclusions: known closed now (`open_now is False`, `closed`, or `typically_closed` without confirmed open hours)
   (`quiet.py:82-86`); places with current evidence that are as busy or busier than a comparable origin
   (`quiet.py:97-98`); places with current evidence that are not `low` when there is no comparable origin
   (`quiet.py:116-117`).
4. Label: `verified_quieter`, `verified_low` or `unverified` (`quiet.py:87-128`; contract text
   `BE/domains/crowds/schemas.py:186-191`).
5. Score: `0.45 × crowd + 0.25 × proximity + 0.20 × category similarity + 0.10 × theme` (`quiet.py:9-12`, `146`).
   With no crowd data every candidate gets crowd 0.2 (0.35 or 0.1 with a typical week).
6. Order: verified first, then score (`quiet.py:166-167`). Server default `limit` 10 (`router.py:441`); Android keeps
   up to 10 (`AQ/QuietNearbyViewModel.kt:476`, `534`).
7. Paid path (`fetch=demand`, origin given, BestTime configured): origin refresh, then up to 3 enrichments in rank
   order, 12-credit cap, one run per origin per local hour (`router.py:470-508`;
   `BE/domains/crowds/besttime/service.py:1027-1079`; `BE/core/config.py:138`).

`perf-batch3` changes the candidate query to a column projection and attaches photos after ranking; the comparison,
exclusion, score, distance and cap rules are the same (`git diff 63bcb0e origin/backend/perf-batch3 --
backend/app/domains/crowds/quiet.py`). STATICALLY VERIFIED.

ADR-B034 records that the founder approved keeping the "frozen Quiet Nearby candidate-selection rule"
(`docs/ARCHITECTURE_DECISIONS.md:786-787`). Changing the candidate set (section 9, `RANKING_RECOMMENDATIONS.md`) is
therefore a product decision, not a defect fix.

## 4. Factor coverage

| Factor (brief section 15) | Used today? | How / gap | Evidence |
|---|---|---|---|
| Current crowd information | Yes | Level from cached condition; at launch none exists (QA-01) | `quiet.py:77`, `92-117` |
| Crowd source | Partly | Only `provider_live` is kept out of cross-venue comparison (QA-02) | `quiet.py:89-91` |
| Observation freshness | Yes, indirectly | Conditions carry `valid_until`; Android downgrades expired evidence to unverified | `AQ/QuietNearbyViewModel.kt:82-85`; `read.py` live expiry (Agent C section 4) |
| Confidence | Partly | Scales the crowd component (`CONF`, default 0.85 when absent); BestTime has none | `quiet.py:29`, `94` |
| Geographic distance | Yes | Straight line from the search centre; proximity weight 0.25 | `quiet.py:129` |
| Distance from the user | **No** for hero requests | Not computed or returned (QA-04) | `router.py:453-467` |
| Distance from the original destination | Yes | Same number as `distance_m` | `quiet.py:147-158` |
| Destination category | Yes | Weight 0.20, no filter; anything in 200 can rank | `quiet.py:132-140` |
| Experience similarity | Weakly | Similarity groups put `religious_site` with forts and palaces (`heritage`) and `market` with museums (`culture`) | `backend/migrations/versions/20261217_0002_integrity_and_reference_data.py:121-126`; `backend/app/domains/discovery/venues/config/venue_rules.yaml:68-84` |
| Opening status | Partly | Excludes known closed; OSM hours published as verified (FINDING-1006, Agent A CAT-08) | `quiet.py:82-86`, `144-145`; `BE/domains/discovery/service.py:224-249` |
| Expected availability | No | No temporary closure, ticket or capacity field | `00-preflight/MISSING_DATA_DEPENDENCIES.md` section 1 |
| Accessibility | No | No field | same |
| Travel feasibility | No | No travel time; water and ghat barriers ignored | `GEOGRAPHIC_RADIUS_STRATEGY.md` section 3.3 |
| Destination uniqueness | No | A pilgrimage temple or a flagship monument is treated as substitutable | – |
| Seasonal restrictions | No | Monsoon orders, ferry and toy-train suspensions have no field (Agent B G7) | `02-geography/REGIONAL_COVERAGE_STRATEGY.md` section 3 |
| Duplicate prevention | No | No read-time suppression (QA-05) | `quiet.py:53-168` |

## 5. Re-verification of the integration audit's findings

Checked against current source only as far as this section needs. "Open" means the behaviour the finding describes
is still in the code.

| Finding | `main` (`63bcb0e`) | Active branches | Evidence |
|---|---|---|---|
| FINDING-1004 (venue-relative levels compared) | **Open.** Only `provider_live` is excluded; the committed test asserts `verified_quieter` between two `rova_contributor_sample` levels. Not reachable in a default live configuration because no contributor or operator data flows | **Open** on #11 (`quiet.py:91`), #14 (`:151`), #15 (`:154`) | `quiet.py:89-106`; `backend/tests/test_crowds.py:178-211`; `CROWD_COMPARABILITY.md` section 4.1 |
| FINDING-3500 (hero distance shown as the user's) | **Open.** Android sends only `destination_id`; tile prints the hero distance as a bare "km"; the "km from …" string is unreferenced | Backend unchanged on #15 (`quiet.py:216-217`); the branches carry older Android | `CrowdRepositories.kt:96-99`; `QuietNearbyScreen.kt:454-455`, `578`; `strings.xml:31-32`; `GEOGRAPHIC_RADIUS_STRATEGY.md` section 2.2 |
| FINDING-3501 (duplicates as separate alternatives) | **Open.** No suppression in `quiet.py` or `discovery/service.py`; on real launch records the effect is larger than in the Goa fixtures (section 7.3) | **Open** on #15 | `quiet.py:53-168`; Agent A `01-catalogue/DUPLICATION_AUDIT.md` section 6 |
| FINDING-4000 (sequential provider calls before first render) | **Open.** Android awaits `/explore`, then `/quiet-nearby` with `fetch=demand` on first load (`AQ/QuietNearbyViewModel.kt:165`, `242`, `267`); enrichment loop is sequential (`service.py:1058-1079`) | #11 onwards add an 18 s response deadline; calls stay sequential | Agent C `03-besttime/EXISTING_INTEGRATION_AUDIT.md` section 11 |
| FINDING-1006 (OSM hours as verified) | Open; drives the "Open now (verified hours)" reason | `perf-batch3` keeps the reason (`quiet.py` diff) | Agent A CAT-08 |
| FINDING-510 (Explore shows no destinations) | Not re-checked here; relevant because Quiet Nearby's hero comes from Explore's Nearby Favourites (`AQ/QuietNearbyViewModel.kt:262-267`) | – | Phase 0 table |

## 6. Density method (matrix column guide)

Each computed row of `ALTERNATIVE_DENSITY_MATRIX.csv` is one candidate launch destination from Agent B's shortlist.
The stages run in this order, all inside the row's `radius_km_applied` (`GEOGRAPHIC_RADIUS_STRATEGY.md` section 4),
all straight-line:

| Column | Definition | Class |
|---|---|---|
| `nearby_destinations_R` | Active catalogue records within R, any category, excluding the origin record | VERIFIED |
| `category_compatible_R` | … whose experience type is compatible with the origin's (Agent F table in `RANKING_RECOMMENDATIONS.md` section 3; stricter than ROVA's similarity groups) | VERIFIED count, HYPOTHESIS rule |
| `geographically_reasonable_R` | … not separated from the origin by water (Mumbai ↔ Raigad district, Elephanta island box) | ESTIMATED rule |
| `with_usable_crowd_information` | … with a current crowd condition or a BestTime mapping. 0 everywhere: none exists in the dump or any database | VERIFIED (absence) |
| `records_of_origin_itself_removed` | Records that are the origin under another record: Agent A likely group, shared name key within 1 km (3 km for large or linear places), spelling ratio ≥ 0.85 within 300 m, same category within 50 m, or a point inside the origin's polygon | ESTIMATED rule |
| `without_duplicated_identities` | Remaining candidates after collapsing each duplicate group to one (same rules between candidates) | ESTIMATED rule |
| `surviving_quality_filters` | … that pass Agent B's visit-grade proxy and carry none of Agent A's flags `tiny_park_under_1000m2`, `numbered_sub_feature_name`, `generic_name_only`, `private_residence_suspect` | VERIFIED count, HYPOTHESIS rule |
| `surviving_and_provider_type_plausible_HYPOTHESIS` | Survivors of a type Agent C rates likely or uncertain for BestTime coverage | HYPOTHESIS |
| `surviving_monument_or_generic_attraction` | Survivors in `monument`, `tourist_attraction`, `landmark`; these categories include statues and odd entries, so the count is an upper bound | VERIFIED count |
| `catalogue_alternatives_verdict` | NONE (0 survivors), THIN (1-2), ADEQUATE (≥ 3), full catalogue as the pool. The threshold 3 follows Agent B's assumption | ESTIMATED |
| `curated_pool_*` | Same stages with only shortlisted records of the same or an earlier scenario as the pool | VERIFIED count |
| `rova_current_*`, `rova_sim_*` | Today's candidate set (nearest 200 within 15 km) and today's score with no crowd data (crowd 0.2, no theme, `quiet.py:119-146`), first three ranked; `rova_sim_paid_enrichment_targets_unusable` applies the enrichment order of `service.py:1027-1079` with an empty mapping table | SIMULATED on VERIFIED records |

Limits: distances are haversine on catalogue points (ROVA uses PostGIS geography; the difference is well under
1 %). Opening hours are not evaluated at a time of day. The 14 new candidates without a record are UNAVAILABLE in
every column. For the 11 Bengaluru excursions, neighbours outside Agent A's inventory have only the tiny-park flag
recomputed (`flags_fully_assessed = False`). Categories are the stored ones; Agent A found miscategorised records
(Bandra Fort as `park`, Bibi Ka Maqbara as `garden`), and those propagate.

Privacy: names of records Agent A flagged as suspected private residences are withheld in the CSV. Three further
records typed `tourist_attraction` are the private homes of public figures in Mumbai and carry no Agent A flag
(OSM `[withheld-residence-14]`, `[withheld-residence-10]`, `[withheld-residence-03]`). This audit withholds their names and excludes them
from survivors; one of them is the first alternative today's ranking gives for Bandstand promenade. They should be
deactivated with the records in Agent A CAT-09.

Correction round 1 (`11-review/CORRECTION_ROUND_1.md`, J-33): the inventory now flags these three records
`private_residence_suspect` and withholds their names. The same round withheld three more names
(`[withheld-residence-13]`, `[withheld-residence-01]`, `[withheld-residence-08]`). The simulation above ran before that and did not
exclude those three, so a survivor count near them can be one too high. The counts were not recomputed.

Correction round 2 (`11-review/CORRECTION_ROUND_2.md`, J-33) withheld four more names, all typed `castle`
(`[withheld-residence-02]`, `[withheld-residence-05]`, `[withheld-residence-06]`, `[withheld-residence-11]`). A re-run of an unmodified copy of
this simulation with all fourteen flags, compared with `ALTERNATIVE_DENSITY_MATRIX.csv`, changes 10 of 184 rows by
one survivor each. Six are the round 1 rows the independent review reported (none at its applied radius). The other
four are in LONAVALA-KHANDALA: `RB-058`, `RB-064` and `RB-065` lose one survivor at their applied 20 km radius and at
30 km, and `RB-059` loses one at 30 km. No `catalogue_alternatives_verdict` or `curated_pool_verdict` changes
(SIMULATED). The CSV keeps the original counts.

## 7. Results

### 7.1 Full catalogue as the pool

| Scenario (cumulative) | Candidates computed | ADEQUATE | THIN | NONE |
|---|---|---|---|---|
| A | 51 | 47 | 1 | 3 |
| B | 103 | 94 | 4 | 5 |
| C | 170 | 152 | 10 | 8 |

The catalogue has enough records near almost every candidate. They are unenriched OSM records (no description, no
photo, Agent A CAT-01), and for heritage origins most survivors are statues: 17 of Gateway of India's 29, 12 of
Shaniwar Wada's 15. ADEQUATE here is a count, not a quality judgement.

### 7.2 Curated set as the pool

| Candidates first in scenario | ADEQUATE | THIN | NONE |
|---|---|---|---|
| A (pool: A) | 11 | 30 | 10 |
| B (pool: A + B) | 12 | 23 | 17 |
| C (pool: A + B + C) | 21 | 25 | 21 |

Scenario-A destinations with **no** compatible curated alternative within the context radius: Bandstand promenade,
ISKCON Juhu Temple, Jio World Drive, Mount Mary Church, Nita Mukesh Ambani Cultural Centre, Crawford Market,
Veermata Jijabai Bhosale Zoo, Haji Ali Dargah, Krishna Rajendra City Market, Russel Market. Most of the THIN ones are
pairs that only offer each other (Marine Drive ↔ Nariman Point, Kamala Nehru Park ↔ Hanging Gardens, Juhu ↔ Carter
Road beaches, Garuda Mall ↔ One MG Road ↔ UB City). The best-served cluster is central Bengaluru's museums (4 each
within 5 km). VERIFIED (computation).

### 7.3 What today's ranking would show

Simulation of `quiet.rank` with no crowd data, full catalogue loaded, first three alternatives per origin:

| Scenario (cumulative) | Origins | Unusable slots | Origins with ≥ 1 | Origin itself in first three | Origin itself anywhere in the 200 |
|---|---|---|---|---|---|
| A | 51 | 52 of 153 | 29 | 11 | 20 |
| B | 103 | 99 of 309 | 55 | 19 | 36 |
| C | 170 | 169 of 510 | 90 | 30 | 48 |

Examples (names as stored in the catalogue):

* Juhu Beach → first alternative "Juhu Beach", a second record of the same beach whose point is 2.3 km away.
* Dr. Bhau Daji Lad Museum → "भाऊ दाजी लाड संग्रहालय", the same museum under its Marathi name, 0.0 km.
* Nehru Planetarium → "Nehru Planetarium", 0.4 km. Shivaji Park → "Shivaji Park", 0.2 km. Belapur Fort → "Belapur
  Fort", 0.4 km. Wilson Point → "Wilson Point", 0.4 km.
* Bangalore Palace → three religious sites (Maria Sadan, Mount Carmel Convent, Sri Sarada Matha), each labelled
  "Similar type: Religious site" by `quiet.py:138-140`. Across scenario C, 11 of 28 heritage origins get a religious
  site in the first three.
* Ajanta, Ellora, Pandav Leni → numbered caves inside the same site ("Cave 23", "21").
* Bandstand promenade → a celebrity's private house typed `tourist_attraction`, a church, a beach.

With a paid demand request and an empty mapping table, `besttime.enrich` would try the same candidates first
(`service.py:1027-1079` skips only unsupported categories): 52 of 153 scenario-A enrichment targets are unusable,
and for Juhu Beach the first paid lookup would go to its own duplicate (Agent C BT-003 describes the credit side).
SIMULATED on VERIFIED records; the path needs `besttime_live_enabled` and configured keys.

### 7.4 Destinations that cannot give a useful alternatives experience

| Group | Destinations | Why | Class |
|---|---|---|---|
| No catalogue record | Colaba Causeway, Church Street, MG Road and Brigade Road, Linking Road, Siddhivinayak (Prabhadevi), Dagdusheth Halwai Ganpati, Fergusson College Road, Commercial Street, Indiranagar 100 Feet Road, Jayanagar 4th Block, Mandwa jetty, Pawna Lake, Khadakwasla Dam, Koramangala food area | Cannot be computed; coordinates not sourced | UNAVAILABLE |
| Every launch destination today | all 170 | No crowd data on any side, so no quieter claim is possible | VERIFIED (absence) |
| Pilgrimage and worship sites | 16 religious sites in the shortlist, 2 of them without a record (ISKCON Juhu, Haji Ali, Mount Mary, Trimbakeshwar, Sita Gufa, Kasba Ganpati and others) | A visitor to a specific shrine is not served by another faith's or another deity's site; the category match counts Ramakrishna Math as an alternative to Saint Mark's Cathedral. Offer a better time, not a substitute | HYPOTHESIS (product judgement) |
| Unique flagship sites | Gateway of India, Elephanta Caves, Ajanta, Ellora, Chhatrapati Shivaji Maharaj Terminus, Bangalore Palace, Shaniwar Wada | Survivors are statues or sub-features; Elephanta is an island (1 survivor, a cannon on the island) | VERIFIED counts; HYPOTHESIS judgement |
| Catalogue NONE or THIN at context radius | Bandstand promenade, Mahatma Phule Mandai, Madiwala Market, Sinhagad Fort (at 10 km), Imagica, Sula Vineyards, Yeoor Hill, Shinde Chhatri, Ramkund, ParSEC Whitefield | Too few same-experience records nearby | VERIFIED counts |
| Bengaluru excursions | Nandi Durga, Savanadurga, Shivagange Betta, Makalidurga and the other 7 | Alternatives are 10 to 30 km apart; switching is a different trip; product-owner approval needed for all of them | VERIFIED counts; classification from brief section 3 |
| Mumbai beaches for crowd-backed claims | Juhu, Carter Road, Girgaum Chowpatty, Versova, Mahim | 8 to 11 beach alternatives exist, none of a type BestTime is expected to cover | VERIFIED counts; HYPOTHESIS (coverage) |

## 8. Scenario evaluation (brief section 15)

Summarised here; distances and counts in `GEOGRAPHIC_RADIUS_STRATEGY.md` section 3.3.

| Scenario | Comparable experience nearby? | Crowd evidence possible? | Assessment |
|---|---|---|---|
| Crowded beach (Juhu) | Partly: Versova, Carter Road, Danda are smaller beaches with fewer facilities (HYPOTHESIS) | Unlikely from BestTime (0 of 4 beaches forecast in ROVA's probes, Agent C) | Offer "other beaches nearby, no crowd data" or the origin's quieter hours, never "quieter" |
| Crowded café | Not in catalogue | BestTime's best type, but ROVA has no cafés | UNAVAILABLE; product decision (Agent B decision 2) |
| Crowded mall | Yes in central Bengaluru (Garuda, One MG, UB City within 2.6 km); thin in BKC | Likely the best-covered type (Agent C) | The one scenario where "low for this place" readings on both sides are plausible soon. Still not "less crowded than", because malls differ in size |
| Crowded public garden (Cubbon Park) | Only Lalbagh and a few large parks are of similar scale (7 of 54 survivors ≥ 10 % of its area) | Uncertain for large parks | Needs a size rule; without it, ROVA offers pocket parks |
| Crowded hill station | Inside the town yes (Matheran's viewpoints); another hill station no | Viewpoints unlikely; town-level crowding is not a venue measure | Alternatives are points within the same town; seasonal orders must gate them |
| Crowded heritage site | Few true peers; category over-counts (statues) | Uncertain; likely for ticketed city forts | Needs editorial "comparable to" links for flagship sites |

## 9. Recommendations (summary)

Detailed in `RANKING_RECOMMENDATIONS.md` and `FALLBACK_STRATEGY.md`. None is implemented; several change product
behaviour and need the product owner.

1. Keep `verified_quieter` for absolute, same-kind evidence only (FINDING-1004 resolution, extended to mixed bases).
   Backend, small.
2. Use the provider's live-vs-forecast delta for "quieter than usual", or change the `verified_low` text to "Low for
   this place right now". Backend, small; wording needs product approval.
3. Fix FINDING-3500 as the integration audit proposed (Android, no contract change), or add a user distance.
4. Suppress the origin's own records and duplicate candidates at read time, and review duplicates inside the
   curated set (Agent A section 7).
5. Filter by experience compatibility, quality and travel feasibility **before** the 200 cap; enrichment then spends
   only on usable candidates. Changes the frozen candidate rule (ADR-B034): product decision.
6. Mark pilgrimage and flagship sites as non-substitutable; offer "better time to visit" instead.
7. Add curated fields for size class, seasonal or temporary restriction and reviewed hours for the launch set.

## 10. Not established

* Whether any launch destination has BestTime coverage (REQUIRES AUTHORISED PROVIDER VALIDATION; Agent C's plan).
* Whether users accept a 5 km city radius or a 20 km beach radius (no usage data).
* Travel times (no routing source).
* Ground truth for the duplicate and same-place rules (Agent A's candidate groups are not ground-verified).
* Device behaviour of the Quiet Nearby screen (no Android build or device test).
