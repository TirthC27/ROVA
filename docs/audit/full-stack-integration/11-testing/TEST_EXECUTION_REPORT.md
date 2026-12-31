# Test execution report (Agent T)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. All records are in `TEST_RESULTS.json` (this folder), consolidated from `.agents/tasks/rova-full-stack-audit/tests/*.json` with IDs unchanged and the owning agent added.

## 1. Totals

| Records | Executed (PASS + FAIL) | PASS | FAIL | BLOCKED | NOT EXECUTED | NOT APPLICABLE |
|---|---|---|---|---|---|---|
| 135 | 113 | 73 | 40 | 16 | 6 | 0 |

A record is not a test case. One record can cover a whole suite (TEST-1000 covers 545 selected backend tests; TEST-2500 covers 59 Android tests) or one probe. BLOCKED and NOT EXECUTED records are not passes.

| Agent | Scope | Records | Executed | PASS | FAIL | BLOCKED | NOT EXECUTED |
|---|---|---|---|---|---|---|---|
| P0 | preflight | 2 | 2 | 2 | 0 | 0 | 0 |
| A | Android consumer | 5 | 1 | 1 | 0 | 3 | 1 |
| B | backend | 28 | 25 | 11 | 14 | 2 | 1 |
| C | database | 24 | 22 | 10 | 12 | 1 | 1 |
| D | features and journeys | 0 | 0 | 0 | 0 | 0 | 0 |
| E | contracts | 10 | 9 | 7 | 2 | 1 | 0 |
| F | data readiness | 10 | 8 | 8 | 0 | 2 | 0 |
| G | end-to-end and crowd | 17 | 16 | 11 | 5 | 1 | 0 |
| H | performance and cost | 17 | 13 | 12 | 1 | 3 | 1 |
| I | auth, privacy, reliability | 19 | 16 | 10 | 6 | 1 | 2 |
| T | testing consolidation | 3 | 1 | 1 | 0 | 2 | 0 |

## 2. What PASS and FAIL mean here

- **Existing repository suites and checks:** every one that ran passed. No test that ships with the repository failed.
- **FAIL:** all 40 are audit probes written for this audit. Each asserts the behaviour a user or operator would expect, so a failure reproduces a defect or an unconfirmed lead (section 4).
- **PASS on an audit probe** means the system behaved as the code reading predicted. Some PASS records document weak behaviour, for example TEST-3500 passes while the app is empty, and TEST-1024 passes because an anonymous request does reach the (fake) provider.

## 3. Existing suites and repository checks

| Test | Suite or check | Result |
|---|---|---|
| TEST-1000 | Backend pytest (PostGIS) | 540 passed, 5 skipped (catalogue), 2 deselected (`perf`, `live`), 0 failed |
| TEST-4012 | Backend `-m perf` benchmark, 50,000 synthetic destinations | 1 passed (sandbox timings, not production figures) |
| TEST-1003 | `ruff check` | PASS |
| TEST-1004 | `export_openapi.py --check` | PASS |
| TEST-1005 | `gen_api_docs.py --check` | PASS |
| TEST-1501, TEST-1502 | `alembic check`; downgrade base then upgrade head on an empty database | PASS |
| TEST-2500 | Android `:core:network` unit tests, compiled on a plain JVM (not the Gradle/AGP task) | 59 passed, 0 failed |
| TEST-504 | Pinned contract hash, checked by hand (not the Gradle task) | PASS |
| TEST-5000 | CI dependency audit (`pip-audit`), 92 packages | No known vulnerabilities; 1 ignored (CVE-2026-137940, documented exception). Run by T |
| TEST-5002 | `scripts/smoke_demo_http.sh` against a demo server. Run by T | **BLOCKED**: 9 of 10 checks ok; the map download check had no map package (`pmtiles` not installed), so the script exited 1 |

Not run:

| Suite | Status | Why |
|---|---|---|
| Android unit, Roborazzi, lint, Gradle guard tasks, APK builds | BLOCKED / NOT EXECUTED (TEST-500 to 502) | No Android SDK; only a person may accept its licence |
| Android instrumented tests | BLOCKED (TEST-503) | No SDK, emulator or device |
| Catalogue validation tests | BLOCKED (TEST-1001, TEST-1522, TEST-3008) | The catalogue dump is in a private repository |
| `-m live` tests | NOT EXECUTED (part of TEST-1002) | Calls real external services |
| `docker-timezones` workflow | BLOCKED (TEST-5001) | No Docker |

