# Sprint 1 completion report: global venue discovery and boundaries

> **Update 2026-12-25.** The final, consolidated Sprint 1 status is in [SPRINT1_CLOSURE.md](SPRINT1_CLOSURE.md):
> blocker closure (B-31 to B-34, reward-catalogue and Android test failures), final per-country numbers (all 13
> extracts on rules v3, 1,199,403 active venues, timezone coverage 99.99 %), tests (backend 273 passed, 0 failed;
> Android 761, 0 failures), contract 0.6.0, resources, $0 spend, and the remaining founder decisions. The owner's
> corrections are in [SPRINT1_CORRECTIONS.md](SPRINT1_CORRECTIONS.md). The numbers below are the original Sprint 1
> state (commit `774797d`, contract 0.5.0).

Period: 2026-12-24 to 2026-12-25. Branch: `backend/sprint1-venue-discovery` (from `main` 87d76dc).
Contract: **0.5.0** (additive), SHA-256 `abafb1a8cdd9369d62a58812b0756e8601720804eb96fb5b8f8fc60c36fac6d7`.

**Status: Completed**, with the limitations listed in §7. All 14 target countries were imported with real
OpenStreetMap data by one pipeline. Nothing was deployed and no paid infrastructure was provisioned.

## 1. Deliverables

