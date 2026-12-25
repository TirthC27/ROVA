# Venue coverage report

Generated 2026-12-25 05:50 UTC by `scripts/venue_ingest.py report` from the database. Source: OpenStreetMap (© OpenStreetMap contributors, ODbL 1.0) via Geofabrik extracts. Machine-readable copy: `coverage_report.json`.

Environment: 8 vCPU, 33,093.3 MB RAM, PostgreSQL 16.10 on x86_64-conda-linux-gnu, PostGIS 3.4.3 (Kiro Cloud sandbox, local disk; not a production server).

**Boundary types.** *Mapped*: the venue's own OSM polygon. *Associated*: a building or site outline linked to a point venue by containment plus name or building-type evidence. *Point-only*: no reliable boundary. None of these is a verified entrance, operating perimeter or geofence.

## Countries

| Country | Code | Import status | Venues | Mapped | Associated | Point-only | Boundary coverage % | Duplicates merged | Rejected by rules | Invalid geometry | Venue rows (MB) | Import duration (s) | Last successful update (UTC) |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| India | IN | imported | 34,308 | 21,785 | 110 | 12,413 | 63.8 | 510 | 158,874 | 26 | 29.1 | 447.7 | 2026-12-24 21:34 |
| United States | US | imported | 352,997 | 246,333 | 450 | 106,214 | 69.9 | 3,716 | —¹ | 310 | 504.6 | 1,496.9 | 2026-12-25 05:27 |
| United Kingdom | GB | imported | 83,111 | 58,226 | 198 | 24,687 | 70.3 | 805 | 434,618 | 205 | 90.6 | 917.4 | 2026-12-24 23:39 |
| Canada | CA | imported | 73,336 | 58,027 | 65 | 15,244 | 79.2 | 698 | 611,095 | 141 | 372.4 | 529.9 | 2026-12-25 03:17 |
| Australia | AU | imported | 68,348 | 51,354 | 75 | 16,919 | 75.2 | 498 | 216,417 | 27 | 122.5 | 505.2 | 2026-12-24 23:48 |
| United Arab Emirates | AE | imported | 2,063 | 1,092 | 6 | 965 | 53.2 | 62 | 57,562¹ | 20 | 2.0 | 63.8 | 2026-12-25 05:34 |
| Singapore | SG | imported | 1,965 | 1,360 | 7 | 598 | 69.6 | 23 | 1,852 | — | 1.8 | 88.2 (shared) | 2026-12-24 21:38 |
| Malaysia | MY | imported | 8,599 | 4,731 | 24 | 3,844 | 55.3 | 43 | 26,560 | — | 17.5 | 88.2 (shared) | 2026-12-24 21:38 |
| Philippines | PH | imported | 12,974 | 7,058 | 22 | 5,894 | 54.6 | 141 | 57,998 | 12 | 19.9 | 165.7 | 2026-12-24 22:10 |
| France | FR | imported | 147,792 | 99,714 | 204 | 47,874 | 67.6 | 1,087 | 288,013 | 675 | 125.5 | 1,515.5 | 2026-12-25 00:35 |
| Germany | DE | imported | 168,958 | 95,586 | 900 | 72,472 | 57.1 | 2,084 | 410,365 | 976 | 141.2 | 1,220.7 | 2026-12-25 00:09 |
| Netherlands | NL | imported | 17,958 | 11,308 | 108 | 6,542 | 63.6 | 179 | 64,326 | 165 | 28.0 | 288.7 | 2026-12-24 22:15 |
| Spain | ES | imported | 98,286 | 56,133 | 220 | 41,933 | 57.3 | 834 | 366,467 | 136 | 90.1 | 455.2 | 2026-12-24 23:10 |
| Italy | IT | imported | 114,149 | 69,296 | 601 | 44,252 | 61.2 | 924 | 327,255 | 269 | 92.9 | 844.9 | 2026-12-24 23:24 |
| **All** | | | **1,184,844** | 782,003 | 2,990 | 399,851 | 66.3 | | | | | | |

* *Rejected by rules*: candidate objects filtered by `venue_rules.yaml` (no name, not notable, private access, military, residential, business names…). ¹ Counted over the whole extract (single-country extracts include a border margin; rejected objects are not staged per country there). A dash means the count was not recorded because the run resumed from filter checkpoints of an interrupted run.
* *Invalid geometry*: relations without assemblable geometry and invalid coordinates (not split by country for the shared Malaysia/Singapore extract).
* Malaysia and Singapore share one extract and one run; the duration is that run.
* *Venue rows (MB)*: on-disk size of the country's venue rows, indexes excluded.

