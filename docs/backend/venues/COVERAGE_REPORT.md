# Venue coverage report

Generated 2026-12-25 19:49 UTC by `scripts/venue_ingest.py report` from the database. Source: OpenStreetMap (© OpenStreetMap contributors, ODbL 1.0) via Geofabrik extracts. Machine-readable copy: `coverage_report.json`.

Environment: 8 vCPU, 33,093.3 MB RAM, PostgreSQL 16.10 on x86_64-conda-linux-gnu, PostGIS 3.4.3 (Kiro Cloud sandbox, local disk; not a production server).

**Boundary types.** *Mapped*: the venue's own OSM polygon. *Associated*: a building or site outline linked to a point venue by containment plus name or building-type evidence. *Point-only*: no reliable boundary. None of these is a verified entrance, operating perimeter or geofence.

## Countries

| Country | Code | Import status | Venues | Mapped | Associated | Point-only | Boundary coverage % | Timezone % | Duplicates merged | Rejected by rules | Invalid geometry | Venue rows (MB) | Import duration (s) | Last successful update (UTC) | Rules version |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|
| India | IN | imported | 34,454 | 21,845 | 110 | 12,499 | 63.7 | 100.0 | 513 | 186,905¹ | 27 | 29.4 | 375.6 | 2026-12-25 10:39 | 3 |
| United States | US | imported | 358,862 | 247,464 | 453 | 110,945 | 69.1 | 100.0 | 3,823 | —¹ | 381 | 520.7 | 1,299.2 | 2026-12-25 14:45 | 3 |
| United Kingdom | GB | imported | 83,896 | 58,488 | 200 | 25,208 | 70.0 | 100.0 | 813 | 484,815¹ | 211 | 91.1 | 504.9 | 2026-12-25 10:48 | 3 |
| Canada | CA | imported | 73,752 | 58,086 | 65 | 15,601 | 78.8 | 100.0 | 699 | 1,767,557¹ | 143 | 374.2 | 1,557.8 | 2026-12-25 13:28 | 3 |
| Australia | AU | imported | 68,660 | 51,439 | 75 | 17,146 | 75.0 | 99.9 | 499 | 284,209¹ | 27 | 124.7 | 424.2 | 2026-12-25 11:42 | 3 |
| United Arab Emirates | AE | imported | 2,064 | 1,092 | 6 | 966 | 53.2 | 100.0 | 62 | 65,559¹ | 20 | 2.0 | 102.5 | 2026-12-25 11:32 | 3 |
| Singapore | SG | imported | 1,967 | 1,361 | 7 | 599 | 69.5 | 100.0 | 24 | 2,330 | — | 1.8 | 84.5 (shared) | 2026-12-25 10:40 | 3 |
| Malaysia | MY | imported | 8,627 | 4,750 | 24 | 3,853 | 55.3 | 100.0 | 43 | 28,388 | — | 17.7 | 84.5 (shared) | 2026-12-25 10:40 | 3 |
| Philippines | PH | imported | 13,079 | 7,062 | 23 | 5,994 | 54.2 | 100.0 | 141 | 79,162¹ | 12 | 20.1 | 142.6 | 2026-12-25 11:35 | 3 |
| France | FR | imported | 149,635 | 100,234 | 207 | 49,194 | 67.1 | 100.0 | 1,181 | —¹ | 722 | 126.9 | 525.1 | 2026-12-25 13:00 | 3 |
| Germany | DE | imported | 171,169 | 95,962 | 898 | 74,309 | 56.6 | 100.0 | 2,118 | 556,737¹ | 980 | 142.6 | 1,124.3 | 2026-12-25 12:23 | 3 |
| Netherlands | NL | imported | 18,669 | 11,575 | 112 | 6,982 | 62.6 | 100.0 | 189 | 108,786¹ | 183 | 28.7 | 351.4 | 2026-12-25 11:48 | 3 |
| Spain | ES | imported | 99,115 | 56,227 | 220 | 42,668 | 57.0 | 100.0 | 841 | 412,104¹ | 140 | 90.7 | 432.4 | 2026-12-25 11:55 | 3 |
| Italy | IT | imported | 115,267 | 69,410 | 601 | 45,256 | 60.7 | 100.0 | 944 | 377,030¹ | 275 | 93.5 | 510.3 | 2026-12-25 12:04 | 3 |
| **All** | | | **1,199,216** | 784,995 | 3,001 | 411,220 | 65.7 | | | | | | | | | |

