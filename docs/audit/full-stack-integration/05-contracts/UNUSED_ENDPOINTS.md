# Unused endpoints (Agent E, Phase 2)

Snapshot `21b66d1`. Sources:

- Backend route list: `02-backend/API_INVENTORY.json`, 115 application routes (Agent B, runtime-enumerated).
- Android Retrofit operations: 78, dumped from compiled code (TEST-2501).
- UI reachability: Agent A, `01-frontend/API_REQUIREMENTS.json`, which comes from static tracing.

This file distinguishes intentional internal capabilities from unfinished frontend integration.

## 1. Backend routes with no Android Retrofit method: 37

All 37 are intentional non-app capabilities. None is an app-facing operation that Android forgot: the repository's `ContractConformanceTest.everyAppFacingOperationHasARetrofitMethod` passed in TEST-2500.

| Group | Count | Routes (API IDs) | Intended consumer | Note |
|---|---|---|---|---|
| Admin and reviewer (`/api/v1/internal/admin/**`) | 32 | API-1081 to API-1112 | Operators. No admin UI exists in the repository (FINDING-1017) | Bearer plus admin or reviewer role |
| Deprecated | 1 | API-1027 `POST /api/v1/crowds/observations` | None. Disabled by default; Android excludes it on purpose (`ContractDocument.kt` `isAppFacing`) | Raw-coordinate upload replaced by venue presence (0.9.0) |
| Service ingest | 1 | API-1038 `POST /api/v1/ingest/crowd-readings` | Authorized crowd-data sources (`X-Service-Key`) | No way to create a service key except SQL (FINDING-1017) |
| Provider webhook | 1 | API-1071 `POST /api/v1/billing/webhooks/{provider}` | Google Play RTDN through Pub/Sub | Not an app call |
| Health | 2 | API-1113 `GET /healthz`, API-1114 `GET /readyz` | Load balancer and orchestrator | Not in OpenAPI |

In addition, 3 framework routes exist: `/api/v1/openapi.json`, plus `/docs` and its OAuth redirect outside production.

## 2. Android operations with a Retrofit method but no production caller: 13 of 78

These operations exist and are contract-compatible. Structure matched, and every one was replayed successfully against the backend in TEST-2504. No production screen or background path calls them. This is unfinished frontend integration, not a contract problem.

| Contract | Operation | Replay | Why unused (Agent A) | Product consequence |
|---|---|---|---|---|
| CONTRACT-2564 | `GET /api/v1/media/{media_id}` | 200 (owner, bearer) | Images are loaded by Coil from `photo_url` without a token | The owner's pending photos do not load (FINDING-512) |
| CONTRACT-2561 | `GET /api/v1/me/preferences` | 200 | `accountPreferences` has no caller | The server-side theme is never applied (FINDING-518) |
| CONTRACT-2525 | `GET /api/v1/destinations/{destination_id}/boundary` | 200 | Declared only | No boundary drawing |
| CONTRACT-2522 | `GET /api/v1/crowds/typical-week` | 200 | Declared only | The typical weekly pattern is never displayed. `CrowdCondition.typical` is used instead |
| CONTRACT-2518 | `GET /api/v1/crowds/heatmap` | 200 | `CrowdRepository.heatmap` has no caller | No crowd heat layer |
| CONTRACT-2553 | `GET /api/v1/maps/terrain/manifest` | 200 | 3D terrain not implemented | FINDING-506 and FINDING-2000 |
| CONTRACT-2549 | `GET /api/v1/maps/files/{token}` | 206 with Range | The downloader fetches `asset.url` directly with the same URL | Works through the direct URL; the Retrofit method is redundant |
| CONTRACT-2536 | `GET /api/v1/footprints/community/summary` | 200 | `communitySummary` has no caller | No per-destination community summary |
| CONTRACT-2539 | `POST /api/v1/footprints/{footprint_id}/flags` | 204 | Declared only | Community footprints cannot be reported (FINDING-539, FINDING-2006) |
| CONTRACT-2527 | `PUT /api/v1/devices/push-token` | 204 | No FCM SDK in the build | No push delivery (FINDING-505, FINDING-2007) |
| CONTRACT-2526 | `DELETE /api/v1/devices/push-token` | 204 | No caller | Same as above |
| CONTRACT-2505 | `GET /api/v1/creators/applications` | 200 | No UI caller | Applicants cannot list past applications |
| CONTRACT-2510 | `POST /api/v1/creators/referrals` | 422 `already_subscribed` (the fixture user had Plus; this is a business rule, not a schema rejection) | No screen lets a new user enter a code | Referral attribution impossible (FINDING-504, FINDING-2002, FINDING-1024) |

## 3. Operations used only in one mode

`POST /api/v1/auth/demo` (CONTRACT-2500) is called only by the demo flavour. A live backend answers 404 `demo_mode_disabled`, which Android maps to `NotFound` (TEST-2502, TEST-2508). This is intended.

## 4. Hidden Gems

`GET /api/v1/explore/hidden-gems` is reached. Hidden Gems is intentionally deferred, so this file records no gap for it (see `TMP/hidden-gems/E.md`).