### Attribution coverage

| Code | With state/region % | With locality % | Inactive (removed/merged) |
|---|---:|---:|---:|
| IN | 100.0 | 30.4 | 26 |
| US | 100.0 | 66.6 | 0 |
| GB | 100.0 | 51.6 | 0 |
| CA | 100.0 | 77.2 | 0 |
| AU | 99.9 | 96.8 | 0 |
| AE | 100.0 | 60.9 | 1 |
| SG | 99.9 | 23.5 | 0 |
| MY | 100.0 | 17.8 | 0 |
| PH | 100.0 | 73.1 | 0 |
| FR | 100.0 | 98.8 | 0 |
| DE | 100.0 | 87.3 | 0 |
| NL | 100.0 | 99.6 | 0 |
| ES | 100.0 | 98.9 | 0 |
| IT | 99.9 | 99.1 | 0 |

## Categories (all countries)

| Category | Group | Venues | Mapped | Associated | Point-only | Boundary coverage % | Not crowd-contribution eligible |
|---|---|---:|---:|---:|---:|---:|---:|
| Park / Garden (`park`) | natural | 295,109 | 275,798 | 23 | 19,288 | 93.5 | 0 |
| Religious site (`religious_site`) | religious | 185,454 | 177,438 | 1,437 | 6,579 | 96.5 | 185,454 |
| Nature reserve (`nature_reserve`) | natural | 79,012 | 76,896 | 4 | 2,112 | 97.3 | 0 |
| Mountain peak (`mountain_peak`) | natural | 72,351 | 4 | 8 | 72,339 | 0.0 | 0 |
| Tourist attraction (`tourist_attraction`) | attraction | 59,235 | 16,852 | 195 | 42,188 | 28.8 | 0 |
| Monument (`monument`) | attraction | 50,382 | 5,604 | 90 | 44,688 | 11.3 | 30,507 |
| Museum (`museum`) | heritage | 45,302 | 21,674 | 345 | 23,283 | 48.6 | 2 |
| Historic site (`historic_site`) | heritage | 43,494 | 28,742 | 106 | 14,646 | 66.3 | 7 |
| Archaeological site (`archaeological_site`) | heritage | 42,057 | 13,358 | 35 | 28,664 | 31.8 | 3 |
| Viewpoint (`viewpoint`) | natural | 39,133 | 1,447 | 67 | 37,619 | 3.9 | 0 |
| Lake (`lake`) | natural | 28,968 | 28,933 | 0 | 35 | 99.9 | 0 |
| Castle / Palace (`castle`) | heritage | 28,866 | 22,752 | 111 | 6,003 | 79.2 | 0 |
| Cave (`cave`) | natural | 27,430 | 113 | 6 | 27,311 | 0.4 | 0 |
| Public garden (`garden`) | natural | 24,774 | 20,793 | 6 | 3,975 | 84.0 | 0 |
| Beach (`beach`) | natural | 21,354 | 17,705 | 1 | 3,648 | 82.9 | 0 |
| Market (`market`) | shopping | 17,289 | 8,529 | 42 | 8,718 | 49.6 | 0 |
| Shopping mall (`shopping_mall`) | shopping | 15,266 | 12,973 | 269 | 2,024 | 86.7 | 0 |
| Island (`island`) | natural | 14,919 | 12,554 | 3 | 2,362 | 84.2 | 0 |
| Waterfall (`waterfall`) | natural | 13,671 | 13 | 1 | 13,657 | 0.1 | 0 |
| Picnic area (`picnic_site`) | natural | 13,303 | 4,875 | 9 | 8,419 | 36.7 | 0 |
| Art gallery (`art_gallery`) | heritage | 12,321 | 2,454 | 30 | 9,837 | 20.2 | 0 |
| Cultural attraction (`cultural_attraction`) | heritage | 11,877 | 5,582 | 104 | 6,191 | 47.9 | 0 |
| Fort (`fort`) | heritage | 6,336 | 4,703 | 13 | 1,620 | 74.4 | 0 |
| Bay / Cove (`bay`) | natural | 6,137 | 1,879 | 0 | 4,258 | 30.6 | 0 |
| Water park (`water_park`) | entertainment | 5,453 | 4,504 | 9 | 940 | 82.8 | 0 |
| Landmark (`landmark`) | attraction | 5,325 | 2,716 | 52 | 2,557 | 52.0 | 0 |
| National park (`national_park`) | natural | 4,482 | 4,317 | 0 | 165 | 96.3 | 0 |
| Natural attraction (`natural_attraction`) | natural | 4,355 | 1,198 | 1 | 3,156 | 27.5 | 0 |
| Zoo (`zoo`) | entertainment | 3,516 | 2,697 | 3 | 816 | 76.8 | 0 |
| Theme / amusement park (`theme_park`) | entertainment | 2,854 | 2,083 | 6 | 765 | 73.2 | 0 |
| Observation deck (`observation_deck`) | attraction | 2,655 | 1,158 | 13 | 1,484 | 44.1 | 0 |
| Heritage site (`heritage_site`) | heritage | 853 | 640 | 0 | 213 | 75.0 | 2 |
| Shopping district (`shopping_district`) | shopping | 730 | 729 | 0 | 1 | 99.9 | 0 |
| Aquarium (`aquarium`) | entertainment | 581 | 290 | 1 | 290 | 50.1 | 0 |