* *Rejected by rules*: candidate objects filtered by `venue_rules.yaml` (no name, not notable, private access, military, residential, business names…). ¹ Counted over the whole extract (single-country extracts include a border margin; rejected objects are not staged per country there). A dash means the count was not recorded because the run resumed from filter checkpoints of an interrupted run.
* *Invalid geometry*: relations without assemblable geometry and invalid coordinates (not split by country for the shared Malaysia/Singapore extract).
* Malaysia and Singapore share one extract and one run; the duration is that run.
* *Venue rows (MB)*: on-disk size of the country's venue rows, indexes excluded.
* *Timezone %*: active venues with an IANA timezone. *Rules version*: `venue_rules.yaml` version of the run reported for the country.

### Attribution coverage

| Code | With state/region % | With locality % | Timezone % | Inactive (removed/merged) | Rules version |
|---|---:|---:|---:|---:|---:|
| IN | 100.0 | 36.5 | 100.0 | 138 | 3 |
| US | 100.0 | 66.6 | 100.0 | 152 | 3 |
| GB | 100.0 | 53.3 | 100.0 | 85 | 3 |
| CA | 100.0 | 77.4 | 100.0 | 0 | 3 |
| AU | 99.9 | 96.8 | 99.9 | 1 | 3 |
| AE | 100.0 | 63.7 | 100.0 | 1 | 3 |
| SG | 99.9 | 99.9 | 100.0 | 7 | 3 |
| MY | 100.0 | 32.1 | 100.0 | 16 | 3 |
| PH | 100.0 | 73.2 | 100.0 | 3 | 3 |
| FR | 100.0 | 98.7 | 100.0 | 37 | 3 |
| DE | 100.0 | 87.3 | 100.0 | 5 | 3 |
| NL | 100.0 | 99.6 | 100.0 | 2 | 3 |
| ES | 100.0 | 98.9 | 100.0 | 14 | 3 |
| IT | 99.9 | 99.1 | 100.0 | 3 | 3 |

### Timezones by country (top zones)

Active venues per IANA timezone, the 5 most frequent zones per country.

| Code | Venues | Distinct zones | Without timezone | Top zones (venues) |
|---|---:|---:|---:|---|
| IN | 34,454 | 7 | 0 | Asia/Kolkata (34,354), Asia/Dhaka (36), Asia/Shanghai (24), Asia/Kathmandu (20), Asia/Karachi (9) |
| US | 358,862 | 35 | 0 | America/New_York (150,188), America/Chicago (85,809), America/Los_Angeles (58,991), America/Denver (29,398), America/Detroit (16,490) |
| GB | 83,896 | 2 | 0 | Europe/London (83,862), Europe/Dublin (34) |
| CA | 73,752 | 28 | 0 | America/Toronto (33,874), America/Vancouver (13,716), America/Edmonton (6,365), America/Halifax (6,259), America/Winnipeg (2,786) |
| AU | 68,660 | 15 | 72 | Australia/Sydney (18,317), Australia/Melbourne (16,292), Australia/Brisbane (13,345), Australia/Perth (8,669), Australia/Adelaide (5,673) |
| AE | 2,064 | 2 | 0 | Asia/Dubai (2,063), Asia/Muscat (1) |
| SG | 1,967 | 1 | 0 | Asia/Singapore (1,967) |
| MY | 8,627 | 4 | 0 | Asia/Kuala_Lumpur (7,695), Asia/Kuching (922), Asia/Bangkok (5), Asia/Pontianak (5) |
| PH | 13,079 | 1 | 0 | Asia/Manila (13,079) |
| FR | 149,635 | 8 | 0 | Europe/Paris (148,699), Europe/Madrid (325), Europe/Rome (221), Europe/Zurich (132), Europe/Berlin (115) |
| DE | 171,169 | 10 | 0 | Europe/Berlin (170,211), Europe/Vienna (322), Europe/Prague (209), Europe/Zurich (160), Europe/Warsaw (119) |
| NL | 18,669 | 2 | 0 | Europe/Amsterdam (18,586), Europe/Brussels (83) |
| ES | 99,115 | 5 | 0 | Europe/Madrid (98,868), Africa/Ceuta (127), Europe/Lisbon (104), Europe/Andorra (15), Africa/Casablanca (1) |
| IT | 115,267 | 4 | 0 | Europe/Rome (114,686), Europe/Zurich (288), Europe/Vienna (179), Europe/Ljubljana (114) |

