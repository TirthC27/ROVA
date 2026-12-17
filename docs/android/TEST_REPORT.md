# Android test report

Owner: Kiro Local. This report records only tests that were actually run, with the date, command and result. Planned tests are not listed as passed.

Legend: **PASS**, **FAIL**, **NOT RUN** (with reason).

## 2026-12-17: Task 1 and 2 scaffold

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 assembleDebug` | Compiles all 36 modules (app, 15 core, 20 feature) and packages the debug APK | PASS (cold build about 7 min) |
| `./scripts/gw.ps1 :core:navigation:testDebugUnitTest` | `DeepLinksTest`: allowlisted links are accepted, and malformed or foreign links are rejected | PASS |
| `./scripts/gw.ps1 verifyExcludedFeatures` | Targeted excluded-feature and brand spelling check | PASS (`OK: no excluded features or brand misspellings found.`) |
| `./scripts/gw.ps1 help` with a temporary `:feature:support → :feature:wishlist` dependency | Architecture rule | PASS. The build failed as expected with "Module graph rule violated", and the change was reverted. |

## 2026-12-17: Canonical contract pin and demo/live flavours

| Command | Scope | Result |
|---|---|---|
| `Get-FileHash contracts/openapi.yaml` versus `contracts/openapi.sha256` | Canonical contract 0.2.0 integrity | PASS (`dbd8af62…f640` matches) |
| `./scripts/gw.ps1 :app:assembleDemoDebug` | Demo flavour builds with the `:core:demo` module | PASS |
| `./scripts/gw.ps1 :app:assembleDemoDebug :app:assembleLiveDebug` (single invocation) | Both variants | FAIL (D8 `OutOfMemoryError` at `-Xmx2560m`). Fixed by building one variant per run and raising the heap to 3 GB. |
| `./scripts/gw.ps1 :app:assembleLiveDebug verifyExcludedFeatures` | Live flavour plus targeted exclusion check against the canonical contract paths | PASS |
| `./scripts/verify-no-demo.ps1` | No demo variants for staging/release. `:core:demo` absent from liveDebug, liveStaging and liveRelease classpaths. `app-live-debug.apk` scanned. | PASS |

## 2026-12-17: Lane C-contract (typed client for canonical contract 0.2.0)

Branch `android/lane-c-contract`, worktree `C:\Users\chuda\rova-lanes\lane-c-contract`. Every command was run from `android/`. Only `:core:model`, `:core:data` and `:core:network` tasks were built (RAM limit; no app or whole-project build).

| Command | Scope | Result |
|---|---|---|
| `./scripts/gw.ps1 :core:network:verifyContractPin :core:network:compileDebugKotlin` | Pin check plus first compile of the rewritten client | Pin **PASS** (`Contract pin OK.`, sha256 `dbd8af62…f640`, version 0.2.0). Compile **FAIL**: KSP could not resolve `AuthService`, because `/api/v1/**` inside the `Services.kt` header comment opened a nested Kotlin comment. Fixed |
| `./scripts/gw.ps1 :core:network:compileDebugKotlin` | Recompile | **FAIL**: smart cast in `EngagementMappers.kt`. Fixed, then **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest` | All `:core:network` JVM tests (see the list below) | **PASS**: 48 tests, 0 failures |
| Same test task with 4 deliberate mismatches (a renamed DTO property, a nullability change, a wrong enum value, a removed Retrofit method), then `--tests "*ContractConformanceTest"` | Conformance test sensitivity | **FAIL as expected**. It reported exactly the 4 problems, including `GET /api/v1/entitlements/keys (getEntitlementKeys)` as missing. The files were restored from copies |
| `./scripts/gw.ps1 :core:network:verifyContractPin` with the pinned sha256 temporarily changed to `00000000…` | Pin check fails on a hash mismatch | **FAIL as expected** (`Pinned sha256 '00000000…' does not match computed 'dbd8af62…'`). `CONTRACT_PIN` restored, `git status` clean for it |
| `./scripts/gw.ps1 :core:data:compileDebugKotlin :core:network:testDebugUnitTest` | Repository interfaces compile; tests | **PASS** |
| `./scripts/gw.ps1 :core:model:compileDebugKotlin :core:data:compileDebugKotlin :core:network:verifyContractPin :core:network:testDebugUnitTest` | Final targeted build | **PASS** |
| `./scripts/gw.ps1 :core:network:testDebugUnitTest --rerun` | Final forced test run | **PASS**: 48 tests, 0 failures, 0 skipped |

`:core:network` test classes (48 tests):

| Class | Tests | Covers |
|---|---|---|
| `contract.ContractConformanceTest` | 4 | Pinned YAML is 0.2.0. Every Retrofit method's verb, path, path/query/header parameters, operationId, `@Idempotent` and client choice exist in the contract. All 65 app-facing operations have a method. Every request/response DTO and every reachable schema (including error bodies) match on property names, required vs default, nullability, types, `$ref`s and enum values |
| `contract.ResponseDecodingTest` | 5 | Contract examples (0.2.0 has none: "decoded 0 response example(s)"). FULL and MINIMAL generated instances of all 54 JSON responses decode (108) and map through the production mappers; the one MINIMAL manifest without a `tiles` asset is refused explicitly. Request DTO round trips. Unknown enum values. Unknown properties |
| `call.ErrorMappingTest` | 8 | Every code in the API_ROUTES.md error catalogue → `RovaError`: 62 status/code pairs, including 429 and four sample `<dependency>_not_configured` codes; `Retry-After`; `field_errors`; FastAPI `detail`; request-id header fallback and client `X-Request-ID`; offline; undecodable body |
| `auth.AuthRefreshTest` | 6 | 401 → refresh → retry; 8 concurrent 401s → exactly 1 refresh; failed refresh → revoked; `session_revoked` → no refresh; rejected retry → revoked; signed-out 401 not retried |
| `http.HeadersAndEnvironmentTest` | 8 | Idempotency-Key and X-Request-ID stable across the auth retry; explicit key kept; distinct keys per call; no key on non-idempotent operations; User-Agent; environment interceptor sees `Authorization`, Idempotency-Key, X-Request-ID and User-Agent and is the last interceptor; DEMO-style 401 refreshed; base client carries no bearer token |
| `call.BaseUrlAndPaginationTest` | 6 | No base URL → `NotConfigured("api")` with 0 requests; host-root and DEMO URL rules; contract paths and enum path/query values; cursor pagination, opaque cursors, freshness, repeated cursor, failure stop |
| `mapper.MapperSemanticsTest` | 8 | Missing crowd → unavailable, never low; no invented percentages; visitors only for observed; requested-but-missing conditions; unverified alternatives; tier-only entitlements and redacted proof; wishlist tombstones; PATCH omission and explicit nulls; location rounding and `bbox` order |
| `http.RedactingLoggerAndEnumTest` | 3 | The debug log never contains tokens, coordinates or emails; signed download tokens are redacted; unknown enum values decode to `UNKNOWN` and are never sent |

Not run in this lane: app-level Hilt graph validation (`AuthTokenSource` is bound by `:core:session`, Task 11), whole-project and app builds (instruction: RAM), and any call to a real backend (A-API-02).

## Not yet run

| Suite | Reason |
|---|---|
| Instrumented tests on `Medium_Phone_API_36.0` | No instrumented tests exist yet. The emulator has not been started. |
| Contract tests against a running backend or the demo backend | The JVM conformance and MockWebServer tests pass (Lane C-contract, above). No request has reached a real or demo backend yet. |
| Integration tests against a backend | No staging API is available (A-API-02). |
