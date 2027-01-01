# Destination seeding readiness

Consolidation of Agents A, G and I and the independent review. Audit date 2026-12-31 (sandbox clock). Base `main` at
`63bcb0e`. No data was inserted or changed. Per-destination state: `MASTER_DESTINATION_MATRIX.csv`.

## 1. The existing catalogue (brief questions 1 to 5)

* **Where it is:** `rova_catalogue_2026-12-26.dump`, a release asset (tag `catalogue-2026-12-26`) of the private
  repository `TirthC27/ROVA-DEV-DATA`. Downloaded read-only and matched its SHA-256. It was not restored into a
  database. A working copy exists only in the sandbox scratch folder.
* **What it holds:** 1,199,311 active destinations in 14 countries; 34,462 in India; **4,231 in Maharashtra**; **1,130
  in Bengaluru city** (130 more in Bengaluru Urban outside it). VERIFIED from records.
* **Verified destinations:** none in either region has been reviewed by a person. The counts are unreviewed
  OpenStreetMap records, not a launch list.
* **Reusable:** yes. It gives stable ids, points, categories and many polygons, so seeding means curating existing
  records, not building a catalogue. It gives no descriptions, photos, popularity, curation state or BestTime mapping.
  A fresh OSM import would create new ids.

## 2. Completeness

| Field | Maharashtra (of 4,231) | Bengaluru (of 1,130) |
|---|---:|---:|
| Name, coordinates, time zone, source | 4,231 | 1,130 |
| Description | 0 | 0 |
| Photo | 0 | 0 |
| BestTime id | 0 | 0 |
| Parsed opening hours (stamped "verified" by import) | 358 | 71 |
| Boundary polygon | 2,718 | 931 |
| Null `locality` | 2,091 | 0 (by construction) |

Quality: parks are 45 % and 49 % of records; likely duplicates are at least 67 (Maharashtra) and 34 (Bengaluru)
surplus records, lower bounds because adjoining polygons with distant points are missed (Juhu Beach, J-25); 124 numbered
caves or stones are listed separately; 14 names identifying private homes or addresses are withheld in the reports, and
those records should be deactivated; residential buildings typed as castles, viewpoints or markets are non-visitor
records to deactivate (whether the kept Mumbai "House" and "Mansion" names are multi-occupancy buildings is
HYPOTHESIS). Well-known places with no record include Siddhivinayak (Prabhadevi), Dagdusheth Ganpati, Church Street, MG
Road, Commercial Street and Colaba Causeway.

## 3. Readiness today, Scenario A (54)

| Measure | Count |
|---|---:|
| Ready to publish | 0 |
| With a photo or description | 0 |
| Need geographic validation first (13 existing, 3 new) | 16 |
| Mapped polygon / point only / no record | 44 / 7 / 3 |
| Unreviewed OSM hours served as "verified" | 10 |
| Mapped to BestTime | 0 |

## 4. Content needed before launch (brief question 22)

For Scenario A: **54 descriptions** (1 to 3 original sentences) and **at least 54 licensed photos**, 162 recommended
(3 each; 1 is the minimum to publish, 5 the useful maximum). Masters 3:2 landscape, at least 1,600 px wide, thumbnail
1,280 px, EXIF removed. Current count: 0.

Sources in order: founder or commissioned photos; contributor photos under a separate opt-in (the app terms are not
enough); written venue permissions; Wikimedia Commons with per-file licence and credit. No scraping. ASI monuments and
private venues have their own photography rules. Only the detail page shows photo credit today, so CC BY and BY-SA
images on list tiles need a UI change or a legal view.

Opening hours: none is verified. OSM values can be shown only as community data with source and date; FINDING-1006 is
confirmed. Publish reviewed hours or "unknown".

A page stays useful with name, area, category, checked pin, description, one credited photo and an honest "crowd data
unavailable" state. Do not state fees or accessibility (no fields, no source).

## 5. Database changes genuinely needed (brief question 23)

| Need | Required for launch | Note |
|---|---|---|
| A way to publish only curated records on every read path | Yes | Recommended: a curation table (`destination_publication`: status, wave, cluster, display name, category override, boundary class, reviewer). Alternative without migration: deactivate all other records and repeat after each refresh. **Unresolved disagreement D1** (configured id list versus table) |
| Editorial overrides that survive OSM refresh | Yes | Name, category and location are overwritten on refresh; descriptions, photos and radius survive; hours survive only with a non-OSM `hours_source_id` |
| Three editorial data sources | Data, not schema | Editorial text, editorial hours, photography |
| Launch-area definitions | Yes (table or configuration) | Name, aliases, centre, radius or polygon |
| Temporary closure field, curated boundary type, street address, accessibility, fees | No | Later |
| Spatial index on boundaries, new infrastructure | No | |

Implementation work before seeding: an import command with dry run (default), pre-image, verify and rollback keyed on
destination ids; a publication filter on discovery, search, related places, Quiet Nearby, crowd lists, heatmap,
geofence cells and attribution. Today no script or endpoint writes names, descriptions, photos or hours.

## 6. Population order

Environment restore and checksum, data sources, regions, clusters, categories, canonical records and duplicate
decisions, boundaries, imagery, descriptions, hours and closure rules, BestTime identity (approved validation only),
crowd information (fills on demand; nothing is seeded), publish, community links. Imagery, descriptions and hours can
run in parallel per cluster; publish a cluster's photos together.

Safety rules: load every environment from the same dump; never re-import to "reset"; never delete destinations; do not
run the Wikidata job on this catalogue (it creates duplicates); keep BestTime venue ids out of import files until
retention rights are answered; separate databases per environment; take a backup before production batches.

Community: reference only published ids; do not let seeded accounts create "Nearby Favourites" (3 distinct users
qualify a place).

## 7. Verdicts

| Area | Verdict | Why | Smallest actions to the next level |
|---|---|---|---|
| Existing destination catalogue readiness | **NOT READY** | No descriptions, photos or curation; private-home and non-visitor records | Curate Scenario A by id; deactivate private and non-visitor records; resolve its duplicates |
| Content enrichment readiness | **NOT READY** | No content and no write path | Agree display names; acquire photos and write descriptions for 54; build the import command |
| Database seeding readiness | **NOT READY** | No import path or publication mechanism; D1 open | Decide D1; build the import command and publication filter; pilot 10 records in a non-production database |

The git history of the audit branch still contains 10 withheld names in earlier commits. The integration owner should
decide before any push (`UNRESOLVED_DECISIONS.md`). Sources: `00-preflight/`, `01-catalogue/`, `07-enrichment/`,
`09-seeding/`, `11-review/`.
