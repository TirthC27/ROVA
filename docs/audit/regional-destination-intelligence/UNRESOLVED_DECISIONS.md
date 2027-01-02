# Unresolved decisions

Audit date 2026-12-31 (sandbox clock). Nothing here has been resolved by the consolidation.

## 1. Disagreements preserved from the independent review

No correction round remains (at most two were allowed). Source: `11-review/REVIEW_VERDICT.md`,
`11-review/DISPUTED_FINDINGS.json`.

| Id | Subject | Investigator position | Reviewer position | Who decides, and what would settle it |
|---|---|---|---|---|
| D1 | Schema change before seeding | Agent A: a configured list of destination ids would do (`01-catalogue/DATABASE_CAPABILITY_MATRIX.md`). Agents B and I: a publication or curation table (`02-geography/REGIONAL_COVERAGE_STRATEGY.md`, `09-seeding/DESTINATION_SCHEMA_MAPPING.md`) | A read-path change is needed either way; the table is more durable; "required" is an architecture choice | Product owner and implementation lead |
| D2 | BestTime likelihood for major temples (J-31) | Agent C "Likely"; Agent B "Mixed" | "Uncertain" until validated. The topical reports use "Uncertain" | Controlled validation |
| D3 | 20 km city-coast and 30 km excursion radii (J-23) | Agent F proposes them as starting values | Only together with the travel-feasibility gate and a user-distance cap | Product owner, after usage data |
| D4 | LOC-005 severity (J-29) | Agent D: one critical finding | Split: background location high and conditional; fine-location declaration medium and dated. The topical reports use the split | Product owner |
| D5 | CAT-03 severity (J-30) | Agent A: P1, "the first screen does not look like destination discovery" | P2: Explore renders no destinations on `main`; the park dominance reaches users through Quiet Nearby, the map and API lists | Product owner |

## 2. Product-owner decisions

| # | Decision | Audit recommendation |
|---|---|---|
| P1 | Scenario A (54), or A plus B (113), at first launch? Is Pune one of them? | A, B behind gates |
| P2 | Does a curated list exist outside GitHub? | If so, it takes precedence |
| P3 | Publish only curated records, and how (see D1) | Yes; curation table |
| P4 | Add streets (Church Street, MG Road and Brigade Road, Colaba Causeway) and cafés or restaurants? | Streets as point records; cafés are a separate decision |
| P5 | Publish religious sites? (no first-party crowd contribution) | Selected ones |
| P6 | May a destination publish without a photo? | No for Scenario A |
| P7 | Bengaluru excursions (11 rows) | Hold |
| P8 | What unreviewed OSM hours show (a third API value is a contract change) | "Unknown" until reviewed |
| P9 | Ship if BestTime coverage is poor? Is mostly "Crowd data unavailable" acceptable? | Decide after validation |
| P10 | Collect first-party presence at launch? (ship without it, opt-in without display, or with a benefit) | Without it; remove background location from the release manifest |
| P11 | Gates G1 to G8 pass values, registered before any data is seen | – |
| P12 | Claim wording ("Low for this place right now"), expired-reading states, unverified banner | Approve before showing comparisons |
| P13 | Change the frozen Quiet Nearby candidate rule (ADR-B034) to gate before the cap | Yes |
| P14 | Non-substitutable pilgrimage and flagship sites | Yes, offer better times |
| P15 | Quiet Nearby hero without community favourites; show unverified places at all; how many | Curated or nearest hero; at most three |
| P16 | "Quieter nearby" entry on the destination page; show destinations on Explore | Yes |
| P17 | Seeded community accounts and "Nearby Favourites" | Exclude them from the count |
| P18 | Monthly external budget and BestTime plan | Choose after validation |
| P19 | Approve the 36-credit validation and the free balance read | Approve with verified keys |
| P20 | Photo credit on list tiles (UI change, attribution-free images, or legal view) | Attribution-free on tiles until decided |
| P21 | Selective live refresh (changes what users see; saves nothing on Pro Venues) | Only on usage pricing |
| P22 | Truncate coordinates of the 14 withheld records | Owner choice |
| P23 | Is mandatory Google sign-in before any content intended? | – |

## 3. Questions for BestTime (written answers needed)

Shared-cache and many-user display permission; retention of weeks, live readings, venue ids and metadata; attribution;
analysis or training use; refresh cost (1 or 2); no-live, 401, 403, 429, 400 and timeout charging; live availability on
free credits; Pro Venues slot rules (failed forecasts, over-limit, pro-rating); India venue coverage; what area a venue
point represents; student, non-profit or backlink terms.

## 4. Other confirmations needed

| Item | Why | Owner |
|---|---|---|
| Exchange rate ₹93.64 per USD (J-36) | Secondary source | Confirm with FBIL before purchase |
| GST treatment of BestTime | Unknown | Accountant |
| Bengaluru corporation polygons equal the city boundary (J-35) | 0.7 % area match against a news report | Gazette map, before excursion classification matters |
| Rotated BestTime keys and balance | Never verified | Founder |
| ODbL share-alike for editorial content stored beside OSM rows | Legal sign-off outstanding | Legal |
| ASI and venue photography permissions | None obtained | Content owner |
| Google Play fine-location declaration | Mandatory 2027-01-27 | Release owner |

## 5. Integration-owner decisions about this branch

Resolved for publication: the working branch `audit/regional-destination-intelligence` stays local and unpushed. The
published branch `docs/regional-destination-intelligence` was created from `main` with one clean commit, so no earlier
history containing private-home names is published. Two close calls were kept and may also warrant withholding (`[withheld-residential-building-07]`,
`[withheld-residential-building-05]`).