| # | Deliverable | Where |
|---|---|---|
| 1 | Repository audit | [REPOSITORY_AUDIT.md](REPOSITORY_AUDIT.md) |
| 2 | Architecture | [README.md](README.md), ADR-B021–B024 in `docs/ARCHITECTURE_DECISIONS.md` |
| 3 | Migration | `backend/migrations/versions/20261224_0008_venue_catalogue.py` (additive; upgrade/downgrade/`alembic check` tested) |
| 4 | Ingestion pipeline | `backend/app/domains/discovery/venues/` (`extract.py`, `staging.py`, `upsert.py`, `pipeline.py`), CLI `backend/scripts/venue_ingest.py` |
| 5 | Classification config | `venues/config/venue_rules.yaml` (35 categories, 46 rules, 14 exclusions) |
| 6 | Country registry | `venues/config/countries.yaml` (14 countries, 13 extracts, `CN` refused) |
| 7 | Boundary extraction and validation | `extract.py` (area assembly), `staging.py` (validation, Type A/B/C, dedup, admin attribution) |
| 8 | Geospatial APIs | `GET /destinations?bbox=`, `GET /destinations/{id}` (`venue` block), `GET /destinations/{id}/boundary` |
| 9 | Incremental updates | `--update` / `scheduled` (Geofabrik replication sequence, refresh_days), removal detection, stable ids |
| 10 | Automated tests | `tests/test_venue_classification.py` (50), `test_venue_pipeline.py` (10), `test_venue_api.py` (19); real OSM fixture `tests/fixtures/osm/goa_sample.osm.pbf` |
| 11–12 | Ingestion statistics, storage, cost | [COVERAGE_REPORT.md](COVERAGE_REPORT.md) + `coverage_report.json` (generated from the database), §3–§4 below |
| 13 | OpenAPI update | `contracts/openapi.yaml`, `contracts/openapi.sha256`, `docs/backend/API_ROUTES.md` |
| 14 | OSM licensing | [OSM_LICENSING.md](OSM_LICENSING.md) |
| 15 | Run instructions | [README.md § Running it](README.md#running-it) |
| — | Goa validation | [GOA_VALIDATION.md](GOA_VALIDATION.md), `goa_validation.json`, `scripts/venue_validate.py` |

## 2. Country results (real data, all from the database)

Source: Geofabrik extracts of 2026-12-23/24 (replication sequences per run in COVERAGE_REPORT.md).

| Country | Code | Status | Venues | Mapped (A) | Associated (B) | Point-only (C) | Boundary % | Duplicates merged | Last successful update (UTC) |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| India | IN | imported | 34,308 | 21,785 | 110 | 12,413 | 63.8 | 510 | 2026-12-24 21:34 |
| United States | US | imported | 352,997 | 246,333 | 450 | 106,214 | 69.9 | 3,716 | 2026-12-25 05:27 |
| United Kingdom | GB | imported | 83,111 | 58,226 | 198 | 24,687 | 70.3 | 805 | 2026-12-24 23:39 |
| Canada | CA | imported | 73,336 | 58,027 | 65 | 15,244 | 79.2 | 698 | 2026-12-25 03:17 |
| Australia | AU | imported | 68,348 | 51,354 | 75 | 16,919 | 75.2 | 498 | 2026-12-24 23:48 |
| United Arab Emirates | AE | imported (+1 incremental update) | 2,063 | 1,092 | 6 | 965 | 53.2 | 62 | 2026-12-25 05:34 |
| Singapore | SG | imported | 1,965 | 1,360 | 7 | 598 | 69.6 | 23 | 2026-12-24 21:38 |
| Malaysia | MY | imported | 8,599 | 4,731 | 24 | 3,844 | 55.3 | 43 | 2026-12-24 21:38 |
| Philippines | PH | imported | 12,974 | 7,058 | 22 | 5,894 | 54.6 | 141 | 2026-12-24 22:10 |
| France | FR | imported | 147,792 | 99,714 | 204 | 47,874 | 67.6 | 1,087 | 2026-12-25 00:35 |
| Germany | DE | imported | 168,958 | 95,586 | 900 | 72,472 | 57.1 | 2,084 | 2026-12-25 00:09 |
| Netherlands | NL | imported | 17,958 | 11,308 | 108 | 6,542 | 63.6 | 179 | 2026-12-24 22:15 |
| Spain | ES | imported | 98,286 | 56,133 | 220 | 41,933 | 57.3 | 834 | 2026-12-24 23:10 |
| Italy | IT | imported | 114,149 | 69,296 | 601 | 44,252 | 61.2 | 924 | 2026-12-24 23:24 |
| **Total** | | | **1,184,844** | **782,003** | **2,990** | **399,851** | **66.3** | **11,604** | |

Rejected candidates per country and reason, invalid geometry, attribution coverage and the category breakdown
are in COVERAGE_REPORT.md. *Mapped* and *associated* boundaries are OSM geometry. None of them is a verified
geofence.

Venues by group (all countries): natural 644,998 (parks 295,109, nature reserves 79,012, peaks 72,351, lakes
28,968, beaches 21,354…); religious 185,454; heritage and culture 191,106; attractions 117,597; shopping 33,285;
entertainment 12,404.

## 3. Resource consumption (measured)

Environment: Kiro Cloud sandbox, 8 vCPU, 30 GB RAM, local disk, PostgreSQL 16.10 + PostGIS 3.4.3 from
conda-forge (ADR-B014). It is not a production server, so measurements on production hardware will differ.

| Measure | Value |
|---|---|
| Downloaded (latest successful run per extract) | 40.2 GB from Geofabrik (largest: US 12.4 GB, Canada 6.5 GB, France 5.1 GB, Germany 4.9 GB). Interrupted attempts re-downloaded nothing; partial files were resumed |
| Filtered intermediate files | 3–7 % of the extract (US 363 MB, Canada 449 MB, Germany 164 MB, India 54 MB) |
| Peak temporary disk (extract + filtered files) | 12.7 GB (US); France 5.3 GB; India 1.8 GB. Deleted after each successful run |
| Peak staging space in PostgreSQL (UNLOGGED, dropped after the run) | 9.5 GB (US), 8.1 GB (Canada), 5.3 GB (France), 1.6 GB (India) |
| Peak memory (RSS of the importer) | 2.7 GB (2.4–2.7 GB for every country) |
| Processing time per country (excluding download) | IN 353 s · AE 58 s (incremental update 51 s) · MY+SG 77 s · PH 118 s · NL 227 s · ES 455 s · IT 505 s · GB 820 s · AU 463 s · DE 1,039 s · FR 1,053 s · CA ≈ 1,520 s · US ≈ 3,100 s (CA and US include the filter pass of the interrupted first attempt). About 2.7 h for all 14 countries |
| Final database size | 2,659 MB (`rova` database: venue tables, places, plus the pre-existing schema) |
| `destinations` | 2,049 MB total: heap 948 MB, TOAST (large polygons) 770 MB, indexes 330 MB |
| Spatial index | `idx_destinations_location` (GiST) 85 MB; trigram name index 92 MB |
| `destination_osm_refs` (1,196,455 alias rows) | 205 MB |
| `places` (admin areas with simplified boundaries) | 510 MB |
| Bytes per venue | **1,903 bytes** incl. indexes and alias rows (avg row 1,383 bytes; 1,893 with a boundary; avg stored boundary 1,468 bytes) |
| Backup | Measured `pg_dump -Fc` of the venue, alias, place and run tables: **1,605 MB** (159 s) |

### Capacity projections (linear, from the measured 1,903 bytes/venue)

| Venues | destinations + refs | Compressed backup (measured ratio 0.58) |
|---:|---:|---:|
| 100,000 | 190 MB | 110 MB |
| 500,000 | 952 MB | 552 MB |
| 1,000,000 | 1.9 GB | 1.1 GB |
| 5,000,000 | 9.5 GB | 5.5 GB |

These are capacity scenarios, not targets. Bytes per venue vary by country: Canada averages 5 KB per row
(very large lake and park polygons), India 850 bytes.

## 4. Costs

| Item | Cost |
|---|---|
| Data licence (OpenStreetMap, ODbL) | **0**, with attribution and share-alike obligations (OSM_LICENSING.md) |
| Geofabrik downloads | 0 (free service). 40.2 GB inbound |
| Cloud compute or storage incurred in this sprint | **None.** Everything ran inside the existing sandbox. Nothing was provisioned or purchased |
| Data transfer expenses incurred | None billed to ROVA |
| Recurring updates (estimate from the measurements) | India weekly plus the other extracts every 14 days ≈ 6–7 compute-hours/month on an 8 vCPU host, ≈ 90 GB/month inbound transfer (usually free on major clouds; confirm with the chosen provider), with 13 GB temporary disk and 10 GB database headroom during the largest (US) run. Running it as an off-peak cron job on the existing worker host adds no fixed cost if the host meets those disk and memory figures. Otherwise a short-lived VM per run is an option that needs owner approval (BLOCKERS B-32) |
| Storage growth | ≈ 1.9 GB of venue data now; backups ≈ 1.1 GB per full copy |

Prices were not looked up or assumed. Compute, storage and egress prices must come from the chosen provider.

## 5. Testing results

| Suite | Result |
|---|---|
| Full backend suite against real PostGIS (`pytest -q`) | **186 passed, 4 failed**, 2 deselected (perf/live markers). The 4 failures are `tests/test_reward_catalogue.py`, which already failed on `main` before this sprint (they depend on test order and pass alone) and are unrelated |
| New venue tests | 79, all passing: classification (50), pipeline (10), API (19) |
| Removed tests | 3 tests in `test_osm_ingestion.py` that covered the retired Goa-only extractor; its opening-hours parser tests (12) remain |
| Existing discovery tests (`test_discovery.py`, 12) | Pass: existing endpoints behave as before |
| Lint (`ruff check app tests scripts migrations`) | Pass |
| Contract (`export_openapi.py --check`, `gen_api_docs.py --check`, OpenAPI validation test) | Pass |
| Migrations (`upgrade head`, `downgrade 0007`, `upgrade head`, `alembic check`) | Pass, no drift |

Covered: tag classification, normalization (names, localized names, websites, subcategories), exclusions,
coordinate validation, polygon and multipolygon (with hole) extraction, self-intersecting geometry, oversized
and degenerate boundaries, Type B by name and by building type, no nearest-building association, point-only
venues, every dedup path, same name 2 km apart kept separate, idempotent re-import, incremental update (rename,
boundary change, removal, reappearance, admin deactivation respected), update-mode skip, Wikidata and
cross-source linking, dry run, interrupted-run recovery with checkpoint reuse, concurrent-run lock, nearby
search, category filters, cursor pagination (point and viewport), viewport queries, details, boundary
retrieval (simplified and full), invalid inputs (11 cases), GiST index use. Real-data integration: the Goa
fixture (real OSM objects from Old Goa and Aguada–Calangute).

### Query benchmark on the imported 1.18 M venues (COVERAGE_REPORT.md has the plans)

300 random existing venue locations, two back-to-back passes after 20 warm-up queries (ranges cover both passes; final report run 2026-12-25); error rate 0 for every
query; every plan uses `idx_destinations_location`.

| Query (database) | Median ms | P95 ms | P99 ms |
|---|---:|---:|---:|
| Nearby 10 km, 20 nearest | 1.6–1.8 | 3.9–4.8 | 15 |
| Nearby 25 km | 3.1–4.3 | 6.9–9.2 | 25 |
| Nearby 50 km, 3 categories | 2.5–4.9 | 9.8–10.7 | 14–17 |
| Viewport 0.1° | 1.2–1.3 | 3.1–3.5 | 6–10 |
| **API** `GET /destinations` r=25 km (full request, in-process) | 10.8–12.7 | 18.7–25.4 | 47–54 |
| **API** `GET /destinations?bbox=` 0.1° | 8.8–9.2 | 12.0–12.1 | 17–20 |

The 200 ms P95 target for typical indexed nearby searches is met in this environment. One earlier measurement,
taken right after the full test suite had evicted the cache, showed P95 131 ms and P99 204 ms for the 10 km
query. That is the cold-cache case to expect after restarts on a small host. The OS page cache was warm in the
reported passes.

## 6. API changes

| Endpoint | Status |
|---|---|
| `GET /api/v1/destinations` | **Extended**: `bbox` viewport mode; items gain `subcategory`, `boundary_type`. Existing point mode unchanged |
| `GET /api/v1/destinations/{id}` | **Extended**: `venue` object (see README.md) |
| `GET /api/v1/destinations/{id}/boundary` | **New** |
| `GET /search`, `/explore`, `/explore/hidden-gems`, `/quiet-nearby`, `/crowds/*`, all others | Unchanged |

All changes are additive. New fields are optional or defaulted (`boundary_type` defaults to `none`), and Android
decodes with `ignoreUnknownKeys` and maps unknown enum values to `UNKNOWN` (ADR-A203/A204). Kiro Local must
acknowledge 0.5.0 and display OpenStreetMap attribution for venue content (BLOCKERS B-31).

## 7. Limitations

**Data quality**
* Boundaries depend on mapping: waterfalls, viewpoints, peaks and caves are almost always nodes in OSM
  (0.0–3.9 % with a boundary). Parks, religious sites, nature reserves and lakes are 93–99 % mapped.
* Type B associations are deliberately rare (2,990; 0.25 %). They are mostly malls and churches in matching
  building outlines. Low-confidence associations rest on building type only.
* Notability rules keep everyday local places out (1.1 M+ objects rejected as not notable or unnamed in large
  extracts). Some genuine destinations without wikidata/tourism tags and without a large footprint are
  therefore missing. `tourist_attraction` still contains some low-value entries.
* Locality coverage is low where OSM has few city boundaries (India 30 %, Malaysia 18 %, Singapore 24 %).
  Region coverage is ≥ 99.9 % everywhere.
* Timezones are null for the US, Canada and Australia (several zones per country, no per-state mapping
  configured); `open_now` is then null.
* Wikidata linking found 0 real links because the development database held no Wikidata destinations (the demo
  database was not touched). The behaviour is covered by tests only.

**Technical**
* Updates refresh whole extracts (sequence-gated), not minutely diffs, so changes appear within 7–14 days
  (ADR-B023).
* Rejection counts for the US were not recorded: the successful run resumed from filter checkpoints, and for
  single-country extracts those counts are taken during the filter pass (shown as “—” in the report). Canada's
  are counted over the whole extract, including the border margin.
* India's national boundary relation cannot be assembled from the Geofabrik extract (one of 1,531 member ways is
  missing), so the state boundaries stand in for it.
* Downloads through the sandbox network proxy degraded on long transfers. They were solved with 64 MB range
  requests and a slow-transfer watchdog, and production networks may behave differently.
* The largest run (US) needs about 13 GB of temporary disk, 10 GB of temporary database space and 2.7 GB of RAM.
* Measurements come from a sandbox, not production hardware. The benchmark uses a local socket and in-process
  API calls (no network or TLS).

**Not done (out of scope or owner decisions)**
* No production or live deployment, and the live database is still empty (standing owner instruction).
  Imports ran against a development database only.
* Android does not yet use `bbox`, `boundary_type` or `/boundary` (Kiro Local).
* ODbL share-alike offer process and legal confirmation (OSM_LICENSING.md, B-31).
* Choice of production host for the scheduled refresh (B-32).

## 8. Notes for the owner

* The existing demo seed and demo data were not modified. The retired Goa-only OSM extractor was replaced by
  the pipeline, and `region_data.py import-osm` now calls the pipeline.
* No BestTime, crowd prediction, location tracking, geofence registration, visits, subscriptions, payments,
  creator programme, footprints, Local Awareness, Android UI or offline map code was changed.
