# Sprint 1 closure: global venue discovery and boundaries

Date: 2026-12-25. Branch: `backend/sprint1-venue-discovery` (from `main` 87d76dc), PR #4 (open, base `main`).
This file is the single closure report for Sprint 1. § 11 and § 12 list the final technical corrections made after
the first closure (contract 0.7.0, Hidden Gems credits, `heritage=2` audit and curated review, Pillow
re-verification, export clean-up). § 13 is the final status; § 9 lists what still needs the founder or a lawyer. It supersedes the status lines of
[SPRINT1_REPORT.md](SPRINT1_REPORT.md) (original Sprint 1 state, commit `774797d`) and
[SPRINT1_CORRECTIONS.md](SPRINT1_CORRECTIONS.md) (owner corrections, commits `e8f7e57`, `73e0a75`). Those files
keep their detailed history.

Sources for every number below: `final_verification.json`, `b33_refresh_measurements.json`,
`scheduler_validation.json`, `coverage_report.json` / [COVERAGE_REPORT.md](COVERAGE_REPORT.md),
`reproducibility_measurements.json` / [PRODUCTION_REPRODUCIBILITY.md](PRODUCTION_REPRODUCIBILITY.md),
[OPEN_DATA_EXPORT_PREVIEW.md](OPEN_DATA_EXPORT_PREVIEW.md), [DOCKER_TIMEZONE_VALIDATION.md](DOCKER_TIMEZONE_VALIDATION.md),
[TIMEZONE_EXCEPTIONS.md](TIMEZONE_EXCEPTIONS.md), [OSM_LICENSING.md](OSM_LICENSING.md),
[HERITAGE2_AUDIT.md](HERITAGE2_AUDIT.md), `heritage2_correction.json`, `docs/backend/SECURITY_EXCEPTIONS.md`,
`docs/backend/R2_STORAGE_EVALUATION.md`, `docs/backend/INFRASTRUCTURE_COST_POLICY.md`,
`docs/android/TEST_REPORT.md`, `docs/android/CONTRACT_COORDINATION.md`, the GitHub Actions API for run ids and
job times, and `git show 774797d:docs/backend/venues/coverage_report.json` for the Sprint 1 baseline.
MB = 10^6 bytes, MiB = 2^20 bytes.

## 1. Status summary

