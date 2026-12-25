# Venue coverage report

Generated 2026-12-25 10:50 UTC by `scripts/venue_ingest.py report` from the database. Source: OpenStreetMap (© OpenStreetMap contributors, ODbL 1.0) via Geofabrik extracts. Machine-readable copy: `coverage_report.json`.

Environment: 8 vCPU, 33,093.3 MB RAM, PostgreSQL 16.10 on x86_64-conda-linux-gnu, PostGIS 3.4.3 (Kiro Cloud sandbox, local disk; not a production server).

**Boundary types.** *Mapped*: the venue's own OSM polygon. *Associated*: a building or site outline linked to a point venue by containment plus name or building-type evidence. *Point-only*: no reliable boundary. None of these is a verified entrance, operating perimeter or geofence.

## Countries

| Country | Code | Import status | Venues | Mapped | Associated | Point-only | Boundary coverage % | Timezone % | Duplicates merged | Rejected by rules | Invalid geometry | Venue rows (MB) | Import duration (s) | Last successful update (UTC) | Rules version |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| India | IN | imported | 34,455 | 21,846 | 110 | 12,499 | 63.7 | 100.0 | 513 | 186,905¹ | 27 | 29.4 | 375.6 | 2026-12-25 10:39 | 3 |
| United States | US | imported | 352,997 | 246,333 | 450 | 106,214 | 69.9 | 100.0 | 3,716 | —¹ | 310 | 510.4 | 1,496.9 | 2026-12-25 05:27 | 1 |
| United Kingdom | GB | imported | 83,903 | 58,496 | 200 | 25,207 | 70.0 | 100.0 | 813 | 484,815¹ | 211 | 91.1 | 504.9 | 2026-12-25 10:48 | 3 |
| Canada | CA | imported | 73,336 | 58,027 | 65 | 15,244 | 79.2 | 100.0 | 698 | 611,095 | 141 | 373.6 | 529.9 | 2026-12-25 03:17 | 1 |
| Australia | AU | imported | 68,348 | 51,354 | 75 | 16,919 | 75.2 | 99.9 | 498 | 216,417 | 27 | 123.7 | 505.2 | 2026-12-24 23:48 | 1 |
| United Arab Emirates | AE | imported | 2,063 | 1,092 | 6 | 965 | 53.2 | 100.0 | 62 | 57,562¹ | 20 | 2.0 | 63.8 | 2026-12-25 05:34 | 1 |
| Singapore | SG | imported | 1,967 | 1,361 | 7 | 599 | 69.5 | 100.0 | 24 | 2,330 | — | 1.8 | 84.5 (shared) | 2026-12-25 10:40 | 3 |
| Malaysia | MY | imported | 8,627 | 4,750 | 24 | 3,853 | 55.3 | 100.0 | 43 | 28,388 | — | 17.7 | 84.5 (shared) | 2026-12-25 10:40 | 3 |
| Philippines | PH | imported | 12,974 | 7,058 | 22 | 5,894 | 54.6 | 100.0 | 141 | 57,998 | 12 | 19.9 | 165.7 | 2026-12-24 22:10 | 1 |
| France | FR | imported | 147,792 | 99,714 | 204 | 47,874 | 67.6 | 100.0 | 1,087 | 288,013 | 675 | 125.5 | 1,515.5 | 2026-12-25 00:35 | 1 |
| Germany | DE | imported | 168,958 | 95,586 | 900 | 72,472 | 57.1 | 100.0 | 2,084 | 410,365 | 976 | 141.2 | 1,220.7 | 2026-12-25 00:09 | 1 |
| Netherlands | NL | imported | 17,958 | 11,308 | 108 | 6,542 | 63.6 | 100.0 | 179 | 64,326 | 165 | 28.0 | 288.7 | 2026-12-24 22:15 | 1 |
| Spain | ES | imported | 98,286 | 56,133 | 220 | 41,933 | 57.3 | 100.0 | 834 | 366,467 | 136 | 90.1 | 455.2 | 2026-12-24 23:10 | 1 |
| Italy | IT | imported | 114,149 | 69,296 | 601 | 44,252 | 61.2 | 100.0 | 924 | 327,255 | 269 | 92.9 | 844.9 | 2026-12-24 23:24 | 1 |
| **All** | | | **1,185,813** | 782,354 | 2,992 | 400,467 | 66.2 | | | | | | | | | |