## Categories (all countries)

| Category | Group | Venues | Mapped | Associated | Point-only | Boundary coverage % | Not crowd-contribution eligible |
|---|---|---:|---:|---:|---:|---:|---:|
| Park / Garden (`park`) | natural | 295,105 | 275,794 | 23 | 19,288 | 93.5 | 0 |
| Religious site (`religious_site`) | religious | 185,473 | 177,461 | 1,438 | 6,574 | 96.5 | 185,473 |
| Nature reserve (`nature_reserve`) | natural | 79,031 | 76,915 | 4 | 2,112 | 97.3 | 0 |
| Mountain peak (`mountain_peak`) | natural | 72,351 | 4 | 8 | 72,339 | 0.0 | 0 |
| Tourist attraction (`tourist_attraction`) | attraction | 58,441 | 16,590 | 198 | 41,653 | 28.7 | 0 |
| Monument (`monument`) | attraction | 51,970 | 5,869 | 92 | 46,009 | 11.5 | 32,101 |
| Museum (`museum`) | heritage | 45,284 | 21,660 | 346 | 23,278 | 48.6 | 2 |
| Historic site (`historic_site`) | heritage | 44,044 | 28,907 | 108 | 15,029 | 65.9 | 11 |
| Archaeological site (`archaeological_site`) | heritage | 42,067 | 13,362 | 35 | 28,670 | 31.8 | 4 |
| Viewpoint (`viewpoint`) | natural | 39,107 | 1,445 | 67 | 37,595 | 3.9 | 0 |
| Lake (`lake`) | natural | 28,969 | 28,934 | 0 | 35 | 99.9 | 0 |
| Castle / Palace (`castle`) | heritage | 28,877 | 22,767 | 111 | 5,999 | 79.2 | 0 |
| Cave (`cave`) | natural | 27,426 | 113 | 6 | 27,307 | 0.4 | 0 |
| Public garden (`garden`) | natural | 24,767 | 20,786 | 6 | 3,975 | 84.0 | 0 |
| Beach (`beach`) | natural | 21,353 | 17,704 | 1 | 3,648 | 82.9 | 0 |
| Market (`market`) | shopping | 17,291 | 8,530 | 42 | 8,719 | 49.6 | 0 |
| Shopping mall (`shopping_mall`) | shopping | 15,266 | 12,973 | 269 | 2,024 | 86.7 | 0 |
| Island (`island`) | natural | 14,823 | 12,458 | 3 | 2,362 | 84.1 | 0 |
| Waterfall (`waterfall`) | natural | 13,673 | 13 | 1 | 13,659 | 0.1 | 0 |
| Picnic area (`picnic_site`) | natural | 13,302 | 4,874 | 9 | 8,419 | 36.7 | 0 |
| Art gallery (`art_gallery`) | heritage | 12,323 | 2,454 | 30 | 9,839 | 20.2 | 0 |
| Cultural attraction (`cultural_attraction`) | heritage | 11,878 | 5,582 | 105 | 6,191 | 47.9 | 0 |
| Natural attraction (`natural_attraction`) | natural | 9,514 | 2,812 | 1 | 6,701 | 29.6 | 0 |
| Landmark (`landmark`) | attraction | 7,671 | 2,878 | 53 | 4,740 | 38.2 | 2 |
| Fort (`fort`) | heritage | 6,335 | 4,703 | 13 | 1,619 | 74.4 | 0 |
| Bay / Cove (`bay`) | natural | 6,138 | 1,880 | 0 | 4,258 | 30.6 | 0 |
| Water park (`water_park`) | entertainment | 5,453 | 4,504 | 9 | 940 | 82.8 | 0 |
| National park (`national_park`) | natural | 4,480 | 4,315 | 0 | 165 | 96.3 | 0 |
| Zoo (`zoo`) | entertainment | 3,519 | 2,700 | 3 | 816 | 76.8 | 0 |
| Theme / amusement park (`theme_park`) | entertainment | 2,855 | 2,084 | 6 | 765 | 73.2 | 0 |
| Mountain pass (`mountain_pass`) | natural | 2,687 | 0 | 0 | 2,687 | 0.0 | 0 |
| Observation deck (`observation_deck`) | attraction | 2,652 | 1,156 | 13 | 1,483 | 44.1 | 0 |
| Heritage site (`heritage_site`) | heritage | 2,184 | 1,727 | 0 | 457 | 79.1 | 4 |
| Valley (`valley`) | natural | 1,596 | 22 | 0 | 1,574 | 1.4 | 0 |
| Shopping district (`shopping_district`) | shopping | 730 | 729 | 0 | 1 | 99.9 | 0 |
| Aquarium (`aquarium`) | entertainment | 581 | 290 | 1 | 290 | 50.1 | 0 |

