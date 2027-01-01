# Handoff to Local Kiro

From the regional destination intelligence audit (Agent K). Self-contained. No credentials are included, and none should
be pasted into any report. Check that a variable is set without printing its value.

## 0. Context

* Base: `main` at `63bcb0e`, audit date 2026-12-31 (sandbox clock). Audit branch `audit/regional-destination-intelligence`
  is local to the cloud sandbox and was not pushed.
* The cloud sandbox had no PostgreSQL server, no Docker and no Android SDK. No backend database test, Android build,
  emulator or device check was run. No BestTime request was made.
* Launch scope under study: 54 destinations in South Mumbai, Bandra-Juhu, Central Bengaluru and
  Lalbagh-Basavanagudi-Jayanagar.
* Analysis scripts and raw extracts stayed in the sandbox's git-ignored folder
  `.agents/tasks/rova-regional-destination-audit/`. A local machine will not have them; reports are the record.
* **Before any push of the audit branch:** ten withheld private-home names remain in its history (commits `4858c61` to
  `ab9dbb4`; the final tree is clean). Do not push until the integration owner decides. Do not rewrite history without
  that decision.

## 1. Local-only catalogue files to investigate

| Question | How to check | Why |
|---|---|---|
| Is there a curated Maharashtra or Bengaluru list, spreadsheet, map or note outside GitHub? | Ask the owner; search the owner's project folders for CSV, XLSX, KML, GeoJSON or notes naming destinations | It takes precedence over the audit's shortlist |
| Uncommitted or unpushed local work touching catalogue, location or recommendations? | `git status`, `git stash list`, unpushed branches in every local clone | Cloud audits cannot see it |
| Local copies of the catalogue dump | If present, check SHA-256 `6b9c2fa9b5979ae6e71f3c841dd10c9c626c75f57c63718f9ad74b7a1af79db5` | The canonical copy is the `catalogue-2026-12-26` release of the private `TirthC27/ROVA-DEV-DATA` |
| Photos or descriptions already collected | Ask the owner, with licence proof | Zero exist in the catalogue |

## 2. Database information unavailable in Cloud

| Question | Notes |
|---|---|
| Is any live, staging or developer database running? Which catalogue was it loaded from? | None is known (B-07, B-08). Ids differ if it came from a fresh OSM import |
| Does any database hold admin edits (deactivations, Hidden Gem flags)? | Would need carrying into a new environment |
| Does any database hold `besttime_venue_mappings` or ledger rows? | Mappings cost credits to rebuild; a restored database has neither |
| BestTime credits used this month and remaining | The balance read is itself a BestTime call; it needs founder approval |
| Name-search behaviour in real PostgreSQL | The audit's area-picker result is a Python replica of the ranking (SIMULATED). Verify "Bangalore", "Bengaluru", "Bombay", "Mumbai", "Pune" with `GET /search?type=place` |
| Query plans and timings for Quiet Nearby and Explore with 200 rows | Not measured here |

## 3. SDK, database and device tests required

| Test | Command or scope | Expected |
|---|---|---|
| Backend suite | PostgreSQL 16 + PostGIS, empty test database; `backend/tests` including `besttime/test_service.py` (with `test_hundred_concurrent_requests_one_upstream_call`), `test_crowds.py`, `test_sprint4_regressions.py`. The suite truncates tables: never point it at a shared database | Pass. `test_crowds.py:178-211` currently asserts the FINDING-1004 behaviour |
| BestTime client and matcher | `tests/besttime/test_client.py`, `test_matching.py` (67 passed in the cloud with mocks) | Pass |
| Branch stack | The same suite on `backend/perf-batch3` before integration | Pass, or report failures |
| Android | Build and unit tests, including `core/location` geofencing fixtures | Pass (the cloud ran only a Python fixture check, 920 checks and 0 failures, log not retained) |
| Screens | Explore, Quiet Nearby, destination page, area picker on an emulator or device with `minSdk` 33 | Confirm FINDING-510, the no-hero Quiet Nearby state, bare "km" from a hero (3500), photo fallbacks |
| Images | Real 1,280 px thumbnails in Quiet Nearby and details | Load size and crop check (estimates only so far) |

## 4. Location and geofencing verification

Follow `docs/backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md` (B-35, never run). Use only the tester's own device, with
consent, and record aggregate results; keep no movement history and publish no tester coordinates.

| Check | Why |
|---|---|
| Real GPS accuracy distribution in Mumbai and Bengaluru streets, malls and parks | The edge rule rejects a venue when the fix accuracy exceeds the distance to its edge; at 50 m, 80 % (MH) and 85 % (BLR) of eligible venues can never be selected (ESTIMATED) |
| Road beside Juhu Beach; mall entry; restaurant inside a mall; passing a large garden; long beach; dense streets; boundary jitter; app closed | The eight cases in `04-location/GEOFENCING_ACCURACY_AUDIT.md` section 5 are analysis only |
| Walk onto a large beach more than an hour after entering its 2.3 km monitoring circle | No further recheck is expected (LOC-004) |
| Dwell and heartbeat under Doze and a vendor battery manager; reboot; force stop | WorkManager jobs are deferred; effect unknown (LOC-006) |
| Battery, scenario S14 (three 24-hour configurations) | No battery figure exists |
| Footprint post inside Cubbon Park or Lalbagh, away from the centre | Expected to be rejected (only 20 % and 14 % of the polygons lie within 200 m of the point) |
| Approximate-location permission | Distances shown without "approximate" (LOC-010) |
| Permission denied, and location services off | Choose-area screen; no assumed city |
| Consent withdrawal then regrant with a queued event | On `main` the queued event can count (LOC-012; fixed on PR #11) |

Venue detection is recommended off for launch (owner decision). Device checks of presence are needed only if it stays on.

## 5. Local provider configuration checks

Report set or unset and the non-secret value of flags; never echo keys or tokens.

| Item | Expected | Note |
|---|---|---|
| `ROVA_BESTTIME_ENABLED` | unset or false, except during an approved validation | Default false |
| `ROVA_BESTTIME_API_KEY_PRIVATE`, `ROVA_BESTTIME_API_KEY_PUBLIC` | from environment or vault, not in files | Keys rotated on 2026-12-26 were never verified (`docs/backend/besttime/README.md:60-69`); verifying needs a BestTime call, so approval first |
| BestTime plan tier and live access | Recorded | Basic has no live data |
| Ledger limits (`ROVA_BESTTIME_*_LIMIT`) | Defaults are 50 a day and 100 a month forecast bucket, 200 total | Too low for launch; size after the owner picks a budget |
| `ROVA_BESTTIME_PROACTIVE_LIVE_ENABLED` | false | |
| `ROVA_MODE` | `live` for real content, never shared with demo data | |
| `ROVA_LOCATION_DISCLOSURE_VERSION` | empty until the disclosure is approved (B-13) | Empty means no observations are accepted in live mode |
| `presence_public_enabled` | false | Default |
| `ROVA_WIKIDATA_INGESTION_ENABLED` | false | Running it on the catalogue creates duplicate records |
| `ROVA_DEVDATA_GITHUB_TOKEN` | read access only | Confirm the write token exposed in the 2026-12-26 incident was revoked (`docs/backend/security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md:37`) |
| Reverse proxy, once a host exists | Overwrites `X-Forwarded-For`; does not log query strings | `--forwarded-allow-ips=*` lets a caller choose the per-IP key otherwise (COST-07) |

## 6. Report back

A short note with: curated-list answer; database state; test results with commands; device observations; configuration
flags (set or unset only). Put it under the audit's task folder or a new documentation file, not in another workflow's
reports.
