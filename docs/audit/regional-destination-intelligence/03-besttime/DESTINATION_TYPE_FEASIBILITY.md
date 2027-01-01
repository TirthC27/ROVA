# BestTime usefulness by destination type (Agent C)

No BestTime call was made. Nothing here is verified venue coverage for Maharashtra or Bengaluru: there is none
(`EXISTING_INTEGRATION_AUDIT.md`, BT-001). Each row keeps five things apart:

1. **Catalogue**: how many records of that type ROVA has (VERIFIED, `00-preflight/EXISTING_CATALOGUE_STATUS.md`, section 4).
2. **ROVA rule**: whether ROVA would ask BestTime at all, and how far away it would accept the provider's point
   (STATICALLY VERIFIED, `backend/app/domains/crowds/besttime/matching.py`).
3. **Provider documentation**: what BestTime says about that kind of place (DOCUMENTED, `OFFICIAL_CAPABILITIES.md`).
4. **Recorded probes**: ROVA's 31-venue sample from 2026-12-25 (DOCUMENTED (ROVA record),
   `docs/backend/besttime/coverage_sample.json`). Mostly outside India; none in the launch regions.
5. **Likelihood**: this agent's judgement of useful coverage. Always a HYPOTHESIS until the controlled validation
   (`CONTROLLED_VALIDATION_PLAN.md`) runs.

## 1. Facts that apply to every type

* BestTime forecasts point venues ("Points of Interest") that are public businesses with roughly 100+ visitors a
  week (docs L58-66, L90). Its numbers are relative to that venue's own busiest hour, never counts (docs L25, L80).
* Live data exists only for "select high-traffic venues" (docs L39). In ROVA's sample, live data came back for 6 of
  10 requests worldwide and 0 of 2 in India (`docs/backend/besttime/SPRINT2_REPORT.md:113-131`).
* A provider venue is accepted only if it lies within a size-based distance of the ROVA point (300 m compact,
  800 m medium, 1,500 m large; with a mapped boundary up to √(area/π) + 300 m, capped at 5 km), its name is similar
  enough, its type is compatible, and it carries no commercial word the ROVA name lacks
  (`matching.py:32-67`, `340-420`). STATICALLY VERIFIED.
* The matcher answers "is this the same named place?". It cannot answer "does this provider's signal describe the
  whole place?". BestTime does not publish how a venue's signal footprint relates to an area. UNAVAILABLE.

## 2. Matrix

