# Executive summary

> **Status (2026-12-31):** accepted as a planning baseline. The 54 destinations below are provisional validation
> candidates. The BestTime validation has not been run and the clarification e-mail has not been sent. Background
> location has not been removed. See `PUBLICATION_NOTES.md`.

ROVA regional destination and crowd intelligence audit. Code base `main` at `63bcb0e`, audit date 2026-12-31 (sandbox
clock). This was research and planning only: no application code, schema or database changed, and no BestTime call was
made. The independent review ran three rounds and ended **APPROVED**, with five disagreements left open.

## The short answer

* **ROVA is not ready to launch in either region.** The catalogue has 4,231 Maharashtra and 1,130 Bengaluru-city
  records, and none has a photo, a description, a human review or a BestTime mapping. Explore shows no destinations to
  anyone, and there is no way to publish a selected set.
* **Launch 54 destinations in four clusters first:** South Mumbai, Bandra–Juhu, Central Bengaluru and
  Lalbagh–Basavanagudi–Jayanagar.
* **Crowd coverage for those places is unknown.** A validation capped at 36 BestTime forecast credits, on 12 places,
  would show whether the crowd promise holds. It needs your written approval.
* **The first-party location system gives no crowd signal today** and should not be a launch dependency.
* **The architecture is enough.** FastAPI, PostgreSQL with PostGIS and the existing job queue and credit ledger cover
  the launch. The work is curation, content, a publication filter, correctness fixes and protection of paid calls.
* **Cost:** live crowd data has a floor of $96 to $119 a month (₹8,989 to ₹11,143 before tax). That figure assumes
  BestTime allows one fetched reading to be shown to many users, which it has not confirmed.

## Four things to decide now

| # | Decision | Recommendation |
|---|---|---|
| 1 | Confirm the 54-destination first launch, and say whether you hold a curated list outside GitHub | Confirm; your own list would take precedence |
| 2 | Approve the BestTime validation (36 forecast credits) and send the clarification e-mail on caching and sharing | Do both |
| 3 | Keep background location in the launch build? | Remove it. Google's fine-location declaration is also mandatory from 2027-01-27 |
| 4 | Set a monthly external budget | Choose the plan after the validation |

## Evidence classes

VERIFIED (actual records), STATICALLY VERIFIED (source read), DOCUMENTED (official or recorded source), ESTIMATED
(calculation from stated assumptions), SIMULATED (synthetic inputs), HYPOTHESIS (judgement), UNAVAILABLE, REQUIRES
AUTHORISED PROVIDER VALIDATION. No device, emulator or live database was used.

## The 30 founder questions

### Catalogue

**1. How many existing ROVA destinations were actually discovered?**
1,199,311 records in 14 countries, of which 34,462 are in India, 4,231 in Maharashtra and 1,130 in Bengaluru city (130
more in Bengaluru Urban outside it). They are unreviewed OpenStreetMap venues, not a curated list. The repository also
holds 303 Goa demo destinations. **VERIFIED.**

**2. Where is the current private destination catalogue located?**
In `rova_catalogue_2026-12-26.dump`, a release asset (tag `catalogue-2026-12-26`) of the private repository
`TirthC27/ROVA-DEV-DATA`. The audit downloaded it read-only and its SHA-256 matched. It is not loaded into any live
database. **VERIFIED.** Whether you hold another curated list outside GitHub is **UNAVAILABLE** from the cloud.

**3. Can the existing catalogue be reused?**
Yes. It gives stable ids, points, categories and many boundary polygons, so seeding means curating records. It gives no
descriptions, photos, popularity, curation state or BestTime ids. A fresh OpenStreetMap import would change every id.
**VERIFIED.**

**4. How many verified destinations currently exist in Maharashtra?**
**Zero** have been reviewed by a person. 4,231 unreviewed records exist. **VERIFIED.**

**5. How many verified destinations currently exist in Bengaluru?**
**Zero** reviewed. 1,130 unreviewed records exist inside the city. **VERIFIED.** The city boundary used here matches a
news report's area within 0.7 % and is not confirmed against the gazette (**HYPOTHESIS**).

### Launch scope

**6. Which geographic clusters should launch first?**
South Mumbai (19 destinations), Central Bengaluru (16), Bandra–Juhu (10) and Lalbagh–Basavanagudi–Jayanagar (9). Then
Pune, Lonavala–Khandala and selected suburbs, behind gates. **HYPOTHESIS** (editorial selection; no visitor or
popularity data was used).