* *Rejected by rules*: candidate objects filtered by `venue_rules.yaml` (no name, not notable, private access, military, residential, business names…). ¹ Counted over the whole extract (single-country extracts include a border margin; rejected objects are not staged per country there). A dash means the count was not recorded because the run resumed from filter checkpoints of an interrupted run.
* *Invalid geometry*: relations without assemblable geometry and invalid coordinates (not split by country for the shared Malaysia/Singapore extract).
* Malaysia and Singapore share one extract and one run; the duration is that run.
* *Venue rows (MB)*: on-disk size of the country's venue rows, indexes excluded.
* *Timezone %*: active venues with an IANA timezone. *Rules version*: `venue_rules.yaml` version of the run reported for the country.

### Attribution coverage

| Code | With state/region % | With locality % | Timezone % | Inactive (removed/merged) | Rules version |
|---|---:|---:|---:|---:|---:|
| IN | 100.0 | 36.5 | 100.0 | 137 | 3 |
| US | 100.0 | 66.6 | 100.0 | 0 | 1 |
| GB | 100.0 | 53.3 | 100.0 | 78 | 3 |
| CA | 100.0 | 77.2 | 100.0 | 0 | 1 |
| AU | 99.9 | 96.8 | 99.9 | 0 | 1 |
| AE | 100.0 | 60.9 | 100.0 | 1 | 1 |
| SG | 99.9 | 99.9 | 100.0 | 7 | 3 |
| MY | 100.0 | 32.1 | 100.0 | 16 | 3 |
| PH | 100.0 | 73.1 | 100.0 | 0 | 1 |
| FR | 100.0 | 98.8 | 100.0 | 0 | 1 |
| DE | 100.0 | 87.3 | 100.0 | 0 | 1 |
| NL | 100.0 | 99.6 | 100.0 | 0 | 1 |
| ES | 100.0 | 98.9 | 100.0 | 0 | 1 |
| IT | 99.9 | 99.1 | 100.0 | 0 | 1 |

### Timezones by country (top zones)

Active venues per IANA timezone, the 5 most frequent zones per country.

| Code | Venues | Distinct zones | Without timezone | Top zones (venues) |
|---|---:|---:|---:|---|
| IN | 34,455 | 7 | 0 | Asia/Kolkata (34,355), Asia/Dhaka (36), Asia/Shanghai (24), Asia/Kathmandu (20), Asia/Karachi (9) |
| US | 352,997 | 35 | 0 | America/New_York (147,409), America/Chicago (85,378), America/Los_Angeles (57,196), America/Denver (29,189), America/Detroit (16,146) |
| GB | 83,903 | 2 | 0 | Europe/London (83,869), Europe/Dublin (34) |
| CA | 73,336 | 28 | 0 | America/Toronto (33,621), America/Vancouver (13,667), America/Edmonton (6,348), America/Halifax (6,232), America/Winnipeg (2,782) |
| AU | 68,348 | 15 | 71 | Australia/Sydney (18,234), Australia/Melbourne (16,264), Australia/Brisbane (13,331), Australia/Perth (8,526), Australia/Adelaide (5,645) |
| AE | 2,063 | 2 | 0 | Asia/Dubai (2,062), Asia/Muscat (1) |
| SG | 1,967 | 1 | 0 | Asia/Singapore (1,967) |
| MY | 8,627 | 4 | 0 | Asia/Kuala_Lumpur (7,695), Asia/Kuching (922), Asia/Bangkok (5), Asia/Pontianak (5) |
| PH | 12,974 | 1 | 0 | Asia/Manila (12,974) |
| FR | 147,792 | 8 | 0 | Europe/Paris (146,931), Europe/Madrid (297), Europe/Rome (183), Europe/Zurich (127), Europe/Berlin (115) |
| DE | 168,958 | 10 | 0 | Europe/Berlin (168,050), Europe/Vienna (277), Europe/Prague (208), Europe/Zurich (160), Europe/Warsaw (118) |
| NL | 17,958 | 2 | 0 | Europe/Amsterdam (17,875), Europe/Brussels (83) |
| ES | 98,286 | 5 | 0 | Europe/Madrid (98,045), Africa/Ceuta (124), Europe/Lisbon (103), Europe/Andorra (13), Africa/Casablanca (1) |
| IT | 114,149 | 4 | 0 | Europe/Rome (113,616), Europe/Zurich (266), Europe/Vienna (155), Europe/Ljubljana (112) |