## Storage (measured)

| Object | MB |
|---|---:|
| database | 4790.5 |
| destinations_heap | 1820.0 |
| destinations_toast | 1104.7 |
| destinations_indexes | 625.7 |
| destinations_total | 3550.8 |
| idx_destinations_location (GiST) | 232.1 |
| ix_destinations_name_trgm (GIN) | 180.6 |
| destination_osm_refs_total | 264.8 |
| places_total | 803.4 |
| venue_ingestion_runs_total | 0.4 |

* Venue rows: 1,199,680 (active and inactive); with a boundary: 788,333; OSM alias rows: 1,211,545.
* Average row: 1388 bytes (all), 1910 bytes (with a boundary); average stored boundary: 1478 bytes.
* **3181 bytes per venue** including indexes and alias rows.

| Capacity scenario (venues) | destinations + refs (MB) | Estimated compressed backup (MB) |
|---:|---:|---:|
| 100,000 | 318.1 | 184.5 |
| 500,000 | 1,590.3 | 922.4 |
| 1,000,000 | 3,180.5 | 1,844.7 |
| 5,000,000 | 15,902.7 | 9,223.5 |

Linear projection from the measured bytes per venue (table, TOAST, indexes, alias rows; places excluded because they scale with admin areas). Estimated backup uses the measured ratio of a compressed pg_dump (-Fc) to on-disk size, 57 % (1,605 MB dump for 2,764 MB of venue, alias, place and run tables, 2026-12-25).

## Query benchmark (measured on the imported data)

Measured on 2026-12-25 16:22 UTC with 1,199,403 active venues, before the rules v4/v5 `heritage=2` corrections (187 fewer active venues, 0.016 %); not re-run because that change does not affect the query plans or timings.

300 random existing venue locations per query shape, after 20 warm-up queries. Database: SQL executed through asyncpg on a local socket. API: full FastAPI request through the ASGI app in-process (includes summaries, category labels, photo and crowd-condition lookups; no network). Two passes over the same points run back to back; the first starts from the cache state at report time (cold after a restart or a large unrelated workload).

