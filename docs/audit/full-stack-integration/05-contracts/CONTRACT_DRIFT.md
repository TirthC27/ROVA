# Contract drift (Agent E, Phase 2)

Snapshot `21b66d1`. This compares the documented contracts (0.4.0 or newer) with both implementations, without assuming any one of them is authoritative.

## 1. Documents and implementations compared

| Source | Version stated | What it is |
|---|---|---|
| `contracts/openapi.yaml` + `contracts/openapi.sha256` | 0.11.0, `1c0c4f33…a668aa` | Generated from the backend by `backend/scripts/export_openapi.py`; file header: "Do not edit by hand" |
| Backend implementation (`app.openapi()`, `backend/app/main.py:33` `CONTRACT_VERSION`) | 0.11.0 | What the server serves |
| `android/contract/CONTRACT_PIN` | 0.11.0, `1c0c4f33…a668aa`, "frozen 2026-12-27" | Pin enforced by `verifyContractPin` and read by the conformance tests |
| Android DTOs and Retrofit (`android/core/network`) | Code comments say "0.2.0" to "0.10.0" per field | What the app sends and accepts |
| `docs/backend/API_ROUTES.md` | 0.11.0 | Generated route table (`scripts/gen_api_docs.py --check` passed, Agent B TEST-1005) |
| `docs/INTEGRATION_MATRIX.md` | 0.11.0 | Integration status table |
| `docs/android/CONTRACT_COORDINATION.md` | **0.7.0**, SHA `1bbf1742…` | Android coordination notes |
| `docs/android/API_CONSUMPTION.md` | **0.7.0**, SHA `5746842f…`, "75 operations" | Android endpoint catalogue |
| `[not in snapshot: origin/android/initial]` | 0.4.0 | Old Android branch |
| `[not in snapshot: origin/fix/sprint4-5-validation-defects]`, `[not in snapshot: origin/backend/p0-connection-lifecycle]` | 0.12.0 | Branch contracts (adds `consent_generation` in three schemas); their CONTRACT_PIN says 0.12.0 |
| `[not in snapshot: origin/backend/perf-batch2]` | 0.13.0 (`a12f1bb1…`) | Adds admin metrics and BestTime hold routes, `HoldResolution`, `consent_generation`, `QuietAlternative.primary_photo`; **its CONTRACT_PIN still says 0.12.0 (`4a1a37e3…`)** |

## 2. Implementation versus documentation (snapshot)

| Comparison | Method | Result |
|---|---|---|
| `contracts/openapi.yaml` vs backend-generated schema | Deep structural compare (TEST-2505) | **0 differences** |
| Pin vs contract file | SHA-256 over LF-normalised bytes (Agent A TEST-504) | Match |
| Android DTOs and Retrofit vs `contracts/openapi.yaml` | Repository `ContractConformanceTest` and `ResponseDecodingTest` on JVM (TEST-2500), plus the TEST-2501 descriptor comparison of 705 field records | 0 structural differences; 78/78 operations; 65 JSON responses decode with full and minimal samples |
| Backend real responses vs Android DTOs | TEST-2503 | 95/95 decoded and mapped |
| Android real requests vs backend validation | TEST-2504 | 0 of 85 rejected by request-schema validation; 81 accepted; 4 refused by business rules, 1 of them a mismatch (CONTRACT-2701) |
| Documented error schemas vs emitted errors | TEST-2502 | 6 operations document `HTTPValidationError` but emit `ErrorResponse`; several emitted codes are undeclared (FINDING-1020, CONTRACT-2707) |
| Documented security vs actual authentication | OpenAPI `security` vs `OptionalUser` routes and anonymous calls (TEST-2502) | 10 optional-sign-in operations are documented as bearer-required (FINDING-2507, CONTRACT-2710) |
| Documented semantics vs behaviour | Descriptions vs TEST-2502/2507 | Crowd: `unavailable` never means quiet (holds); `estimated_visitors` only for observed (holds); typical only when unavailable (holds); `valid_until` rule undocumented (FINDING-2503). Distance on detail is null (FINDING-1029) |
| Android documents vs pin | Text compare | Stale: 0.7.0 with two different hashes; 75 vs 78 operations (FINDING-2505, CONTRACT-2708) |

## 3. Where the documents and both implementations disagree on intent

| Topic | Contract | Backend | Android | Safest resolution |
|---|---|---|---|---|
| Consent `policy_version` | Any string | Accepts any string | Sends `pending-b13` | Product publishes versions; backend publishes a required version per purpose; Android sends it (FINDING-503) |
| Quiet alternative photo | Bare `primary_photo_url` | Drops the attribution | Refuses uncredited photos | Additive `primary_photo: Photo` (FINDING-2500), as done on perf-batch2 |
| Absolute URL origin | Plain string | `api_base_url`, default http://localhost:8000 | Uses as-is; no cleartext | Live-mode validation and deployment documentation (FINDING-2502) |
| Cursor semantics | "Opaque cursor" | Page 2 500 on 4 lists | Follows cursors | Backend fix (FINDING-1000) |

## 4. Branch drift risk (context, not snapshot defects)

- **Unreleased contract versions.** Three unmerged branches carry contracts newer than the Android pin. Merging any of them changes `contracts/openapi.yaml`. `verifyContractPin` would then fail the Android build until the pin is updated. That is the intended guard.
- **Broken pin on perf-batch2.** On `[not in snapshot: origin/backend/perf-batch2]`, `CONTRACT_PIN` (0.12.0, `4a1a37e3…`) does not match that branch's own `contracts/openapi.sha256` (0.13.0, `a12f1bb1…`). The Android build on that branch would fail the pin check unless it was updated after `a3d7320`. This was not built or verified.
- **Additive changes only.** Every branch change seen is additive: new optional fields and new admin routes. No field was removed or renamed in the hunks inspected, so older apps would keep working because of `ignoreUnknownKeys`. Nothing checks this at runtime (FINDING-2506).