## Storage (measured)

| Object | MB |
|---|---:|
| database | 2788.3 |
| destinations_heap | 949.1 |
| destinations_toast | 770.1 |
| destinations_indexes | 330.8 |
| destinations_total | 2050.3 |
| idx_destinations_location (GiST) | 84.9 |
| ix_destinations_name_trgm (GIN) | 91.5 |
| destination_osm_refs_total | 205.0 |
| places_total | 510.1 |
| venue_ingestion_runs_total | 0.3 |

* Venue rows: 1,184,871 (active and inactive); with a boundary: 785,005; OSM alias rows: 1,196,456.
* Average row: 1383 bytes (all), 1893 bytes (with a boundary); average stored boundary: 1468 bytes.
* **1903 bytes per venue** including indexes and alias rows.

| Capacity scenario (venues) | destinations + refs (MB) | Estimated compressed backup (MB) |
|---:|---:|---:|
| 100,000 | 190.3 | 110.4 |
| 500,000 | 951.7 | 552.0 |
| 1,000,000 | 1,903.4 | 1,104.0 |
| 5,000,000 | 9,517.2 | 5,520.0 |

Linear projection from the measured bytes per venue (table, TOAST, indexes, alias rows; places excluded because they scale with admin areas). Estimated backup uses the measured ratio of a compressed pg_dump (-Fc) to on-disk size, 57 % (1,605 MB dump for 2,764 MB of venue, alias, place and run tables, 2026-12-25).

## Query benchmark (measured on the imported data)

300 random existing venue locations per query shape, after 20 warm-up queries. Database: SQL executed through asyncpg on a local socket. API: full FastAPI request through the ASGI app in-process (includes summaries, category labels, photo and crowd-condition lookups; no network). Two passes over the same points run back to back; the first starts from the cache state at report time (cold after a restart or a large unrelated workload).

### First pass

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 1.63 | 3.86 | 15.05 | 23.71 | 19.2 | 0.0 | yes |
| DB nearby_25km | 3.11 | 6.89 | 24.67 | 25.96 | 20.4 | 0.0 | yes |
| DB nearby_50km_3_categories | 2.5 | 9.8 | 17.37 | 228.44 | 17.3 | 0.0 | yes |
| DB viewport_0.1deg | 1.16 | 3.07 | 9.69 | 12.51 | 29.6 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 10.76 | 18.74 | 54.42 | 98.61 | 19.4 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 9.21 | 12.08 | 19.99 | 24.72 | 16.4 | 0.0 | (same SQL) |

### Second pass (steady state)

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 1.77 | 4.76 | 15.37 | 20.52 | 20.3 | 0.0 | yes |
| DB nearby_25km | 4.27 | 9.23 | 25.23 | 25.55 | 21.0 | 0.0 | yes |
| DB nearby_50km_3_categories | 4.92 | 10.68 | 13.91 | 16.97 | 20.1 | 0.0 | yes |
| DB viewport_0.1deg | 1.26 | 3.46 | 6.43 | 13.1 | 34.2 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 12.68 | 25.39 | 46.7 | 110.32 | 20.0 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 8.81 | 11.96 | 17.27 | 23.1 | 17.8 | 0.0 | (same SQL) |

