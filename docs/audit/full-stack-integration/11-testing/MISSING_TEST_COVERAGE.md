# Missing test coverage (Agent T)

Snapshot `21b66d1`. "In repository" is what exists in the source tree, counted or read, not necessarily run. "Ran in audit" cites records in `TEST_RESULTS.json`. No coverage-percentage tool was run.

Test inventory: about 370 backend test functions under `backend/tests/` (545 selected test cases); 792 Android `@Test` annotations under `src/test`, 4 under `src/testDebug` (screenshots) and 13 instrumented ones (`app` 7, `core:maps` 1, `core:security` 5).

## 1. Test types (specification §21)

| Type | In repository | Ran in audit | Gap |
|---|---|---|---|
| Backend unit | `tests/besttime/`, classification, decoders | TEST-1000 | None found for running them; defect gaps are listed in §3 |
| Backend integration | PostGIS-backed API tests (`tests/test_*.py`) | TEST-1000 | Page 2 of wishlist, my footprints, notifications and creator referrals (FINDING-1000); reads after a destination is deactivated (FINDING-1500) |
| Android unit | `core:*` and every `feature:*` module | Only the 59 `core:network` tests (TEST-2500). Rest BLOCKED (TEST-500) | Result of the other suites is unknown |
| Android instrumentation | Screenshot captures and interaction tests in `app`, offline map render, Keystore token store | None (TEST-503 BLOCKED) | No journey test (sign-in to Explore to destination to save) exists |
| API contract | `test_contract.py`, `export_openapi.py --check`; Android `ContractConformanceTest` | TEST-1004, 2500, 2505 | No test feeds real backend responses to the Android DTOs, or replays Android requests into the backend. See `CONTRACT_TEST_PLAN.md` |
| DTO serialization | `ResponseDecodingTest`, `MapperSemanticsTest`, `CrowdDisplayStateTest` | TEST-2500, 2503 (audit harness) | Contract examples only; no captured backend payloads in the repository |
| Repository (Android data layer) | `core:data` (111 annotations) | BLOCKED | No conclusion on whether they pass |
| DB migration | CI upgrade/downgrade/`alembic check`; Room `RovaCacheMigrationTest` | TEST-1500 to 1503, 1516, 1524 | Downgrade with data fails (FINDING-1514) and CI only downgrades an empty database. Room test BLOCKED |
| DB persistence | Backend integration tests; Room DAO tests | TEST-1000, 1505 to 1511 | No test for personal data left after account deletion (FINDING-1509) or counters after deletion (FINDING-1510). Room tests BLOCKED |
| Auth | `test_auth.py`; `AuthRefreshTest`, `TinkTokenStoreTest`, Keystore instrumented test | TEST-1000, 2500, 3507, 4500 to 4506, 4510 | Suspended sign-in (FINDING-4507), refresh failing with 429/5xx (FINDING-4502), retried account deletion (FINDING-4504) |
| Location | `test_location_authorization.py`, `test_presence*.py`, geofence tests; `core:location` | TEST-1000, 3001 | Approximate-only, services off and fix timeout on a device (FINDING-4508, 4509); Android tests BLOCKED |
| Cache expiration | `RoomCacheStoreTest`, `DiscoveryRepositoriesTest`, backend crowd staleness | TEST-1000, 2507, 4008 | No test that a value expiring while a screen stays open leaves the screen (FINDING-514) |
| External provider failure | `tests/besttime/` (timeouts, cooldowns, fake client) | TEST-1000, 4004, 4513, 4514 | Real provider behaviour NOT EXECUTED (TEST-4518) |
| End to end | `scripts/smoke_demo_http.sh` (HTTP only, not in CI) | TEST-3500 to 3515 (server, partly with the Android network layer), TEST-5002 (BLOCKED on maps) | No test drives the app UI against a backend |
| Navigation | `DeepLinksTest`, `StartGateTest`; one instrumented dialog route | None (BLOCKED) | No test of the bottom bar or the app navigation graph: tab state, back stack after session loss |
| Performance benchmarks | `tests/test_perf.py` (deselected by default, not in CI) | TEST-4000, 4012 | No Android macrobenchmark module or baseline profile |