| Type | Catalogue MH / BLR | ROVA rule | Provider documentation | Recorded probes | Does a provider venue represent the place? | Likelihood of useful coverage (HYPOTHESIS) |
|---|---|---|---|---|---|---|
| Cafés | no café category in either region | not in catalogue, so never asked | named as a core venue kind (docs L17, SRC-5) | none | yes, a café is a single POI | **Likely** for busy cafés, but ROVA has no café destinations, and a café is not a destination in ROVA's catalogue model |
| Restaurants | no restaurant category | not in catalogue; `RESTAURANT`, `CAFE`, `BAR` types are **rejected** for every non-shopping place (`matching.py:134-139`, `145-165`) | core venue kind (docs L60) | none | yes | Likely for the venue itself; **not usable** as a crowd signal for a nearby beach, fort or park (see section 3) |
| Shopping malls | 218 / 72 | asked; medium size (800 m); `SHOPPING_CENTER`, `SHOPPING` allowed (`matching.py:76-80`, `121-123`) | "Shops, Malls" named (docs L62) | The Dubai Mall matched (UAE, 83 m, `SHOPPING_CENTER`); live not requested | yes, one building with defined entrances | **Likely** for large malls (Phoenix Market City, Orion Mall, Palladium). Highest expected match rate of all launch types |
| Beaches | 84 / 0 | asked; large (1,500 m, more with boundary) | not named; types `SWIMMING`, `TOURIST_DESTINATION`, `PARK` exist | **0 of 4 forecast**: Calangute (Goa), Bondi and Hyams (Australia) returned HTTP 404 `forecast_unavailable`; Butterfly Beach (Goa) timed out. Each charged 1 credit | weak: a beach is kilometres long; Juhu Beach is two catalogue records whose points are too far apart to be aliases (`agent-c/matcher_simulation.json`, S8) | **Unlikely.** Plan for no BestTime data on beaches unless validation shows otherwise |
| Public parks | 1,912 / 554 | asked; large (1,500 m) | parks named (docs L17); `PARK`, `NATIONAL_PARK` types | 6 of 7 big-city parks matched (Rizal, Stanley, Retiro, Luxembourg, Englischer Garten, Vondelpark); Gardens by the Bay ambiguous; live available at 4 of 5 requested. No Indian park probed | moderate for large urban parks with gates; a 61 ha park (Cubbon Park) could map to a POI up to 1.5 km from ROVA's point (`matcher_simulation.json`, S6) | **Uncertain** for Cubbon Park and Lalbagh; **unlikely** for the many small neighbourhood parks (parks are 45 % of MH and 49 % of BLR records), which probably fall below 100 visitors a week |
| Gardens | 173 / 19 | asked; medium (800 m); `BOTANICAL_GARDEN` allowed | `BOTANICAL_GARDEN` type exists | none | as for parks | **Uncertain**; Lalbagh Botanical Gardens is catalogued as `park`, not `garden` |
| Large open tourist areas (promenades, precincts: Marine Drive, Bandstand) | inside `tourist_attraction` 203 / 27 and `viewpoint` 131 / 1 | asked; medium (800 m) | `TOURIST_DESTINATION`, `SCENIC_POINT` exist | none in India | weak: a promenade has no single entrance; one POI covers an unknown part | **Uncertain to unlikely**; even a match describes the provider's POI, not the whole stretch |
| Forts | 295 / 2 | asked; compact (300 m, more with boundary: Sinhagad's 38 ha gives about 650 m) | `HISTORICAL`, `TOURIST_DESTINATION` | Chapora Fort (Goa) matched at 165 m as `TOURIST_DESTINATION`, typical week returned, live not requested | good for a fort with one gate; weak for large hill forts | **Uncertain**: likely for city forts with ticketed entry (Shaniwar Wada), uncertain for remote hill forts with thin phone signal (HYPOTHESIS) |
| Hill stations | no `hill_station` records; places such as Lonavala, Mahabaleshwar are not destinations (Phase 0, section 5) | `hill_station` is on the ineligible list: **never asked** (`matching.py:23-28`) | a town is not a POI | none | no | **Not applicable.** Only individual points inside a hill station (viewpoints, lakes, temples) can be asked |
| Waterfalls | 40 / 0 | asked; medium (800 m); nature and water types allowed | not named; `NATURE_RESERVE`, `TOURIST_DESTINATION` exist | Dudhsagar Falls (Goa) matched at 131 m as `NATURE_RESERVE`, typical week yes, live not available; Multnomah Falls (US) matched, live not available | moderate when one viewpoint is the destination | **Uncertain.** Most Maharashtra waterfalls draw visitors in the monsoon. A typical week reflects recent weeks only (docs L94), and ROVA rarely refreshes it (BT-002), so an off-season week may be shown in season or the reverse (HYPOTHESIS) |
| Religious sites | 267 / 233 | asked; compact (300 m); `HINDU_TEMPLE`, `TEMPLE`, `MOSQUE`, `CHURCH` allowed | these types exist | none probed; Taj Mahal (a historic site) was not forecastable | good: a temple compound with gates | **Likely** for major temples (ISKCON Bengaluru, Siddhivinayak), **uncertain** for small shrines. Festival-day crowds are not modelled in a typical week (docs mention only `special_day` opening overrides) |
| Shopping streets (Church Street, Commercial Street, Colaba Causeway) | `shopping_district` 0 / 3 (KR City Market, two "Bengaluru Santhe"); none of the named streets is a destination. `market` 195 / 40 includes single shops (for example "Homemart", "Nitin Stores") | asked as `shopping_district` / `market` | BestTime forecasts the shops, not the street | none | **no**: a street is many POIs, each relative to its own peak; averaging them is not meaningful because the units are venue-relative (docs L25) | **Unsupported as an area.** A single anchor POI on the street could be used only if the product labels it as that POI |
| Entire neighbourhoods (Indiranagar, Koramangala, Whitefield) | not destinations; some exist as `places` areas (Phase 0, section 5) | never asked | no area-level forecast documented. Venue Filter returns venues inside a radius (docs L2000-2200), not an area value | none | no | **Unsupported.** Any "how busy is Indiranagar" figure would be ROVA's own aggregate of venue-relative numbers, which BestTime's units do not support |

Other launch-relevant types, briefly: museums (86 / 29) are the best-evidenced type in the sample (8 of the 11 records
categorised `museum` matched, including Goa State Museum; Pergamonmuseum and Islamic Arts Museum Malaysia were not
forecastable; Galleria degli Uffizi was ambiguous), so
**likely**. Caves (137 / 0) are never asked because `cave` is ineligible (`matching.py:23-28`); the major cave sites
are catalogued as `archaeological_site` (Ajanta, Ellora, Karla, Kanheri) or `historic_site` (Elephanta Caves) and
**are** asked. Lakes (21 / 6) behave like large parks.

## 3. Nearby business is not the destination

ROVA's matcher already refuses to treat a nearby business as a natural or heritage place. In the simulation
(`agent-c/matcher_simulation.py`; real ROVA rows, synthetic provider venues):

| Case | Synthetic provider venue | Decision | Rule |
|---|---|---|---|
| S3 | "Juhu Beach Cafe", type `CAFE`, 150 m from Juhu Beach | rejected: `incompatible_type`, `commercial_name` | `matching.py:134-139`, `230-237`, `364-368` |
| S4 | "Juhu Beach", type `OTHER`, detailed type `restaurant`, 120 m | rejected: `incompatible_type` | `matching.py:145-152` |
| S5 | "Juhu Beach", type `TOURIST_DESTINATION`, 1.2 km | matched | large-type 1,500 m limit |
| S6 | "Cubbon Park", type `PARK`, 900 m | matched | large-type 1,500 m limit |

SIMULATED. S3 and S4 show the rule the brief asks for holds in code. S5 and S6 show the remaining risk: a correctly
named POI up to 1.5 km away is accepted, and nothing tells ROVA whether that POI's crowd describes the part of the
beach or park the user will visit. The validation plan therefore spot-checks the provider's coordinates against the
destination's boundary.

## 4. What this means for the launch footprint (for agents B, E, F and I)

* Expect BestTime to cover malls, large temples, museums and some city forts and large parks, and to cover
  beaches, promenades, waterfalls, small parks, shopping streets and neighbourhoods poorly or not at all. HYPOTHESIS.
* The types a Maharashtra launch leans on most (beaches, forts, viewpoints, waterfalls) are the weakest or least
  evidenced. Bengaluru's central candidates (malls, Cubbon Park, Lalbagh, ISKCON, Bangalore Palace, museums) are
  better suited. HYPOTHESIS from type and probe evidence; no launch-region venue has been tested.
* Wherever BestTime has nothing, ROVA shows `unavailable`, never "quiet" (`EXISTING_INTEGRATION_AUDIT.md`
  section 5). A launch built mainly from weak types would show mostly `unavailable` crowd states until first-party
  signals exist.
* Coverage for each candidate must be established by the controlled validation, not inferred from India being
  listed as a country (SRC-4).