**7. What is the minimum useful destination catalogue size?**
**No measured minimum can be given**, because ROVA has no usage data. 54 is the smallest footprint this audit found with
dense alternatives in both regions (**HYPOTHESIS**). It is thin on the strict test in question 19. The community
workflow's target of about 100 profiles matches the 113-destination option.

**8. Which destination categories should be prioritised?**
Shopping malls and museums first (most likely to have crowd data), then selected religious sites, ticketed heritage and
major parks, then beaches and seafront (high demand, unlikely to have crowd data). Cafés and restaurants are excluded
from the catalogue by rule, and Church Street, MG Road and Colaba Causeway have no record. **HYPOTHESIS.**

### BestTime

**9. Which destinations have verified BestTime integration?**
**None** in Maharashtra or Bengaluru. **VERIFIED** (no mapping exists). The only India evidence is 6 venues probed on
2026-12-25, none in either region: 3 forecasts, 2 not forecastable, 1 timeout, live data for 0 of 2
(**DOCUMENTED**, ROVA's record).

**10. Which destinations require a future coverage check?**
All of them: 168 existing shortlisted records (two mountain peaks are ineligible) and the 14 new candidates once they
have records. For wave A that is 51 existing records plus 3 new street records. Per-destination state:
`MASTER_DESTINATION_MATRIX.csv`. **REQUIRES AUTHORISED PROVIDER VALIDATION.**

**11. What types of places are difficult for BestTime to represent?**
Beaches (0 of 4 forecasts in ROVA's probes), shopping streets and neighbourhoods (no area-level value), hill stations
(never requested), promenades, viewpoints and small parks. Waterfalls, remote forts, large parks and temples are
uncertain. A café beside a beach is not the beach. **DOCUMENTED** probes plus **HYPOTHESIS** ratings.

### Location and crowd intelligence

**12. Can the existing ROVA location system provide useful first-party crowd signals?**
**Not today.** Venue presence is built but has never run on a physical device, keeps no history and nothing reads it.
It could never count how many people are at a place. **STATICALLY VERIFIED.**

**13. What minimum evidence is required before those signals influence customer-facing crowd information?**
A product decision to collect, an approved disclosure, an aggregate history with a privacy threshold, a device run, and
a pre-registered validation per venue against a reference ROVA did not produce (gates G1 to G8 in
`05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md`). **No user-count threshold is valid.** The pass values are
yours to set before any data is seen; this audit cannot derive them without data. **SIMULATED** support: 10
participating users are consistent with about 100 to 18,000 people.

**14. How should ROVA operate when it has almost no users?**
Show BestTime forecasts and live readings, with source and age, where a venue is covered, and "Crowd data unavailable"
elsewhere. Refresh forecasts on a schedule. Show curated places that do not depend on other users. Never read missing
data as quiet. **STATICALLY VERIFIED** (current handling) and **HYPOTHESIS** (recommendation).

**15. How can ROVA reduce its dependency on paid BestTime calls?**
Keep the shared hourly cache; refresh each typical week every 14 days and lead with the forecast; pay only for
published destinations; resolve duplicates before mapping; do not retry rejected matches; make Android read the cache
first. If live data proves rare, buy forecasts only ($29 a month). First-party data cannot replace any call until it
passes the gates above. **ESTIMATED.**

**16. Can 100 users viewing the same destination reuse a single permitted provider observation?**
Technically yes: one record, within one clock hour, costs at most 3 credits for 100 users (**STATICALLY VERIFIED**; the
repository test was not run here). **Whether BestTime permits it is not established** (**REQUIRES AUTHORISED PROVIDER
VALIDATION**). Duplicate records each pay.

**17. How much could BestTime cost at 100, 1,000 and 10,000 DAU?**
For 54 destinations with the shared cache (**ESTIMATED**; assumes 60 % of destinations covered, 30 % of those with live
data, neither measured):

| DAU | Credits a month | Pro Usage | Pro Venues (flat, up to 100 venues) | ₹ ex GST / incl 18 % |
|---:|---:|---:|---:|---|
| 100 | 2,362 | $120 | $119 | 11,143 / 13,149 |
| 1,000 | 4,317 | $138 | $119 | 11,143 / 13,149 |
| 10,000 | 4,425 | $139 | $119 | 11,143 / 13,149 |

If only the roughly 32 covered venues use slots, the 50-venue tier is $96 (₹8,989 / ₹10,608). If BestTime required one
retrieval per user view, usage pricing would be $252, $834 and $2,678. Hosting is extra (about $44 to $98 a month).

**18. What can ROVA realistically deliver within different monthly operating budgets?**
External API only, at ₹93.64 per USD (secondary source; confirm with FBIL). GST treatment needs an accountant.
**ESTIMATED** from **DOCUMENTED** list prices.

| Monthly budget | What it buys |
|---|---|
| ₹0 | A forecast-only pilot on leftover free credits, if they exist and you approve; otherwise discovery with "no crowd data" |
| ₹1,000 | Same as ₹0. No plan fits |
| ₹2,500 | Same as ₹0. Below the $29 minimum |
| ₹5,000 | Basic plan: forecasts for up to about 440 places (370 with GST). No live data |
| ₹10,000 | Live data only if GST does not apply and at most 50 venues (₹8,989). With GST, forecasts only |
| ₹25,000 | Live data for 54 or 113 destinations at any modelled DAU, with margin |

The pricing page mentions student, non-profit and backlink offers without amounts.

### Recommendations and content

**19. Which destinations have enough suitable quieter alternatives?**
**None has a verified quieter alternative**, because no place has crowd data (**VERIFIED**). As nearby discovery
alternatives within the curated set, 11 of the 51 existing wave A records have 3 or more compatible places, 30 have 1
or 2 and 10 have none (**VERIFIED** counts, **HYPOTHESIS** compatibility rules). The 3 new candidates were not computed.

* 3 or more: Bandra Fort, Bangalore Palace, Bangalore Fort, Tippu's Summer Palace, Jawaharlal Nehru Planetarium,
  Karnataka Government Museum, Museum of Art and Photography, National Gallery of Modern Art (Bengaluru),
  Visvesvaraya Museum, Vidhana Soudha, Ramakrishna Math. Some of these should not be substituted at all.
* None: Bandstand promenade, ISKCON Juhu, Mount Mary Church, Haji Ali Dargah, Jio World Drive, NMACC, Crawford
  Market, Byculla Zoo, KR City Market, Russel Market.

**20. How should ROVA handle destinations without reliable crowd information?**
Show the destination with "Crowd data unavailable", or "Usually …" when a current forecast exists. In Quiet Nearby put
a visible "no current crowd data" banner, list at most three compatible places, offer a better time, and never say
"quieter". This is every launch destination today. **STATICALLY VERIFIED** state, **HYPOTHESIS** design.

**21. Which geographic boundary strategy is appropriate for each destination type?**
A correct point is enough for discovery. For presence detection (**ESTIMATED** from catalogue geometry; no device data):

| Destination type | Strategy |
|---|---|
| Malls, large parks, large forts, beaches with a polygon | Reviewed polygon; footprint check against the polygon |
| Duplicated or badly drawn areas (Juhu Beach) | Merge or redraw first |
| Monuments, small shrines, viewpoints, other point-only places | Radius for lists only; make no presence claim |
| Streets and promenades (Church Street, MG Road, Colaba Causeway, Marine Drive) | Curated corridor, or no presence claim |
| Religious and other sensitive sites | Excluded from first-party contribution |
| Hill stations and neighbourhoods | A cluster, not a destination record |

**22. How many photographs and descriptions are required before launch?**
Wave A: **54 original descriptions** and **at least 54 licensed, credited photos** (162 recommended). Waves A and B:
113 descriptions and 113 to 339 photos. All 184: 184 and 184 to 552. Current count: 0. **VERIFIED** (current),
**HYPOTHESIS** (minimum).

### Implementation and handoffs

**23. What database changes are genuinely required before seeding?**
A way to publish only curated records on every read path, editorial overrides that survive a catalogue refresh, launch
area definitions, and three editorial data sources. A publication table is recommended; whether a schema change is
strictly necessary is disputed (D1). Closure fields, street address, accessibility and new indexes can wait.
**STATICALLY VERIFIED.**

**24. Which dependencies must be resolved by the integration audit?**
Merging the stacked backend PRs #11, #13, #14 and #15; FINDING-510 (Explore empty), 524 (paid lookups on screen open),
1004 (incomparable crowd values), 1006 (unreviewed hours shown as verified), 3500 (distance reference), 3501
(duplicates as alternatives), 4000 (sequential provider calls); the publication filter on every read path; and the
related contract changes. All were re-checked on `63bcb0e` by reading source; 513 is partly fixed.
`13-handoffs/FULL_STACK_INTEGRATION_HANDOFF.md`. **STATICALLY VERIFIED.**

**25. Which dependencies must be resolved by the community workflow?**
Profiles and posts must reference only published destination ids; decide what happens to the roughly 100 profiles
against 54 destinations; keep seeded accounts out of "Nearby Favourites"; supply licensed photos under a separate
cover-use opt-in; and follow the tagging rules. `13-handoffs/COMMUNITY_CONTENT_HANDOFF.md`.

**26. What should happen when users open ROVA outside supported regions?**
Say so: "ROVA isn't available around you yet. Explore Mumbai or Bengaluru." List supported areas first in the picker,
match aliases (Bangalore, Bombay), say "Not on ROVA yet" for unmatched search, and never show an unexplained empty
page. Today no supported-area concept exists. **STATICALLY VERIFIED** and **SIMULATED**. Wording needs your approval.

**27. Which specific implementation tasks must happen first?**
In order (`12-roadmap/TASK_BACKLOG.md`): merge the stacked backend branches (T01); restore the catalogue in a
non-production database (T02); publication list and filter (T03); import command with dry run and rollback, piloted on
10 records (T04); honest hours (T07); destinations on Explore (T08); Quiet Nearby fixes (T09); supported areas (T10);
paid-call limits (T11). Content work (T06) and, if approved, the BestTime validation (T12) run in parallel.

**28. What can safely be deferred until after launch?**
Waves B and C, first-party crowd display and blending, proactive polling, travel-time routing, cafés and restaurants,
accessibility and entry fees, parent-child records, Redis or any new service. Hidden Gems stays deferred. **Not**
deferrable: publication filter, content import, Explore listing, distance labels and duplicate suppression, honest
hours, supported areas, and paid-call protection if BestTime is on.

**29. Is the current architecture sufficient for the initial regional launch?**
**The infrastructure is; the product is not.** PostgreSQL with PostGIS, the job queue, single flight and the credit
ledger are enough, with under 2 demand writes a second modelled at 10,000 DAU. The missing pieces are the publication
filter, content write path, supported areas and the fixes above. No load test was run. **STATICALLY VERIFIED** and
**ESTIMATED.**

**30. What is the recommended regional launch strategy?**
Curate, then publish 54 destinations in four clusters. Pilot 10, run a closed test on all 54, then open. Add the next
59 (Pune, Lonavala–Khandala, Indiranagar–Ulsoor, Malleshwaram–Sankey, suburbs, Elephanta) only when the first wave
meets its criteria, and not Lonavala between June and September. Present crowd information as forecast where BestTime
covers a place and "unavailable" where it does not. Keep venue detection off at launch. If coverage is poor, you can
still ship destination discovery, but ROVA could not then claim to answer "how crowded is it?". **HYPOTHESIS.**

## Readiness verdicts (brief section 25)

Summary: 1 READY WITH CONDITIONS, 2 INSUFFICIENT EVIDENCE, 9 NOT READY, 0 READY.

| # | Area | Verdict |
|---:|---|---|
| 1 | Existing destination catalogue readiness | **NOT READY** |
| 2 | Maharashtra launch readiness | **NOT READY** |
| 3 | Bengaluru launch readiness | **NOT READY** |
| 4 | BestTime integration readiness | **READY WITH CONDITIONS** (code) |
| 5 | BestTime coverage verification | **INSUFFICIENT EVIDENCE** |
| 6 | First-party location intelligence readiness | **NOT READY** |
| 7 | Geofencing readiness | **NOT READY** for crowd use (adequate for discovery) |
| 8 | Crowd accuracy readiness | **INSUFFICIENT EVIDENCE** |
| 9 | Quiet alternatives readiness | **NOT READY** |
| 10 | Content enrichment readiness | **NOT READY** |
| 11 | API budget readiness | **NOT READY** |
| 12 | Database seeding readiness | **NOT READY** |

### 1. Existing destination catalogue: NOT READY

It has stable ids and geometry, but no descriptions, photos or curation, and it contains private homes, non-visitor
records and duplicates. **To READY WITH CONDITIONS:** curate the 54 by id, deactivate private and non-visitor records,
and resolve duplicates inside the list.

### 2. Maharashtra launch: NOT READY

No destination is curated, enriched or mapped to BestTime, and Explore renders none. **To READY WITH CONDITIONS:**
publish the curated Mumbai set, add its content, render destinations on Explore, and either run the BestTime validation
or accept "no crowd data" in writing.

### 3. Bengaluru launch: NOT READY

The same gaps apply. **To READY WITH CONDITIONS:** the same actions for the Bengaluru set, plus add or deliberately
omit Church Street and MG Road.

### 4. BestTime integration: READY WITH CONDITIONS (code)

Shared cache, single flight and a credit ledger exist, and missing data is never shown as quiet. The conditions are
open. **To READY:** merge PRs #11, #13 and #14; size the ledger caps (today 100 forecast credits a month, which would
stop on day 2 at 100 DAU); choose a plan; get written shared-cache permission; refresh typical weeks, which otherwise
expire after 35 days.

### 5. BestTime coverage verification: INSUFFICIENT EVIDENCE

No launch-region venue has ever been probed. **To get a rating:** approve and run the controlled validation (12 places,
at most 36 forecast credits).

### 6. First-party location intelligence: NOT READY

Nothing consumes the presence data and no history is kept. **To READY WITH CONDITIONS:** decide whether to collect at
all; if yes, approve the disclosure and add a privacy-thresholded aggregate history. Customer-facing use stays blocked
until the validation gates pass. It is not needed for launch.

### 7. Geofencing: NOT READY for crowd use

Never tested on a device; at 50 m GPS accuracy 80 to 85 % of eligible venues can never be selected (**ESTIMATED**); key
streets have no boundary; background location carries a Play policy risk. Discovery works. **To READY WITH
CONDITIONS:** classify the curated set's boundaries and run the physical-device checklist on a small set.

### 8. Crowd accuracy: INSUFFICIENT EVIDENCE

There is no coverage, no reference data and no published provider accuracy. **To get a rating:** run the validation,
then compare forecasts with on-site observation at a few venues. Fix the two label defects (cross-venue comparison and
"quieter than usual" wording) before showing comparisons.

### 9. Quiet alternatives: NOT READY

FINDING-1004, 3500 and 3501 are open, no place has crowd data and nothing checks that an alternative is a similar
experience. In a simulation, 52 of the 153 first-three slots for wave A were unusable. **To READY WITH CONDITIONS:**
publish a de-duplicated curated set, add compatibility gates, fix the three findings and add the banner.

### 10. Content enrichment: NOT READY

No content and no way to load it. **To READY WITH CONDITIONS:** agree display names, write 54 descriptions, obtain
licensed photos, review or clear hours, and build the import command.

### 11. API budget: NOT READY

No budget or plan is chosen, caps are below the need of 10 daily users, key protections are unmerged and slot-counting
and GST questions are open. **To READY WITH CONDITIONS:** set a monthly budget; merge #11, #13 and #14; pay only for
curated destinations; set the caps from the calculator; verify the rotated keys and balance.

### 12. Database seeding: NOT READY

No import path and no publication mechanism exist. **To READY WITH CONDITIONS:** decide D1, build the publication filter
and import command, and pass a 10-record pilot with rollback in a non-production database.

## Disagreements the review did not resolve

| Id | Subject | Positions |
|---|---|---|
| D1 | Is a schema change required before seeding? | A configured id list, or a publication table |
| D2 | BestTime likelihood for major temples | "Likely" or "Mixed"; reviewer says uncertain |
| D3 | 20 km coast and 30 km excursion radii | Proposed; reviewer allows them only with a travel gate and a distance cap |
| D4 | Severity of the background-location risk | One critical risk, or high and conditional plus a dated medium task |
| D5 | Severity of park-dominated lists | P1 or P2 |

Details: `UNRESOLVED_DECISIONS.md`. Limits: `AUDIT_LIMITATIONS.md`.

**Publication:** this tree was published from one clean commit with no earlier history. Private-residence names,
their catalogue ids, OSM references and coordinates are not in it. See `PUBLICATION_NOTES.md`.