## 2. Representative cases (specification §21)

| Case | Evidence that it is exercised | Gap |
|---|---|---|
| Valid complete response | TEST-2503 (95 backend responses decoded and mapped); `everyContractExampleDecodes` | Audit harness only for real payloads |
| Valid partial response | `responsesWithoutTheNewFieldsStillDecode`; TEST-2503 `no_data`, `typical_only` fixtures | |
| Missing optional field | Same as above | |
| Missing required field | Android `undecodableSuccessBodyIsUnknownNotACrash`; backend 422 (TEST-4511) | One Android case only; no per-screen state test |
| Explicit null | `patchRequestsOmitUnsetFieldsAndSendExplicitNulls`; nulls in TEST-2503 payloads | |
| Empty collection | TEST-3000, 3002, 3500 (server); `SearchViewModelTest` empty state | Android empty states per screen not run (TEST-3009) |
| Unknown enum | `unknownEnumValuesDecodeSafely`, `unknownEnumValuesDecodeToUnknownAndAreNeverSent` (TEST-2500) | |
| Empty database | TEST-3000, 3500 | No repository test found that asserts every discovery response on an empty catalogue |
| Expired information | TEST-2507 (9 crowd states), 3503 | On-screen expiry not tested (FINDING-514) |
| Large collection | TEST-4012 (50,000 destinations), 4000 (20 and 200), 3511 (101 saves, FAIL) | No Android long-list or memory test |
| Duplicate IDs | `load more follows the cursor and appends without duplicates` (Local Awareness; BLOCKED, TEST-500). Search, footprints and notifications view models also drop already-loaded IDs when appending (read in source) | No test found that feeds a repeated ID to Search, footprints or notifications, although the server can repeat search rows (FINDING-1012) and these lists use IDs as Compose keys |
| Unsupported location | TEST-3006 (outside catalogue countries), 3001 (no location) | |
| No alternatives | `quiet_nearby_no_candidates.json` (TEST-2503); `QuietNearbyViewModelTest` | |
| Missing imagery | TEST-3002; `HiddenGemsPhotoCreditTest` | No screenshot test of photo-less destination screens was run |
| Expired authentication | TEST-3507, 3508 (refresh once), 4500, 4501; `AuthRefreshTest` | |
| Offline | TEST-3509; `exploreOfflineWithoutCacheIsOffline` (BLOCKED) | Device airplane-mode behaviour |
| Failed refresh | `failedRefreshRevokesTheSession` (TEST-2500) covers a rejected refresh | A temporary refresh failure (429, 5xx, network) is untested (FINDING-4502) |

## 3. Tests to add first

These follow from reproduced defects. Each finding's `regressionTests` field has the full list.

1. Cursor round trip past page 1 for every paginated operation (FINDING-1000).
2. Reads of footprints and saved lists after a destination is deactivated (FINDING-1001, 1500).
3. Photo access after unshare, delete and consent revocation (FINDING-1008, 1501).
4. Quiet Nearby: no duplicate places, distance measured from the user, comparable crowd bases only (FINDING-1004, 3500, 3501).
5. Android: temporary refresh failure keeps the session and cached content (FINDING-4502).
6. Retried footprint, tip and account-deletion requests after a lost response (FINDING-4504, 4505).
7. Compose UI or screenshot tests for crowd labels and expiry (FINDING-514).

## 4. Not covered by this audit

- Alias handling for numbered place names (TEST-4011, no finding filed).
- Behaviour on the real venue catalogue.
- Multi-process API behaviour with Redis (rate limits and budgets).
- Security testing of any deployed service: none is deployed, and none was attempted.