TEST-1002 records the `perf` and `live` tests as not executed by Agent B. TEST-4012 ran the `perf` test later; the `live` tests were never run.

## 4. Failed records and the findings they support

| Tests | Finding |
|---|---|
| TEST-1010, 1011, 1012, 1013, 2506, 3511 | FINDING-1000 (page 2 returns HTTP 500) |
| TEST-1015 | FINDING-1001, FINDING-1028 |
| TEST-1016 | FINDING-1004 |
| TEST-1017 | FINDING-1013 |
| TEST-1018 | FINDING-1012 |
| TEST-1019, 1022 | FINDING-1014 |
| TEST-1020 | FINDING-1009 |
| TEST-1023 | FINDING-1007 |
| TEST-1025 | FINDING-1005 |
| TEST-1027 | FINDING-1008 |
| TEST-1506 | FINDING-1511 |
| TEST-1507 | FINDING-1500, FINDING-1508 |
| TEST-1508 | FINDING-1501 |
| TEST-1510 | FINDING-1509 |
| TEST-1511 | FINDING-1510 |
| TEST-1513 | FINDING-1506 |
| TEST-1514 | FINDING-1507, FINDING-3000 |
| TEST-1515 | FINDING-1515 |
| TEST-1516, 1524 | FINDING-1514 |
| TEST-1517 | FINDING-1516 |
| TEST-1518 | FINDING-1517 |
| TEST-2504 | FINDING-2501 |
| TEST-3502, 3512 | FINDING-3500, FINDING-3501; TEST-3502 also FINDING-1004 |
| TEST-3513 | FINDING-3502 |
| TEST-3514 | FINDING-1012, FINDING-528 |
| TEST-4502 | FINDING-4507 |
| TEST-4507 | FINDING-4505 |
| TEST-4508 | FINDING-4513 |
| TEST-4509 | FINDING-4506 |
| TEST-4510 | FINDING-4502, FINDING-4503 |
| TEST-4512 | FINDING-4506, FINDING-4511 |
| **TEST-4011** | **No finding.** Agent H saw the shared-venue rule treat "Bastion 1" and "Bastion 2", 33 m apart, as one place, and passed it to Agent G, which ran in parallel. Neither G's nor H's findings file it. Open lead for the independent review |

## 5. Blocked and not executed records

| Test | Status | What was not done |
|---|---|---|
| TEST-500, 501, 503 | BLOCKED | Android unit tests, debug APKs, instrumented tests |
| TEST-502 | NOT EXECUTED | Android lint, excluded-feature guard, contract pin task |
| TEST-1001, 1522, 3008 | BLOCKED | Restored venue catalogue |
| TEST-1002 | NOT EXECUTED | `perf` (run later as TEST-4012) and `live` tests |
| TEST-1030 | BLOCKED | Real Google, Play, Pub/Sub, FCM, BestTime, S3/R2; Redis |
| TEST-1523 | NOT EXECUTED | Any shared or production database |
| TEST-2509, 3009, 3516, 4516 | BLOCKED | Android rendering of contract fields, empty states, journeys and failure handling |
| TEST-4013, 4014, 4015 | BLOCKED | Device timing, Android request counts, image payload sizes |
| TEST-4016, 4518 | NOT EXECUTED | Real BestTime latency, cost and failure behaviour |
| TEST-4517 | NOT EXECUTED | Real Google sign-in, Play billing, FCM, S3 failures |
| TEST-5001 | BLOCKED | Production image and timezone workflow |
| TEST-5002 | BLOCKED | Map download check of the demo smoke test |

## 6. Environment and safety

- Backend runs went through `.agents/tasks/rova-full-stack-audit/tools/audit_run.sh`: an export of the audited commit, an empty environment, and BestTime disabled with empty keys. Exceptions that ran no backend code against a provider: Android JVM harnesses (E, G) and the dependency audit (TEST-5000), which queried the free PyPI advisory service.
- Databases were disposable `rova_audit_<agent>` PostGIS databases with synthetic or repository demo data. No shared or production database was contacted.
- No paid provider was called.
- Several agents reported fixing mistakes in their own probe code and running them again (F, G, H, I). Their records hold the final run.
- Probe sources are under `.agents/tasks/rova-full-stack-audit/harness/`, logs under `.agents/tasks/rova-full-stack-audit/<letter>/`.

## 7. Limits

No Android code ran on a device or emulator, and only `:core:model`, `:core:common` and `:core:network` were compiled. There is no evidence about rendering, navigation, frame timing, memory or process recreation. See `ANDROID_LOCAL_TEST_HANDOFF.md`.