Plan, `nearby_10km` (EXPLAIN ANALYZE, 0.74 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_25km` (EXPLAIN ANALYZE, 2.65 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_50km_3_categories` (EXPLAIN ANALYZE, 11.76 ms):

```
Limit
  Gather Merge
    Sort
      Bitmap Heap Scan on destinations
        Bitmap Index Scan using idx_destinations_location
```

Plan, `viewport_0.1deg` (EXPLAIN ANALYZE, 0.38 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

## Runs

| Run | Extract | Region | Mode | Status | Total s | Source MB | Filtered MB | Staging MB | Peak RSS MB |
|---:|---|---|---|---|---:|---:|---:|---:|---:|
| 1 | india-western-zone | goa | dry_run | failed | — | 225.9 | — | — | 2,292.8 |
| 2 | india-western-zone | goa | dry_run | failed | — | 225.9 | — | — | 2,219.4 |
| 3 | india-western-zone | goa | dry_run | failed | — | 225.9 | — | — | 2,231.7 |
| 4 | india | goa | dry_run | failed | — | 1,725.8 | — | — | 2,390.6 |
| 5 | india | goa | dry_run | failed | — | 1,725.8 | — | — | 2,405.2 |
| 6 | india | goa | dry_run | dry_run | 220.1 | 1,725.8 | 40.6 | 823.4 | 2,396.1 |
| 7 | india | goa | dry_run | dry_run | 289.7 | 1,725.8 | 64.5 | 1,771.8 | 2,453.2 |
| 8 | india | goa | dry_run | dry_run | 290.4 | 1,725.8 | 64.5 | 1,771.8 | 2,427.0 |
| 9 | india | goa | dry_run | dry_run | 293.1 | 1,725.8 | 64.5 | 1,824.0 | 2,448.0 |
| 10 | india | goa | full | succeeded | 297.0 | 1,725.8 | 64.5 | 1,823.8 | 2,436.1 |
| 11 | india | goa | full | succeeded | 295.1 | 1,725.8 | 64.5 | 1,824.9 | 2,654.0 |
| 12 | india | goa | full | succeeded | 304.0 | 1,725.8 | 64.5 | 1,825.3 | 2,643.9 |
| 13 | india |  | full | succeeded | 447.7 | 1,725.8 | 54.1 | 1,636.5 | 2,462.0 |
| 14 | gcc-states |  | full | succeeded | 84.4 | 259.0 | 12.2 | 367.6 | 2,513.8 |
| 15 | malaysia-singapore-brunei |  | full | succeeded | 88.2 | 255.5 | 16.5 | 457.0 | 2,593.5 |
| 16 | australia |  | full | succeeded | 1,628.9 | 984.8 | 98.8 | 3,097.5 | 2,538.8 |
| 17 | philippines |  | full | failed | — | — | — | — | 2,538.8 |
| 18 | philippines |  | full | succeeded | 165.7 | 617.7 | 23.9 | 615.3 | 2,583.2 |
| 19 | netherlands |  | full | succeeded | 288.7 | 1,418.1 | 34.1 | 845.2 | 2,541.5 |
| 20 | spain |  | full | failed | — | 1,514.7 | — | — | 2,648.7 |
| 21 | spain |  | dry_run | dry_run | 205.0 | 1,514.7 | 73.6 | 3,249.7 | 477.3 |
| 22 | spain |  | full | succeeded | 455.2 | 1,514.7 | 73.6 | 3,312.8 | 2,620.0 |
| 23 | italy |  | full | succeeded | 844.9 | 2,265.2 | 87.0 | 3,546.7 | 2,650.9 |
| 24 | united-kingdom |  | full | succeeded | 917.4 | 2,305.6 | 123.6 | 3,808.5 | 2,508.4 |
| 25 | australia |  | full | succeeded | 505.2 | 984.8 | 98.8 | 3,219.7 | 2,708.7 |
| 26 | germany |  | full | succeeded | 1,220.7 | 4,909.0 | 164.3 | 5,091.9 | 2,582.5 |
| 27 | france |  | full | succeeded | 1,515.5 | 5,140.9 | 168.2 | 5,303.8 | 2,623.5 |
| 28 | canada |  | full | failed | — | — | — | — | 109.7 |
| 29 | canada |  | full | failed | — | — | — | — | 100.1 |
| 30 | canada |  | full | failed | — | — | — | — | 110.7 |
| 31 | canada |  | full | failed | — | — | — | — | 107.0 |
| 32 | canada |  | full | failed | — | — | — | — | 108.8 |
| 33 | canada |  | full | failed | — | 6,470.2 | — | — | — |
| 34 | canada |  | full | succeeded | 529.9 | 6,470.2 | 449.1 | 8,061.1 | 1,877.6 |
| 35 | us |  | full | failed | — | — | — | — | 106.5 |
| 36 | us |  | full | failed | — | 12,351.0 | — | — | — |
| 37 | us |  | full | succeeded | 1,496.9 | 12,351.0 | 362.8 | 9,541.4 | 1,742.6 |
| 38 | gcc-states |  | update | succeeded | 63.8 | 259.0 | 9.3 | 217.5 | 2,413.9 |
| 39 | gcc-states |  | update | skipped | — | — | — | — | — |
