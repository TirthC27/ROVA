# Existing catalogue status (Phase 0)

**Status: AVAILABLE AND INSPECTED.** It is a raw OpenStreetMap venue catalogue, not a curated launch list. No Maharashtra or Bengaluru curated list was found.

## 1. Where the data is

All paths below `phase0/` are under `/projects/sandbox/ROVA/.agents/tasks/rova-regional-destination-audit/phase0/` (git-ignored, sandbox only). Treat them as read-only.

| Data | Path | Content |
|---|---|---|
| Canonical dump | `phase0/catalogue/rova_catalogue_2026-12-26.dump` (+ `.sha256`, `source_checksums.txt`, `verify_catalogue.sql`) | All 14 countries. SHA-256 `6b9c2fa9b5979ae6e71f3c841dd10c9c626c75f57c63718f9ad74b7a1af79db5` (VERIFIED) |
| India destinations | `phase0/destinations.tsv` | 34,462 rows, `pg_dump` COPY text with a header line; geometry is EWKB hex |
| India places | `phase0/places.tsv` | 58,319 rows, same format |
| Sources, runs, photos | `phase0/data_sources.tsv`, `venue_ingestion_runs.tsv`, `destination_photos.tsv` | All rows (photos: header only) |
| Loader and profile | `phase0/load.py`, `phase0/profile.py`, `phase0/venv/` (shapely), `phase0/tools/pg/bin/pg_restore` (16.16) | See below |
| Private repository clone | `/projects/sandbox/ROVA-DEV-DATA` | `README.md` only; the data is in the release |
| Demo data (Goa only) | `backend/app/demo/data/goa_destinations.json`, `goa_boundaries.json` | 303 destinations |

To load:

```bash
cd /projects/sandbox/ROVA/.agents/tasks/rova-regional-destination-audit/phase0
venv/bin/python -c "exec(open('load.py').read()); D=list(load('destinations.tsv')); print(len(D))"
venv/bin/python profile.py      # reproduces the Maharashtra and Bengaluru counts in sections 2 to 4
# another table or country: tools/pg/bin/pg_restore -a -t <table> -f - catalogue/rova_catalogue_2026-12-26.dump
```

No database was created or loaded. Spatial counts were computed in Python with shapely.

`website` and similar venue fields may hold public venue contact details from OSM. Do not copy them into reports.

## 2. Record counts (VERIFIED from actual records)

| Scope | Destinations | Method |
|---|---|---|
| All countries | 1,199,311 (all `active`) | dump stream |
| India | 34,462 | `country_code = 'IN'` |
| **Maharashtra** | **4,231** | `admin_region = 'Maharashtra'` (4,225 by point-in-polygon against OSM `relation/1950884`) |
| **Bengaluru city** | **1,130** | Point in the union of the five "Bengaluru ... City Corporation" polygons (`relation/19369533` to `19369537`); 1,131 by `locality` |
| Bengaluru Urban district | 1,260 | Point in `relation/2020589` |

That the five corporation polygons equal the official city boundary is a HYPOTHESIS from OSM data. Agent B should confirm it against an authoritative source before classifying "inside the city" and "excursion".

## 3. Field completeness for the launch geography

| Field populated | Maharashtra (of 4,231) | Bengaluru (of 1,130) |
|---|---|---|
| name, coordinates, place_id, timezone (`Asia/Kolkata`), source_url | 4,231 | 1,130 |
| **description** | **0** | **0** |
| **photo** | **0** | **0** |
| opening_hours (parsed; marked verified by the importer) | 358 | 71 |
| opening_hours_raw | 477 | 97 |
| website | 83 | 60 |
| localized_names | 570 | 367 |
| alt_names | 117 | 91 |
| locality | 2,140 | 1,130 (by construction of the filter) |
| subcategory | 380 | 341 |
| boundary polygon: mapped / associated / none | 2,694 / 24 / 1,513 | 928 / 3 / 199 |
| geofence_radius_m: 200 / 400 | 4,100 / 131 | 1,129 / 1 |
| crowd_contribution_eligible: true / false | 3,937 / 294 | 842 / 288 |
| is_hidden_gem true | 0 | 0 |
| BestTime venue id | none in dump | none in dump |

The radius values are importer defaults (400 m for `beach` and `nature_reserve`, otherwise 200 m), not surveyed geofences (`backend/app/domains/discovery/venues/upsert.py`).

`source_updated_at` (the OSM object timestamp) ranges from 2008-07-08 to 2026-12-25 in Maharashtra and 2008-10-06 to 2026-12-23 in Bengaluru.

## 4. Categories

| Category | MH | BLR | Category | MH | BLR |
|---|---|---|---|---|---|
| park | 1,912 | 554 | archaeological_site | 39 | 1 |
| fort | 295 | 2 | castle | 34 | 2 |
| religious_site | 267 | 233 | theme_park | 23 | 6 |
| shopping_mall | 218 | 72 | historic_site | 22 | 4 |
| tourist_attraction | 203 | 27 | lake | 21 | 6 |
| market | 195 | 40 | landmark | 20 | 0 |
| monument | 180 | 68 | mountain_peak | 19 | 0 |
| garden | 173 | 19 | cultural_attraction | 17 | 27 |
| cave | 137 | 0 | art_gallery | 16 | 25 |
| viewpoint | 131 | 1 | water_park | 13 | 0 |
| museum | 86 | 29 | zoo | 8 | 0 |
| beach | 84 | 0 | aquarium | 7 | 6 |
| nature_reserve | 47 | 1 | island | 7 | 0 |
| waterfall | 40 | 0 | picnic_site / national_park | 6 / 6 | 1 / 0 |
| | | | mountain_pass / observation_deck / heritage_site / shopping_district | 2 / 2 / 1 / 0 | 0 / 0 / 3 / 3 |

Parks are 45 % of the Maharashtra records and 49 % of the Bengaluru records, so a raw count overstates the number of places a traveller would choose to visit.

## 5. Candidate clusters (for agents A, B and I)

`places` holds boundaries for Mumbai (city), Navi Mumbai (city), Thane (city and district), Pune (district), Nashik (district), Mumbai City and Mumbai Suburban (districts), Raigad and Satara (districts), and area polygons for Indiranagar, Whitefield and "Jayanagar East". No record named Koramangala was found.

No Maharashtra place record near Lonavala, Khandala, Mahabaleshwar, Panchgani, Matheran or Alibaug was found, under those names or inside the rectangles below. The "Khandala" records in `places` are villages elsewhere in the state. Define these clusters by coordinates or a sourced boundary, not by name lookup.

Indicative destination counts in hand-drawn rectangles (ESTIMATED; west, south, east, north), before any quality filter:

| Cluster | Rectangle | Destinations |
|---|---|---|
| Lonavala and Khandala | 73.32, 18.70, 73.45, 18.80 | 21 |
| Mahabaleshwar | 73.60, 17.88, 73.72, 17.97 | 20 |
| Panchgani | 73.76, 17.90, 73.84, 17.95 | 12 |
| Matheran | 73.24, 18.95, 73.30, 19.01 | 29 |
| Alibaug | 72.83, 18.60, 72.92, 18.68 | 7 |

## 6. What this catalogue does and does not give

It gives stable ids, coordinates, categories, and many boundaries. It gives no descriptions, photos, popularity or quality ranking, BestTime mapping, crowd data or curation. It is also not loaded into any live database (`docs/BLOCKERS.md:22`, B-08).