| Area | Status |
|---|---|
| Venue catalogue (14 countries, development database `rova`) | Implemented and verified in development. All 13 extracts imported with venue rules v3 (digest `2aea78427cb7`); the `heritage=2` corrections of rules v4 and v5 (digest `1b98e37ef4f3`) applied to the affected rows without a re-import. **1,199,216 active venues** (1,199,403 before the corrections). Live database untouched and still empty (standing owner instruction) |
| Backend tests | Local (final): **311 passed, 0 failed, 0 skipped, 2 deselected** (perf and live, as before). CI on `121905c`: 311 passed, 2 deselected, audit "No known vulnerabilities found, 1 ignored" (backend 51833524389, 51833529157) |
| Android tests | Full suite at the first closure: 761 unit tests, 0 failed, 3 skipped (pre-existing, `:core:maps`). Final corrections: the 7 affected modules re-run, 181 tests, 0 failed, 0 skipped; `verifyContractPin` 0.7.0 PASS (§ 4.2) |
| Contract | **0.7.0** (additive: `attributions` on `QuietNearbyResponse`), SHA-256 `5746842f02369be199a5dab9004163f526600ff83e1c387a1a1abddcbed05429`; API docs up to date; Android pins 0.7.0 |
| Docker image timezones (B-34) | Closed: GitHub Actions run 51778480986 passed |
| Scheduled refresh (B-32) | Mechanism validated in the sandbox only. **Production scheduling is not operational** (no host chosen) |
| OSM licensing (B-31) | Technical requirements implemented, including Quiet Nearby (contract 0.7.0) and the Hidden Gems venue and photo credits. **Legal sign-off outstanding.** ROVA-OpenData regenerated after the v5 corrections, validated, reproduced, ready for publication, **not published** (awaiting the founder's final approval and the official contact e-mail; owner `TirthC27` decided) |
| Infrastructure | Nothing provisioned or purchased. **$0 actual spend.** Production is not operational. Plan A and Plan B both maintained; AWS Activate not assumed; R2 preferred subject to validation on a real bucket; **no database backups on R2** until the privacy and storage-location review |
| Commits and CI | All work committed and pushed to `backend/sprint1-venue-discovery` (PR #4). Final corrections `a7da7a0`…`121905c`; CI green on `121905c`: backend 51833524389 (push) and 51833529157 (pull_request). Earlier: backend 51818912126 and 51818905614 on `f30aacb`; docker-timezones 51817980033 on `5faf7bf` |

This sprint does **not** make ROVA production-ready and does **not** establish legal compliance with the ODbL.

## 2. Blocker-by-blocker closure

"Verified implementation" means automated tests or measured runs in the sandbox or CI. "Pending deployment"
lists what still has to happen on a real host. "Pending publication or legal approval" lists founder or legal
actions.

| Item | What was done | Evidence | Verified implementation | Pending deployment | Pending publication or legal approval |
|---|---|---|---|---|---|
| **B-31** OSM licensing, attribution, ODbL share-alike offer | API attribution on lists and details (contract 0.6.0: `attributions`, `attribution_url`, `license_notice`, `database_url`; 0.7.0: `attributions` on Quiet Nearby). Android venue credit on Quiet Nearby (server sources) and Hidden Gems (§ 11). ROVA-OpenData exporter (`backend/scripts/venue_open_data_export.py`, `app/domains/discovery/venues/open_data.py`) and independent validator (`backend/scripts/ci/open_data_validate.py`). Android credits on map, lists, detail and an "Open data & licences" screen. 224 synthetic `country` places found by the validator, excluded from the export, no longer created by the importer, and deleted from the dev DB by migration 0010 | Final export `/projects/sandbox/ROVA-OpenData-export/` (not published, regenerated 19:46 UTC after rules v5): 1,199,680 venues (1,199,216 active, 464 inactive), 176,142 places, 31 data files, 37 release assets, 972,135,632 bytes; validator `ok=true`, 0 failed checks, counts equal to the database in all 14 countries; FR/GB/SG re-export byte-identical; export 498 s, validation 151 s. Superseded exports deleted, manifests kept in `open_data_history/`. Manifest `url_source` = `registry (local copy imported)` for IN, Goa, MY/SG/BN, GB, `run` for the rest. Tests: `tests/test_venue_open_data.py` 7 passed. Restore smoke test: detail `attributions` = OpenStreetMap, ODbL 1.0, `database_url` null. Android: `OpenDataAttributionTest`, `SourceCreditsTest`, `DestinationProvenanceTest`, `OpenDataLicencesScreenTest` pass (TEST_REPORT.md, 2026-12-25) | Yes, in development and Android unit tests | `ROVA_OPEN_DATA_URL` unset in every environment; export from the production database not done (production DB does not exist); Android credit rendering not checked on a device | **Founder's final approval to publish**; repository `TirthC27/ROVA-OpenData` to be created on approval; **official public contact e-mail**; **formal legal review** (OSM_LICENSING.md § 7 items 2–3). Status: OPEN (founder/legal) |
| **B-32** Host for scheduled venue refreshes | One entry point for every host: `backend/scripts/venue_refresh.sh` (host lock, retries, JSON log, `nice`/`ionice`), systemd/cron units in `deploy/venue-refresh/`, Plan A templates in `deploy/aws/` (NOT DEPLOYED) | `scheduler_validation.json`: 16 wrapper invocations, 14 JSONL summary lines; 3 interrupted runs (France 97, US 132 and 133) recovered by the next invocation with checkpoint reuse; `nothing_due` run exit 0; lock test: second wrapper exits `already_running`, 0 pipeline runs created. `tests/test_venue_refresh.py` 6 passed | Yes, sandbox only | **No production host.** No timer or schedule is enabled anywhere outside the sandbox | Founder: Plan A or Plan B and the host (depends on B-07) |
| **B-33** Refresh the 10 extracts still on rules v1 | `venue_refresh.sh --max-extracts 1`, one extract per invocation, runs 90–96, 130, 131, 134 | `b33_refresh_measurements.json`: all 13 extracts rules v3, digest `2aea78427cb7`; 1,185,813 → 1,199,403 active (+13,590); 13,628 new ids; 0 baseline rows missing; 38 newly inactive; 44 ids changed primary OSM ref; 0 OSM objects shared by two active destinations; 35.93 GB downloaded; 2.84 h wrapper wall time | Yes, development database | Not run on a production database (none exists) | None. The `heritage=2` follow-up for the US and France is done (§ 11, HERITAGE2_AUDIT.md) |
| **B-34** tz database in the Docker image | Workflow `.github/workflows/docker-timezones.yml` and helpers `backend/scripts/ci/` | Run [51778480986](https://github.com/TirthC27/ROVA/actions/runs/51778480986), commit `cf7d986`, PASS: image tzdb 2026f (Debian `tzdata 2026f-0+deb13u1`), all 419 dataset tzids load, 145 DST/offset checks, 36 TEST venues across zones, 4 remote-island points null, backup/restore fingerprints identical, API `open_now` checks pass. No Dockerfile change needed | Yes, CI | Image not deployed anywhere. Workflow has no schedule; base tag `python:3.12-slim` floats | None |
| Remote-island timezone exceptions (part of the timezone correction) | Policy: no invented timezone | TIMEZONE_EXCEPTIONS.md: 72 active AU venues with `timezone = null` (64 Heard Island and McDonald Islands, 6 Ashmore Reef, 2 Cartier Island). Reconciled with the earlier 71 (Budd Pass, `node/2854192031`, added by rules v3) and with the Docker test's 4 synthetic TEST points | Yes | — | — |
| **Reward-catalogue test failures** (4 tests in `tests/test_reward_catalogue.py`, failing since before Sprint 1) | Root cause: `app/demo/seed.py` reset truncated `reward_catalogue` because it was not in `KEEP`. Fix: table added to `KEEP`, rows restored to the migration-0006 values on reset | Regression test `test_demo_reset_keeps_and_restores_reward_catalogue` (`tests/test_demo_live.py`). Full suite 273 passed locally (was 221 passed, 4 failed); **CI on `f30aacb`: backend runs 51818912126 and 51818905614 succeeded, 280 passed, 2 deselected**. CI before the fix: backend runs 51735086866, 51735116034 (`774797d`), 51775242644, 51775248443 (`e249cc4`), 51778485746 (`cf7d986`) all failed in "Tests (PostGIS)"; the last one: 4 failed, 221 passed | Yes, locally and in CI | — | — |
| **Android test failures** (3 found after B-31) | `ReducedMotionTest`: test updated to the stepper widths from 7849aaa (stricter bounds). `verifyExcludedFeatures`: interim copy "Discover hidden gems." restored (A-COPY-02). Roborazzi goldens re-recorded (ADR-A102). Root cause in all three: stale tests, strings or goldens after commit 7849aaa, not the platform (69f6e03 verifies pixel-exact on Linux). Also fixed: Gradle "no tests discovered" on 3 modules without test sources (`allowNoTestsWithoutHostTestSources()`), and `verifyContractPin` by adopting 0.6.0 | TEST_REPORT.md, 2026-12-25 sections: 761 tests, 0 failures, 3 skipped; `verifyContractPin` PASS; `verifyRoborazziDebug` 32/32 and 4/4 unchanged; `verifyExcludedFeatures` PASS; `:app:assembleDemoDebug` and `:app:assembleLiveDebug` BUILD SUCCESSFUL | Yes, Linux sandbox | No device or emulator run; no call to a running backend | A-COPY-02 resolved: the owner kept "Discover hidden gems." (2026-12-25) |
| **Contract 0.6.0 and 0.7.0 adoption** (CC-23, CC-24) | Backend published 0.6.0, then 0.7.0 (`attributions` on `QuietNearbyResponse`); Android re-pinned, DTOs, `bbox`, `getDestinationBoundary`, mappers, Quiet Nearby attributions | `export_openapi.py --check`: up to date, 0.7.0, `5746842f…05429`; `gen_api_docs.py --check`: up to date. `android/contract/CONTRACT_PIN` = 0.7.0; `ContractConformanceTest` passes (75 app-facing operations). The 0.7.0 diff is additive only (one new property, version) | Yes | — | — |
| **Synthetic country places** (found during B-31 validation) | Migration `0010` (`backend/migrations/versions/20261225_0010_remove_synthetic_country_places.py`, data-only, idempotent, downgrade is a no-op); importer filter `a.osm_id > 0` (`upsert.py`); export filter (`open_data.py`) | Dev DB: 224 → 0 synthetic places (ES 17, FR 13, IN 35, MY 15, NL 12, PH 82, US 50). Round trip on `rova_test`: 0009/0010 → downgrade 0007 → upgrade head, `alembic check` clean. Tests `test_synthetic_negative_relation_places_are_not_exported`, `test_country_area_from_subdivisions_creates_no_synthetic_places` | Yes | Runs automatically with `alembic upgrade head` on any future database | — |
| **Object storage (B-07 storage part)** | Cloudflare R2 compatibility and cost evaluation; config bugs F1–F4 fixed (credentials through `Settings`, TTL 1–604,800 s, diagnostics list missing `ROVA_S3_*`, `auto` region requires an endpoint) | R2_STORAGE_EVALUATION.md; `tests/test_storage_r2_compat.py` 27 passed standalone (0.30 s) and in the suite. Presigned URLs valid for R2 with no code change. Map delivery $0/month up to 100,000 MAU under the stated assumptions | Yes, offline tests only | No bucket exists; no request was sent to R2; Range, expiry and latency on a real bucket not measured | Founder: Cloudflare account, R2 subscription checkout (payment method likely required), bucket and tokens (R2_STORAGE_EVALUATION.md § 10) |
| **Production reproducibility** | Path A (re-import) and path B (dump/restore) documented with existing tools | Final restore test 16:06 UTC: dump 1,796,676,157 bytes in 169.2 s; restore 138.7 s; all checksums identical (1,199,680 destinations, 1,211,545 OSM refs, 176,366 places, 71,538 timezone parts); 7/7 indexes valid; API nearby, bbox, detail, boundary HTTP 200 | Yes, same server | No production database to restore into. The test ran before migration 0010, at head 0009 | — |
| **B-07** Hosting and deployment target | Founder preference recorded: region `ap-south-1` and Cloudflare R2. Plan A / Plan B framework (ADR-B029, INFRASTRUCTURE_COST_POLICY.md) | INFRASTRUCTURE_COST_POLICY.md § 2–3, § 11 | — | **Nothing provisioned.** No AWS account, no credits confirmed, no R2 account | Founder: Plan A or B, production API/DB host, AWS Activate outcome, R2 approvals |

## 3. Per-country final state

Rules v3 imports everywhere, with the rules v4/v5 `heritage=2` corrections applied (IN, US, GB, FR, NL, ES changed). Venues are active venues. Baseline = Sprint 1 report commit `774797d` (rules v1). Run = the
`venue_ingestion_runs` id of the last successful run for the country.

| Country | Code | Run | Venues | Sprint 1 | Δ | Mapped | Associated | Point-only | Boundary % | Timezone % | Locality % (Sprint 1) | Inactive |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| India | IN | 87 | 34,454 | 34,308 | +146 | 21,845 | 110 | 12,499 | 63.7 | 100.0 | 36.5 (30.4) | 138 |
| United States | US | 134 | 358,862 | 352,997 | +5,865 | 247,464 | 453 | 110,945 | 69.1 | 100.0 | 66.6 (66.6) | 152 |
| United Kingdom | GB | 89 | 83,896 | 83,111 | +785 | 58,488 | 200 | 25,208 | 70.0 | 100.0 | 53.3 (51.6) | 85 |
| Canada | CA | 131 | 73,752 | 73,336 | +416 | 58,086 | 65 | 15,601 | 78.8 | 100.0 | 77.4 (77.2) | 0 |
| Australia | AU | 92 | 68,660 | 68,348 | +312 | 51,439 | 75 | 17,146 | 75.0 | 99.9 | 96.8 (96.8) | 1 |
| United Arab Emirates | AE | 90 | 2,064 | 2,063 | +1 | 1,092 | 6 | 966 | 53.2 | 100.0 | 63.7 (60.9) | 1 |
| Singapore | SG | 88 | 1,967 | 1,965 | +2 | 1,361 | 7 | 599 | 69.5 | 100.0 | 99.9 (23.5) | 7 |
| Malaysia | MY | 88 | 8,627 | 8,599 | +28 | 4,750 | 24 | 3,853 | 55.3 | 100.0 | 32.1 (17.8) | 16 |
| Philippines | PH | 91 | 13,079 | 12,974 | +105 | 7,062 | 23 | 5,994 | 54.2 | 100.0 | 73.2 (73.1) | 3 |
| France | FR | 130 | 149,635 | 147,792 | +1,843 | 100,234 | 207 | 49,194 | 67.1 | 100.0 | 98.7 (98.8) | 37 |
| Germany | DE | 96 | 171,169 | 168,958 | +2,211 | 95,962 | 898 | 74,309 | 56.6 | 100.0 | 87.3 (87.3) | 5 |
| Netherlands | NL | 93 | 18,669 | 17,958 | +711 | 11,575 | 112 | 6,982 | 62.6 | 100.0 | 99.6 (99.6) | 2 |
| Spain | ES | 94 | 99,115 | 98,286 | +829 | 56,227 | 220 | 42,668 | 57.0 | 100.0 | 98.9 (98.9) | 14 |
| Italy | IT | 95 | 115,267 | 114,149 | +1,118 | 69,410 | 601 | 45,256 | 60.7 | 100.0 | 99.1 (99.1) | 3 |
| **Total** | | | **1,199,216** | **1,184,844** | **+14,372** | **784,995** | **3,001** | **411,220** | **65.7** | **99.99** | | **464** |

Malaysia and Singapore share one extract and one run (88). Australia's 99.9 % timezone coverage is the 72
documented exceptions. Admin region coverage is 99.9–100.0 % in every country. *Mapped* and *associated* boundaries
are OSM geometry, not verified geofences.

### Old → new totals

| Measure | Sprint 1 (`774797d`) | Closure | Note |
|---|---:|---:|---|
| Active venues | 1,184,844 | 1,199,216 | +14,372 (B-33: +13,590; rules v4: −181; v5: −6) |
| Destination rows (active + inactive) | 1,184,871 | 1,199,680 | |
| Inactive venues | 27 | 464 | Kept, never deleted (`source_removed`, `merged`); 187 net from the v4/v5 corrections |
| Mapped / associated / point-only | 782,003 / 2,990 / 399,851 | 784,995 / 3,001 / 411,220 | Most new venues are OSM nodes (passes, valleys, memorials) |
| Boundary coverage | 66.3 % | 65.7 % | |
| Timezone coverage | 58.2 % | 99.99 % | US, CA, AU were null; 72 AU venues null by design |
| Venue rules | v1 (all extracts) | v3 imports (all 13 extracts) + v4/v5 corrections | Digests `2aea78427cb7` → `b49e59a72c6f` → `1b98e37ef4f3`; the next refresh of each extract runs v5 |
| OSM alias rows | 1,196,456 | 1,211,545 | |
| `places` rows | — | 176,142 | 176,366 before migration 0010 removed 224 synthetic rows |
| Database size (`rova`) | 2,788 MB | 4,790.5 MB | Includes dead space from re-imports; a restored copy of the same catalogue is 3,056 MB |
| Bytes per venue (incl. indexes, alias rows) | 1,903 | 3,181 | Measured on the bloated database; not comparable with Sprint 1 |
| Contract | 0.5.0 (`abafb1a8…6d7`) | 0.7.0 (`5746842f…05429`) | Additive (0.6.0, 0.7.0) |
| Backend tests | 186 passed, 4 failed | 311 passed, 0 failed | |
| Venue tests | 79 | 164 | |

## 4. Tests

### 4.1 Backend (sandbox, real PostgreSQL 16.10 + PostGIS 3.4.3)

| Check | Result |
|---|---|
| `pytest -q -W default` (final, after the § 11 corrections) | **311 passed, 0 failed, 0 skipped, 2 deselected**; 253 s. Earlier closure run after migration 0010: 273 passed, 230 s, peak RSS 1,040 MiB (final_verification.json) |
| Deselected `perf` (`tests/test_perf.py`) | Run separately: 1 passed (7.74 s), `rova_test` with 50,000 synthetic rows, GiST index used, `GET /destinations` r=25 km P95 7.41 ms |
| Deselected `live` (`tests/test_ingestion.py::test_live_wikidata_small_bbox`) | Not run. It calls the real Wikidata API; the result would depend on a third-party service and is outside offline verification |
| Venue test files | 164 passed: API 26, classification 50, corrections 63, open data 7, pipeline 12, refresh 6. Also `test_crowds.py` 13 and `test_image_decoders.py` 8 |
| `tests/test_storage_r2_compat.py` | 27 passed (in the suite and standalone, 0.30 s) |
| `ruff check app tests scripts migrations` | All checks passed |
| `ruff format --check` | Fails on 4 pre-existing files untouched since `main` 87d76dc (`app/domains/maps/packaging.py`, `app/domains/maps/router.py`, two old `0004` migrations). Left unchanged (unrelated) |
| Contract (`export_openapi.py --check`, `gen_api_docs.py --check`) | Up to date, 0.7.0, `5746842f02369be199a5dab9004163f526600ff83e1c387a1a1abddcbed05429` |
| Migrations on `rova_test` | 0009 and 0010 → downgrade 0007 → upgrade head; `alembic check` no new operations (3 informational trigram-index warnings) |

### 4.2 Android (Linux sandbox, Temurin 21, Gradle 9.6.0, `sh ./gradlew`)

| Check | Result |
|---|---|
| `testDebugUnitTest` + `:app:testDemoDebugUnitTest` + `:app:testLiveDebugUnitTest` (`--rerun`) | **761 tests, 0 failures, 3 skipped**, 38 module/variant runs (was 740 / 0 / 3) |
| 3 skips in `:core:maps` | TEST_REPORT.md: "The 3 skipped tests in `:core:maps` are the same ones skipped before B-31. No new skips." The report gives no further reason. In code they are JUnit assumptions on local dev-map data that is not in the repository: `ManifestMappingTest` ("run devtools/maps/manifest.ps1 to generate dev manifests"), `StreetGraphTest` (`devtools/maps/data/Goa.tsv`), `LocalPlacesTest` (a `south-goa-*.pmtiles` file) |
| `:core:network:verifyContractPin` | PASS (0.7.0, `5746842f…05429`); `ContractConformanceTest` 75 app-facing operations |
| Final corrections (§ 11): `verifyContractPin` + `testDebugUnitTest` of `:core:network`, `:core:ui`, `:core:data`, `:feature:hiddengems`, `:feature:quietnearby`, `:feature:explore`, `:feature:search` | **181 tests, 0 failures, 0 skipped** (network 56, ui 9, data 62, hiddengems 15, quietnearby 21, explore 10, search 8), including the 3 new tests. `verifyExcludedFeatures`, `:app:assembleDemoDebug` and `:app:assembleLiveDebug`: BUILD SUCCESSFUL (every module compiles against the changed `core:model`/`core:network`). The unit tests of the other modules were not re-run: their code did not change |
| `verifyExcludedFeatures --rerun` | PASS |
| `verifyRoborazziDebug` | PASS: designsystem 32/32, brand 4/4 unchanged |
| `:app:assembleDemoDebug`, `:app:assembleLiveDebug` | BUILD SUCCESSFUL |
| Not run | Device or emulator checks, calls to a running backend, lint |

### 4.3 CI (GitHub Actions, branch `backend/sprint1-venue-discovery`)

| Run | Workflow | Commit | Result | Job time |
|---|---|---|---|---:|
| 51735086866 | backend (push) | `774797d` | failure: Tests (PostGIS), the 4 reward-catalogue tests | 2 min 19 s |
| 51735116034 | backend (pull_request) | `774797d` | failure: same | 2 min 15 s |
| 51775242644 | backend (push) | `e249cc4` | failure: same | 2 min 52 s |
| 51775248443 | backend (pull_request) | `e249cc4` | failure: same | 3 min 7 s |
| 51778480986 | docker-timezones (push) | `cf7d986` | **success** (B-34) | 2 min 58 s |
| 51778485746 | backend (pull_request) | `cf7d986` | failure: 4 failed, 221 passed (reward catalogue) | 2 min 17 s |

Later runs: backend 51818912126 / 51818905614 on `f30aacb` succeeded (280 passed). Final corrections (§ 11) on
`121905c`:

| Run | Workflow | Commit | Result | Job time |
|---|---|---|---|---:|
| 51833524389 | backend (push) | `121905c` | **success**: ruff, contract 0.7.0 up to date, API docs up to date, migrations, **311 passed, 2 deselected**, audit "No known vulnerabilities found, 1 ignored" | 3 min 7 s |
| 51833529157 | backend (pull_request) | `121905c` | **success**: same, 311 passed, 2 deselected | 3 min 17 s |

| Run | Workflow | Commit | Result |
|---|---|---|---|
| 51839590624 | backend (push) | `d491470` | **success**: contract 0.7.0 up to date, **318 passed, 2 deselected**, audit "No known vulnerabilities found, 1 ignored" |
| 51839594810 | backend (pull_request) | `d491470` | **success**: same, 318 passed, 2 deselected |

`docker-timezones` did not run on `121905c` (path filter; no Dockerfile or timezone change); its last run is
51778480986 (B-34).

## 5. Performance

All numbers come from the sandbox (8 vCPU, about 31 GB RAM, local disk, shared with other workloads), with
in-process API calls (no network or TLS). Production hardware will differ.

### 5.1 Steady state (final catalogue, `venue_ingest.py report --benchmark`, 300 random venue points, second pass)

| Query | Median ms | P95 ms | P99 ms | Max ms | Errors |
|---|---:|---:|---:|---:|---:|
| DB nearby 10 km, 20 nearest | 2.08 | 7.62 | 23.59 | 113.73 | 0 |
| DB nearby 25 km | 4.55 | 10.84 | 18.65 | 71.80 | 0 |
| DB nearby 50 km, 3 categories | 5.45 | 10.34 | 26.48 | 75.77 | 0 |
| DB viewport 0.1° | 1.39 | 3.88 | 7.76 | 8.90 | 0 |
| API `GET /destinations` r=25 km | 16.99 | 28.89 | 40.46 | 86.70 | 0 |
| API `GET /destinations?bbox=` 0.1° | 8.71 | 12.19 | 19.81 | 20.03 | 0 |

Every plan uses `idx_destinations_location` (GiST). The first pass, starting from the cache state at report
time, measured P95 78.09 ms and P99 181.44 ms for DB nearby 10 km: that is the cold-cache case after a restart.

### 5.2 During a refresh (B-33, benchmark started while the importer was in the destinations upsert)

| Measurement | DB nearby 10 km P95 / P99 / max ms | API r=25 km P95 ms | Errors |
|---|---|---:|---:|
| Before B-33 (idle) | 18.33 / 47.01 / 89.28 | 22.87 | 0 |
| Germany, run 96 (batch 20,000, no pause) | 42.65 / 164.73 / 468.87 | 33.16 | 0 |
| France, run 130 (batch 5,000, 50 ms pause, async commit) | 80.93 / 173.50 / 1,365.56 | 29.69 | 0 |
| Canada, run 131 (batch 5,000, 250 ms pause) | 168.54 / 381.97 / 2,915.78 | 58.81 | 0 |
| US, run 134 (batch 5,000, 50 ms pause, unchanged rows filtered) | 90.91 / 178.31 / 488.90 | 45.84 | 0 |
| US, same session after the run | 7.17 / 17.25 / 51.08 | 29.04 | 0 |

Nearby P95 stayed below the 200 ms target with 0 errors in every write-phase measurement (maximum 168.5 ms,
Canada). Single queries reached 2.9 s. The write-throttling settings did not measurably lower latency: a
controlled A/B replay on the 359,014 US rows found no difference from idle (nearby 10 km P95 4.6–15 ms vs
4.5–15 ms idle). Both API and importer wait on `IO/DataFileRead`. The throttling adds about 1.5 % to the US run
(about 54 s). A production refresh should run off-peak (03:00 IST in the Plan A and Plan B designs).

## 6. Resources and expenses

### 6.1 Measured resources

| Workload | Measured |
|---|---|
| Sprint 1 full import (14 countries, rules v1) | 40.2 GB download; about 2.7 h processing; peak RSS 2.7 GB; peak temporary disk 12.7 GB (US); peak staging 9.5 GB (US) |
| B-33 refresh (10 extracts, rules v3) | 35.93 GB download; 2.84 h wrapper wall time; 3.09 importer CPU-hours (incomplete: runs 97 and 132 were killed before CPU was recorded; PostgreSQL server CPU not included); peak RSS 3.53 GB (US), 3.22 GB (Canada); peak temporary disk 12.72 GB (US); peak staging 8.63 GB (US) |
| Open-data export | After rules v5: 498 s, validation 151 s, release 972,135,632 bytes; FR/GB/SG reproducibility re-export 71 s. After v4: 490 s. Earlier: 499 s; full run 495.9 s and 179.8 MiB peak RSS; validation 116.4 s, 211.5 MiB |
| Backup / restore (path B) | Dump 1,796,676,157 bytes in 169.2 s; restore 138.7 s; peak free disk 4.85 GB (dump + restored database) |
| Backend test suite | 230 s, peak RSS 1,040 MiB |
| Database | 4,790.5 MB on disk (`rova`, with dead space); restored copy 3,056 MB |
| Recurring refresh (estimate from Sprint 1) | India weekly, others every 14 days: about 6–7 compute-hours and about 90 GB inbound per month on an 8 vCPU host |

### 6.2 Expenses

| Item | Amount |
|---|---|
| Cloud compute, storage, databases, object storage | **$0.** Nothing provisioned or purchased; everything ran in the existing Kiro sandbox |
| Data (OpenStreetMap via Geofabrik, timezone-boundary-builder) | $0 (free downloads; ODbL obligations apply) |
| GitHub Actions on this branch | 6 runs, 15 min 48 s of job time (19 min when rounded up per job). The Actions timing API reports `billable` 0 ms for each run. No charge to ROVA is recorded |
| Paid APIs (BestTime or others) | None used |
| **Actual spend** | **$0** |

Projected, not approved: Plan A refresh about $0.7–2.1/month gross in `ap-south-1` (credits would absorb it if
granted); a Plan B production host about $24–56/month (INFRASTRUCTURE_COST_POLICY.md § 2.2, § 8, § 14).

## 7. Licensing status

| Item | Status |
|---|---|
| ODbL technical requirements (attribution in API, Android, map; ODbL notice; open-data export with LICENSE, ATTRIBUTION, SCHEMA, manifest, SHA256SUMS) | **Technically implemented** and tested (OSM_LICENSING.md § 4–6) |
| Legal confirmation | **Outstanding.** No lawyer has reviewed it. ROVA must not describe its OSM use as legally compliant (OSM_LICENSING.md § 7 item 2; questions 3a–3g) |
| ROVA-OpenData | **Ready for publication, not published.** Documents staged in `/projects/sandbox/ROVA-OpenData/` (repository URL `https://github.com/TirthC27/ROVA-OpenData` filled in); data regenerated after rules v5, validated and reproduced in `/projects/sandbox/ROVA-OpenData-export/` (superseded v3/v4 exports deleted; manifests in `docs/backend/venues/open_data_history/`). No repository, release or upload exists |
| Blocking inputs | Founder's final approval; **official public contact e-mail** (README placeholder `<CONTACT EMAIL: …>`); then an export from the production database and `ROVA_OPEN_DATA_URL` in production. GitHub owner decided: `TirthC27` |

## 8. Infrastructure status

| Item | Status |
|---|---|
| Refresh scheduler | **Validated in the sandbox** (`scheduler_validation.json`): lock, retries, recovery after interruption, `nothing_due`, JSON logs |
| Production scheduling | **Not operational.** No host runs `venue_refresh.sh`; no systemd timer, cron job or EventBridge schedule is enabled |
| Plan A (credits) | EventBridge Scheduler → temporary EC2 (`m7g.large` default) → `venue_refresh.sh` → terminate. Templates in `deploy/aws/`, NOT DEPLOYED. Applies only if AWS Activate credits are approved and the founder activates it |
| Plan B (minimum cost) | Existing production worker host (once B-07 picks it), an authorized developer machine, or a temporary low-cost VM, with `deploy/venue-refresh/` units. GitHub Actions is unsuitable (14 GB runner disk vs about 18 GB needed) |
| Region and storage | Founder preference: `ap-south-1` (Mumbai) and Cloudflare R2 (subject to compatibility, cost and security validation on a real bucket). Recorded, not provisioned. **No production database backups on R2** until the privacy (DPDP) and storage-location requirements are reviewed (founder 2026-12-25) |
| Credits | **Not assumed.** AWS Activate is not applied for or not confirmed; no AWS account exists in the records |
| Importer packaging | The API image (`backend/Dockerfile`) contains neither `scripts/` nor the `ingest` group; the refresh runs from a backend checkout with `uv sync --group ingest` |

## 9. Open items: founder approval or external legal review only

1. **ROVA-OpenData publication:** final approval of OPEN_DATA_EXPORT_PREVIEW.md and the **official public contact
   e-mail** for its README (owner `TirthC27` decided; the repository is created only after approval).
2. **Legal review (external):** a lawyer's sign-off on the ODbL questions in OSM_LICENSING.md § 7. Until then ROVA
   must not describe its OpenStreetMap use as legally compliant.
3. **Hosting plan and host (B-07, B-32):** AWS Activate outcome, then Plan A or Plan B, the production API/database
   host in `ap-south-1` (preferred) and its spend limit, and the refresh host. No paid infrastructure until approved.
4. **Cloudflare R2:** account, subscription checkout (payment method), private bucket and tokens, acceptance run
   (R2_STORAGE_EVALUATION.md § 10).
5. **Database backups off-host (privacy/legal):** whether production backups may ever be stored on R2 or S3 needs
   the DPDP and storage-location review; not allowed until then.
6. **Live catalogue load:** when the live database may receive the venue catalogue, and by which path (A: re-import,
   new ids; B: restore, development ids).
7. **Contact addresses for the app (B-06):** `ROVA_SUPPORT_EMAIL` / `ROVA_TRAVEL_AGENCY_CONTACT_EMAIL`.

Decided on 2026-12-25: GitHub owner `TirthC27`; onboarding copy "Discover hidden gems." (A-COPY-02); both AWS
strategies maintained, credits not assumed; R2 preferred subject to validation; no database backups on R2 for now.

## 9a. Security finding during closure

The first CI run that got past the tests (`5faf7bf`, run 51817984429) failed the dependency audit: Pillow 13.0.0 has
CVE-2026-137940 (GHSA-rr9w-vmjp-9cg9, medium; `ImageMath` divide/modulo crash on crafted mode-I images, e.g. from
TIFF). No patched Pillow release exists (13.0.0 is the latest, checked 2026-12-25). ROVA never calls `ImageMath`.
Fix in `f30aacb`: Pillow now runs only the accepted decoders (`Image.open(..., formats=[...])`: JPEG/PNG/WebP for
uploads, JPEG for photo books), so TIFF is never parsed; tests `backend/tests/test_image_decoders.py` (7). The audit
ignores only this ID, with the justification and removal condition in `docs/backend/SECURITY_EXCEPTIONS.md` and the
workflow. CI: backend 51818912126 and 51818905614 succeeded (lint, contract, migrations, 280 tests, audit "No known
vulnerabilities found, 1 ignored"); docker-timezones 51817980033 succeeded on `5faf7bf`.

Re-verification (§ 11): still no fix upstream (PyPI latest 13.0.0; advisory range `<= 13.0.0`, no patched version,
not withdrawn). One gap was found and fixed: the upload pixel decode re-opened the bytes **without** `formats=`
after the restricted probe, so a polyglot file could have reached another decoder. It now uses only the probed
format. The exception stays, with explicit removal and re-assessment conditions in SECURITY_EXCEPTIONS.md.

## 10. Known limitations

**Data**

* `heritage=2` (v4/v5): unreviewed plain NRHP buildings stay excluded even where some are museums; 10 verified ones
  were restored by a curated list (HERITAGE2_AUDIT.md). The 16 known residual errors are excluded. `heritage=1`
  admits a few whole towns (not audited). Up to 4 point venues may gain a Type B boundary on the next refresh.
* Locality stays low where OSM has few containing areas: India 36.5 %, Malaysia 32.1 %, Great Britain 53.3 %.
* 72 Australian remote-island venues have no timezone, by design (TIMEZONE_EXCEPTIONS.md). About 1,500 border
  venues carry a neighbouring country's zone.
* Boundaries depend on OSM mapping; peaks, viewpoints, passes and waterfalls are almost always points. No boundary
  is a verified geofence.
* Rejection counts were not recorded for the US and France (runs resumed from filter checkpoints).
* Two destinations keep a stale second primary OSM ref row (Tannenberghütte DE, Prozone IN); each OSM object still
  maps to one destination.
* Wikidata cross-linking produced 0 real links in development (no Wikidata destinations there); covered by tests
  only.

**Technical**

* The development database holds about 1.73 GB of dead space (source 4,790.5 MB vs restored 3,056 MB). Storage
  projections from the current 3,181 bytes/venue are therefore pessimistic.
* The measured restore ran at head 0009, before migration 0010. A restore into a new database now runs 0010 as
  part of `alembic upgrade head`.
* Path A (full re-import into an empty database) was not re-measured after Sprint 1.
* During refreshes on a shared host, single nearby queries reached 2.9 s (Canada); P95 stayed below 200 ms.
* `docker-timezones` has no schedule and the base image tag floats; a stale tz database is caught only when the
  workflow runs.
* The timezone loader parses the GeoJSON in one piece (about 1.5 GB RAM).
* R2 behaviour on a real bucket (Range, expiry, latency from India) is not measured.
* `ruff format --check` fails on 4 pre-existing files (left unchanged).
* The live-marker test was not run.
* Android: no device or emulator checks; `subcategory`, `venue` and the boundary response are not mapped to the
  domain (no screen uses them).
* The venue runs still record rules version 3; the scheduler treats every extract as due for version 5 on its next
  run (HERITAGE2_AUDIT.md, "Effect on refreshes").

**Not done (out of scope or awaiting decisions)**

* No deployment, no production database, no live data load, no publication of ROVA-OpenData.
* No paid service, account or credit was created or used.

## 11. Final technical corrections (2026-12-25)

| # | Request | Done | Evidence |
|---|---|---|---|
| 1 | Source attribution on the Quiet Nearby API | `GET /quiet-nearby` returns top-level `attributions` (origin venue and alternatives, OpenStreetMap once, empty when there is neither), computed with the same `attributions_for` as the discovery lists. Contract **0.7.0** (additive: one property). `Attribution` moved to `app/core/schemas.py` to avoid a discovery ↔ crowds import cycle, with its published component name unchanged | `test_quiet_nearby_carries_attributions`, `test_quiet_nearby_lists_each_source_once`; contract diff = version + 1 property; `export_openapi.py --check` / `gen_api_docs.py --check` up to date, SHA-256 `5746842f02369be199a5dab9004163f526600ff83e1c387a1a1abddcbed05429` |
| 2 | OSM attribution on the Android Hidden Gems screen | `VenueDataCredit` below the action row, fed by the page `attributions` (merged over pages, cleared on lock or error); static "Venue data © OpenStreetMap contributors" line when empty. Quiet Nearby now shows the server sources too (explore feed + quiet-nearby), with the static line as fallback | `HiddenGemsViewModelTest.pageAttributionsFeedTheVenueCreditAndAreClearedWhenLocked`, `QuietNearbyViewModelTest` ("venue credit combines …"), `VenuesAndAttributionsTest.quietNearbyAttributionsAreMappedAndOptional` |
| 3 | `heritage=2` audit, US and France | Tags of 8,322 OSM objects read with 27 OSM API calls (no extract download, no re-import), including the merged refs of every compatible venue. Rules **v4**: 18 exclusion entries (settlements, historic districts, residential/farm land use, roads, demolished objects, clubs, care homes, hospitals, tourist offices, plain NRHP buildings), with the new `"!*"` (key absent) value in `unless`. Applied to the development database: **181 deactivated, 2 reclassified**, 2 left for the next refresh. Effect measured on all 14 countries (AU, CA, DE, IT, MY, PH, SG unchanged) | HERITAGE2_AUDIT.md, `heritage2_correction.json`; 28 new classification test cases; coverage report and ROVA-OpenData export regenerated (validator ok) |
| 4 | Pillow mitigation | Upstream re-checked (no fix). Audit: 1 known vulnerability without the ignore, "No known vulnerabilities found, 1 ignored" with it. Gap fixed: pixel decode restricted to the probed format. Removal and re-assessment conditions documented | SECURITY_EXCEPTIONS.md; `test_every_decode_is_restricted_to_accepted_formats`; workflow comment updated |
| 5 | Contract validation and affected tests | Backend full suite 311 passed, 0 failed, 2 deselected; ruff clean; contract and API docs up to date. Android `verifyContractPin` (0.7.0) and 7 affected modules: 181 tests, 0 failures; both app variants build | § 4.1, § 4.2 |
| 6 | Onboarding copy | Kept "Discover hidden gems."; A-COPY-02 resolved (BLOCKERS.md, onboarding spec, string comment). No text change | — |

Not repeated, with the reason: full country re-imports (v4 changes only rows that the `heritage=2` rule matches
today, all classified directly); the query benchmark (181 venues, 0.015 %); the full Android suite and screenshot
goldens (no shared component changed; Hidden Gems and Quiet Nearby have no goldens); the Docker timezone
workflow (no image or timezone change); the restore test (no schema change).

Infrastructure and licensing decisions recorded: both AWS strategies stay maintained under the cost policy; Activate
approval is not assumed; no paid production infrastructure without authorization; R2 preferred subject to
compatibility, cost and security validation; no production database backups on R2 until the privacy and
storage-location review (INFRASTRUCTURE_COST_POLICY.md § 11–12, R2_STORAGE_EVALUATION.md § 10); ROVA-OpenData
ready and waiting for final approval and the contact e-mail; formal legal sign-off outstanding.

## 12. Last corrections (rules v5, Hidden Gems photo credits, export clean-up)

| # | Request | Done | Evidence |
|---|---|---|---|
| 1 | Hidden Gems photo credits | A gem photo is shown only with its credit (same rule as Quiet Nearby and the destination page); the front card has the destination page's info button on the photo, opening attribution and licence. No other layout or copy change | `HiddenGemsPhotoCreditTest` (4), `HiddenGemsViewModelTest` (15): 19 passed; `verifyExcludedFeatures` PASS |
| 2 | Old OpenData export | The v5 export (19:46 UTC) was validated (ok, counts equal to the database) and reproduced (FR, GB, SG byte-identical). Every file of the v3, v4 and v5 exports matched its manifest and `SHA256SUMS` (0 mismatches). The v3 and v4 export directories (928 MB each) were deleted; their `manifest.json` and `SHA256SUMS` are kept | `open_data_history/` (README, 3 manifests, 3 checksum files); OPEN_DATA_EXPORT_PREVIEW.md |
| 3 | House museums | 25 removed sites checked against official operator sources. **10 restored** (verified public, not represented by another venue); 10 already represented by a separate museum or historic-site venue; 5 not restored (private, no tours, unverified or weak evidence). General plain-NRHP exclusion unchanged | HERITAGE2_AUDIT.md "Curated review"; `heritage2_correction.json` `v5` |
| 4 | Ambiguous venues | The 16 road segments and occupant-named buildings are excluded (`curated_unsuitable`) and inactive | Same |
| 5 | Two pending corrections | Applied directly with 3 small OSM API reads: Malouinière de la Chipaudière (`castle`/`manor`, mapped 458 m²), Houblon's Almshouses (`monument`, point) | Same |

Impact check: v4 vs v5 on all 8,322 fetched OSM objects changes exactly those 26 objects. Active venues
1,199,222 → **1,199,216**. Tests run: the 6 venue test files (171 passed) and the affected Android module; backend CI on `d491470`
ran the full suite: 318 passed, 2 deselected (51839590624, 51839594810). Not repeated: country re-imports, the query benchmark,
other Android modules, the Docker timezone workflow.

## 13. Final Sprint 1 closure status

| Area | Status |
|---|---|
| Venue catalogue | **Closed (development).** 14 countries, 1,199,216 active venues, rules v5 result in the database; production catalogue not loaded |
| API contract | **Closed.** 0.7.0 (additive), Android pinned |
| Android | **Closed (unit level).** Venue and photo credits on every venue list; no device or emulator run |
| Tests and CI | **Green.** Backend CI on `d491470`: 318 passed, 2 deselected, audit clean apart from the documented exception (§ 4.3) |
| Licensing (B-31) | **Technical part closed.** Publication and legal review open (§ 9 items 1–2) |
| Infrastructure (B-07, B-32) | **Open, awaiting founder decisions** (§ 9 items 3–5). Production is not operational; $0 spent |
| Sprint 1 development | **Stopped.** Sprint 2 has not started |