## Categories (all countries)

| Category | Group | Venues | Mapped | Associated | Point-only | Boundary coverage % | Not crowd-contribution eligible |
|---|---|---:|---:|---:|---:|---:|---:|
| Park / Garden (`park`) | natural | 295,110 | 275,798 | 23 | 19,289 | 93.5 | 0 |
| Religious site (`religious_site`) | religious | 185,454 | 177,438 | 1,437 | 6,579 | 96.5 | 185,454 |
| Nature reserve (`nature_reserve`) | natural | 79,013 | 76,897 | 4 | 2,112 | 97.3 | 0 |
| Mountain peak (`mountain_peak`) | natural | 72,351 | 4 | 8 | 72,339 | 0.0 | 0 |
| Tourist attraction (`tourist_attraction`) | attraction | 59,117 | 16,781 | 195 | 42,141 | 28.7 | 0 |
| Monument (`monument`) | attraction | 50,490 | 5,639 | 90 | 44,761 | 11.3 | 30,618 |
| Museum (`museum`) | heritage | 45,302 | 21,673 | 345 | 23,284 | 48.6 | 2 |
| Historic site (`historic_site`) | heritage | 43,543 | 28,772 | 107 | 14,664 | 66.3 | 8 |
| Archaeological site (`archaeological_site`) | heritage | 42,058 | 13,359 | 35 | 28,664 | 31.8 | 3 |
| Viewpoint (`viewpoint`) | natural | 39,130 | 1,447 | 67 | 37,616 | 3.9 | 0 |
| Lake (`lake`) | natural | 28,969 | 28,934 | 0 | 35 | 99.9 | 0 |
| Castle / Palace (`castle`) | heritage | 28,866 | 22,753 | 112 | 6,001 | 79.2 | 0 |
| Cave (`cave`) | natural | 27,430 | 113 | 6 | 27,311 | 0.4 | 0 |
| Public garden (`garden`) | natural | 24,773 | 20,792 | 6 | 3,975 | 84.0 | 0 |
| Beach (`beach`) | natural | 21,354 | 17,705 | 1 | 3,648 | 82.9 | 0 |
| Market (`market`) | shopping | 17,289 | 8,529 | 42 | 8,718 | 49.6 | 0 |
| Shopping mall (`shopping_mall`) | shopping | 15,266 | 12,973 | 269 | 2,024 | 86.7 | 0 |
| Island (`island`) | natural | 14,916 | 12,551 | 3 | 2,362 | 84.2 | 0 |
| Waterfall (`waterfall`) | natural | 13,672 | 13 | 1 | 13,658 | 0.1 | 0 |
| Picnic area (`picnic_site`) | natural | 13,303 | 4,875 | 9 | 8,419 | 36.7 | 0 |
| Art gallery (`art_gallery`) | heritage | 12,322 | 2,454 | 30 | 9,838 | 20.2 | 0 |
| Cultural attraction (`cultural_attraction`) | heritage | 11,877 | 5,582 | 104 | 6,191 | 47.9 | 0 |
| Fort (`fort`) | heritage | 6,336 | 4,703 | 13 | 1,620 | 74.4 | 0 |
| Bay / Cove (`bay`) | natural | 6,137 | 1,879 | 0 | 4,258 | 30.6 | 0 |
| Landmark (`landmark`) | attraction | 5,555 | 2,735 | 52 | 2,768 | 50.2 | 0 |
| Water park (`water_park`) | entertainment | 5,454 | 4,505 | 9 | 940 | 82.8 | 0 |
| Natural attraction (`natural_attraction`) | natural | 4,557 | 1,292 | 1 | 3,264 | 28.4 | 0 |
| National park (`national_park`) | natural | 4,483 | 4,318 | 0 | 165 | 96.3 | 0 |
| Zoo (`zoo`) | entertainment | 3,518 | 2,699 | 3 | 816 | 76.8 | 0 |
| Theme / amusement park (`theme_park`) | entertainment | 2,854 | 2,083 | 6 | 765 | 73.2 | 0 |
| Observation deck (`observation_deck`) | attraction | 2,654 | 1,158 | 13 | 1,483 | 44.1 | 0 |
| Heritage site (`heritage_site`) | heritage | 1,120 | 879 | 0 | 241 | 78.5 | 3 |
| Shopping district (`shopping_district`) | shopping | 730 | 729 | 0 | 1 | 99.9 | 0 |
| Aquarium (`aquarium`) | entertainment | 581 | 290 | 1 | 290 | 50.1 | 0 |
| Valley (`valley`) | natural | 154 | 2 | 0 | 152 | 1.3 | 0 |
| Mountain pass (`mountain_pass`) | natural | 75 | 0 | 0 | 75 | 0.0 | 0 |