### First pass

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 8.08 | 78.09 | 181.44 | 190.85 | 18.1 | 0.0 | yes |
| DB nearby_25km | 4.47 | 21.73 | 41.36 | 89.79 | 20.2 | 0.0 | yes |
| DB nearby_50km_3_categories | 2.77 | 22.87 | 50.19 | 105.24 | 16.5 | 0.0 | yes |
| DB viewport_0.1deg | 1.26 | 2.93 | 4.7 | 9.52 | 30.5 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 14.85 | 26.01 | 34.1 | 102.92 | 19.3 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 8.72 | 11.82 | 14.56 | 19.59 | 15.2 | 0.0 | (same SQL) |

### Second pass (steady state)

| Query | Median ms | P95 ms | P99 ms | Max ms | Avg rows | Error rate | GiST index used |
|---|---:|---:|---:|---:|---:|---:|---|
| DB nearby_10km | 2.08 | 7.62 | 23.59 | 113.73 | 20.9 | 0.0 | yes |
| DB nearby_25km | 4.55 | 10.84 | 18.65 | 71.8 | 21.0 | 0.0 | yes |
| DB nearby_50km_3_categories | 5.45 | 10.34 | 26.48 | 75.77 | 21.0 | 0.0 | yes |
| DB viewport_0.1deg | 1.39 | 3.88 | 7.76 | 8.9 | 40.0 | 0.0 | yes |
| API GET /destinations r=25km limit=20 | 16.99 | 28.89 | 40.46 | 86.7 | 20.0 | 0.0 | (same SQL) |
| API GET /destinations bbox 0.1deg | 8.71 | 12.19 | 19.81 | 20.03 | 18.8 | 0.0 | (same SQL) |

Plan, `nearby_10km` (EXPLAIN ANALYZE, 1.02 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_25km` (EXPLAIN ANALYZE, 2.64 ms):

```
Limit
  Sort
    Index Scan using idx_destinations_location
```

Plan, `nearby_50km_3_categories` (EXPLAIN ANALYZE, 10.46 ms):

```
Limit
  Gather Merge
    Sort
      Bitmap Heap Scan on destinations
        Bitmap Index Scan using idx_destinations_location
```

Plan, `viewport_0.1deg` (EXPLAIN ANALYZE, 0.75 ms):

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
| 90 | gcc-states |  | update | succeeded | 102.5 | 259.0 | 9.5 | 224.2 | 2,478.3 |
| 91 | philippines |  | update | succeeded | 142.6 | 617.7 | 19.2 | 424.2 | 2,509.5 |
| 92 | australia |  | update | succeeded | 424.2 | 984.9 | 76.9 | 2,181.6 | 2,691.4 |
| 93 | netherlands |  | update | succeeded | 351.4 | 1,418.2 | 27.8 | 622.7 | 2,354.1 |
| 94 | spain |  | update | succeeded | 432.4 | 1,515.1 | 53.0 | 2,001.2 | 2,621.7 |
| 95 | italy |  | update | succeeded | 510.3 | 2,265.5 | 64.6 | 2,395.6 | 2,525.3 |
| 96 | germany |  | update | succeeded | 1,124.3 | 4,909.3 | 133.9 | 3,849.6 | 2,752.1 |
| 97 | france |  | update | failed | — | 5,141.2 | — | — | — |
| 130 | france |  | update | succeeded | 525.1 | 5,141.2 | 145.5 | 4,344.0 | 923.2 |
| 131 | canada |  | update | succeeded | 1,557.8 | 6,470.2 | 213.8 | 3,350.2 | 3,220.1 |
| 132 | us |  | update | failed | — | 12,351.0 | — | — | — |
| 133 | us |  | update | failed | — | 12,351.0 | — | — | 3,531.4 |
| 134 | us |  | update | succeeded | 1,299.2 | 12,351.0 | 366.7 | 8,631.9 | 1,708.9 |