## Storage (measured)

| Object | MB |
|---|---:|
| database | 3828.4 |
| destinations_heap | 1390.2 |
| destinations_toast | 819.8 |
| destinations_indexes | 465.8 |
| destinations_total | 2676.2 |
| idx_destinations_location (GiST) | 138.2 |
| ix_destinations_name_trgm (GIN) | 133.1 |
| destination_osm_refs_total | 253.7 |
| places_total | 725.9 |
| venue_ingestion_runs_total | 0.4 |

* Venue rows: 1,186,052 (active and inactive); with a boundary: 785,508; OSM alias rows: 1,197,653.
* Average row: 1389 bytes (all), 1901 bytes (with a boundary); average stored boundary: 1468 bytes.
* **2470 bytes per venue** including indexes and alias rows.

| Capacity scenario (venues) | destinations + refs (MB) | Estimated compressed backup (MB) |
|---:|---:|---:|
| 100,000 | 247.0 | 143.3 |
| 500,000 | 1,235.1 | 716.4 |
| 1,000,000 | 2,470.3 | 1,432.8 |
| 5,000,000 | 12,351.5 | 7,163.8 |

Linear projection from the measured bytes per venue (table, TOAST, indexes, alias rows; places excluded because they scale with admin areas). Estimated backup uses the measured ratio of a compressed pg_dump (-Fc) to on-disk size, 57 % (1,605 MB dump for 2,764 MB of venue, alias, place and run tables, 2026-12-25).

## Query benchmark (measured on the imported data)

300 random existing venue locations per query shape, after 20 warm-up queries. Database: SQL executed through asyncpg on a local socket. API: full FastAPI request through the ASGI app in-process (includes summaries, category labels, photo and crowd-condition lookups; no network). Two passes over the same points run back to back; the first starts from the cache state at report time (cold after a restart or a large unrelated workload).

### First pass

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 2.53 | 14.83 | 23.16 | 96.07 | 19.6 | 0.0 | yes |
| DB nearby_25km | 3.61 | 15.62 | 22.9 | 30.01 | 20.4 | 0.0 | yes |
| DB nearby_50km_3_categories | 3.56 | 13.08 | 23.69 | 74.03 | 18.7 | 0.0 | yes |
| DB viewport_0.1deg | 1.24 | 3.07 | 9.53 | 11.05 | 34.5 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 14.15 | 24.82 | 44.74 | 101.32 | 19.5 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 7.58 | 10.43 | 17.3 | 20.16 | 17.2 | 0.0 | (same SQL) |

### Second pass (steady state)

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 1.56 | 10.73 | 16.42 | 38.91 | 20.2 | 0.0 | yes |
| DB nearby_25km | 3.51 | 15.98 | 22.98 | 26.52 | 20.9 | 0.0 | yes |
| DB nearby_50km_3_categories | 4.24 | 11.55 | 24.64 | 32.52 | 20.0 | 0.0 | yes |
| DB viewport_0.1deg | 1.23 | 3.79 | 10.09 | 12.04 | 33.3 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 13.81 | 31.14 | 41.18 | 87.43 | 19.9 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 7.1 | 10.99 | 20.23 | 23.53 | 17.6 | 0.0 | (same SQL) |

Plan, `nearby_10km` (EXPLAIN ANALYZE, 1.23 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_25km` (EXPLAIN ANALYZE, 14.15 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_50km_3_categories` (EXPLAIN ANALYZE, 13.16 ms):

```
Limit
  Gather Merge
    Sort
      Bitmap Heap Scan on destinations
        Bitmap Index Scan using idx_destinations_location
```

Plan, `viewport_0.1deg` (EXPLAIN ANALYZE, 0.45 ms):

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
| 40 | india |  | dry_run | dry_run | 226.4 | 1,726.0 | 31.6 | 995.6 | 3,160.9 |
| 41 | india |  | dry_run | dry_run | 282.4 | 1,726.0 | 48.3 | 1,450.6 | 3,172.5 |
| 42 | india |  | dry_run | dry_run | 308.1 | 1,726.0 | 48.3 | 1,449.8 | 3,185.1 |
| 43 | india |  | full | succeeded | 371.0 | 1,726.0 | 50.4 | 1,611.0 | 3,190.1 |
| 44 | malaysia-singapore-brunei |  | full | succeeded | 83.0 | 255.5 | 17.6 | 523.8 | 2,406.4 |
| 45 | india |  | full | succeeded | 368.7 | 1,726.0 | 50.4 | 1,612.4 | 3,165.9 |
| 46 | malaysia-singapore-brunei |  | full | succeeded | 84.1 | 255.5 | 17.6 | 523.8 | 2,437.4 |
| 47 | india |  | full | succeeded | 368.2 | 1,726.0 | 50.4 | 1,612.7 | 3,187.5 |
| 48 | malaysia-singapore-brunei |  | full | succeeded | 82.6 | 255.5 | 17.6 | 523.8 | 2,414.9 |
| 49 | india |  | full | succeeded | 372.4 | 1,726.0 | 50.9 | 1,618.9 | 2,565.2 |
| 50 | malaysia-singapore-brunei |  | full | succeeded | 82.8 | 255.5 | 17.7 | 526.1 | 2,423.4 |
| 51 | united-kingdom |  | dry_run | dry_run | 546.9 | 2,306.1 | 89.8 | 2,175.1 | 2,603.2 |
| 52 | united-kingdom |  | dry_run | dry_run | 453.4 | 2,306.1 | 89.6 | 2,160.9 | 2,498.3 |
| 53 | india |  | full | succeeded | 373.5 | 1,726.0 | 50.9 | 1,617.6 | 2,507.5 |
| 54 | malaysia-singapore-brunei |  | full | succeeded | 82.1 | 255.5 | 17.7 | 527.3 | 2,454.6 |
| 55 | united-kingdom |  | full | failed | — | 2,306.1 | — | — | — |
| 86 | united-kingdom |  | full | succeeded | 162.7 | 2,306.1 | 89.6 | 2,160.3 | 660.6 |
| 87 | india |  | full | succeeded | 375.6 | 1,726.0 | 50.9 | 1,618.1 | 2,478.6 |
| 88 | malaysia-singapore-brunei |  | full | succeeded | 84.5 | 255.5 | 17.7 | 524.8 | 2,464.6 |
| 89 | united-kingdom |  | full | succeeded | 504.9 | 2,306.1 | 89.6 | 2,155.5 | 2,716.8 |
