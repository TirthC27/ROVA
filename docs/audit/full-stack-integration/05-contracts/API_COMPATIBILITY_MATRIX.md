# API compatibility matrix (Agent E, Phase 2)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. The machine-readable version is [`API_COMPATIBILITY_MATRIX.json`](API_COMPATIBILITY_MATRIX.json). It holds one record per endpoint contract and one record per material contract field.

The Android side is the 78 Retrofit operations of `android/core/network/.../service/Services.kt`. These are every app-facing operation, as the repository's own conformance test also asserts. The backend side is the schema the audited app generates, which equals `contracts/openapi.yaml` 0.11.0 with 0 differences (TEST-2505).

## 1. How this was compared

1. **Serializer configuration, evaluated before any comparison.**
   - **Android.** `RovaJson` is kotlinx.serialization with these settings: `ignoreUnknownKeys=true`, `explicitNulls=true`, `encodeDefaults=false`, `coerceInputValues=false`, `isLenient=false` (`android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:19-28`).
     - Wire names use explicit `@SerialName` in snake_case.
     - Enums use `WireEnumSerializer`, so an unknown value becomes `UNKNOWN` and is never coerced (`dto/WireEnum.kt`).
     - PATCH bodies use `PatchField`: an absent field is omitted and an explicit `null` is sent as null (`dto/PatchField.kt`).
   - **Backend.** Pydantic v2 `ApiModel(from_attributes=True, populate_by_name=True)` through the FastAPI `response_model` (`backend/app/core/schemas.py:18-19`).
     - There are no aliases. Every declared field is emitted, with null when unset (no `exclude_none`).
     - Datetimes are UTC ISO 8601 with `Z` and microseconds. PATCH handlers use `exclude_unset`.
   - **Consequence.** Snake_case versus camelCase is mapped explicitly, so it is never a mismatch. A response field without a Kotlin default is required on Android. This is safe because the backend always emits it, which the runtime run confirmed.
2. **Structure.** Compiled Android descriptors (TEST-2501) were compared with the generated schema for every field. The checks were name, type, nullability, requiredness against default, and enum wire values. The repository's own `ContractConformanceTest` and `ResponseDecodingTest` also passed on JVM (TEST-2500, 59/59).
3. **Runtime, backend to Android.** 144 real backend responses (TEST-2502, synthetic fixtures) were parsed with the real DTOs and run through the production mappers (TEST-2503).
4. **Runtime, Android to backend.** The 85 requests the compiled Android client encodes for the 78 operations were replayed against the real backend (TEST-2504).
5. **Semantics.** DB representation, Android domain mapping and display were reviewed for material fields: crowd, photos and URLs, pagination, consent and disclosure versions, and errors. The results are recorded in [`FIELD_LEVEL_MISMATCHES.json`](FIELD_LEVEL_MISMATCHES.json).

## 2. Results

| Measure | Count |
|---|---|
| Compared endpoints (Android operations joined with backend routes) | 78 |
| Android operations with no backend route | 0 |
| Endpoint status COMPATIBLE | 48 |
| Endpoint status COMPATIBLE_WITH_SEMANTIC_ISSUES | 26 |
| Endpoint status COMPATIBLE_PAGE_1_ONLY (page 2 returns 500, FINDING-1000) | 4 |
| Endpoint status INCOMPATIBLE (structure, decode or request rejected) | 0 |
| Field records (schemas reachable from the 78 operations + error envelope) | 705 in 133 schemas |
| Field records COMPATIBLE | 686 |
| Field records with a semantic mismatch | 19 |
| Field records with a structural mismatch (name, type, nullability, requiredness, enum) | 0 |
| Field-level mismatch records (`FIELD_LEVEL_MISMATCHES.json`) | 11 |
| Backend responses decoded and mapped / failures | 95 / 0 |
| Android requests accepted / schema-rejected / refused by a business rule | 81 / 0 / 4 (1 is a mismatch: CONTRACT-2701) |

**Verdict on the wire contract.** No structural incompatibility exists between the Android client and the backend at `21b66d1`. Every success payload the backend produced decodes and maps. Every Android-encoded request passes request-schema validation; one is refused on a value (CONTRACT-2701).

The material problems are semantic or operational:

- Cursor page 2 fails on four lists (FINDING-1000). TEST-2506 reproduced it independently for wishlist, my footprints and notifications.
- Quiet alternatives carry no photo attribution (FINDING-2500).
- Absolute URLs depend on an unchecked base-URL setting (FINDING-2502).
- The consent and disclosure versions are placeholders (FINDING-503, FINDING-2501).
- Crowd invariants are undocumented (FINDING-2503).
- Some error codes are dropped in the Android mapping (FINDING-2504).
- Documentation drifts from the implementation (FINDING-1020, FINDING-2505, FINDING-2507).
- There is no runtime check of the contract version (FINDING-2506).

## 3. Endpoint matrix

Column meanings:

- **UI**: the operation is reached from a production screen or background path (Agent A).
- **Structure**: every parameter and the body and response schemas match.
- **Decode**: real backend responses parsed by the Android DTOs and mappers.
- **Replay**: the HTTP status of the Android-encoded request against the backend.

| Contract | API | Operation | Android method | UI | Auth (backend) | Structure | Decode (TEST-2503) | Replay (TEST-2504/2506) | Status | Mismatches |
|---|---|---|---|---|---|---|---|---|---|---|
| CONTRACT-2500 | API-1001 | `POST /api/v1/auth/demo` | `signInDemo` | yes | none | PASS | 1 errors mapped | 404 demo_mode_disabled | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2707 |
| CONTRACT-2501 | API-1002 | `POST /api/v1/auth/google` | `signInWithGoogle` | yes | none | PASS | 1 decoded, 2 errors mapped | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2707 |
| CONTRACT-2502 | API-1004 | `POST /api/v1/auth/logout` | `logout` | yes | bearer required | PASS | 1 errors mapped | 204 | COMPATIBLE | - |
| CONTRACT-2503 | API-1003 | `POST /api/v1/auth/refresh` | `refreshSession` | yes | none | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2706, CONTRACT-2707 |
| CONTRACT-2504 | API-1070 | `POST /api/v1/billing/verify` | `verifyPurchase` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2505 | API-1076 | `GET /api/v1/creators/applications` | `listMyCreatorApplications` | no | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2506 | API-1075 | `POST /api/v1/creators/applications` | `submitCreatorApplication` | yes | bearer required | PASS | 1 decoded, 2 errors mapped | 201 | COMPATIBLE | - |
| CONTRACT-2507 | API-1077 | `POST /api/v1/creators/applications/{application_id}/withdraw` | `withdrawCreatorApplication` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2508 | API-1074 | `GET /api/v1/creators/me` | `getCreatorMe` | yes | bearer required | PASS | 2 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2509 | API-1079 | `GET /api/v1/creators/referrals` | `getMyReferrals` | yes | bearer required | PASS | 1 decoded | 403 not_a_creator | COMPATIBLE_PAGE_1_ONLY | CONTRACT-2703 |
| CONTRACT-2510 | API-1078 | `POST /api/v1/creators/referrals` | `applyReferralCode` | no | bearer required | PASS | 1 decoded, 1 errors mapped | 422 already_subscribed | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2706 |
| CONTRACT-2511 | API-1080 | `GET /api/v1/creators/rewards` | `getRewards` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2512 | API-1072 | `GET /api/v1/creators/rewards/catalogue` | `getRewardCatalogue` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2513 | API-1073 | `POST /api/v1/creators/rewards/orders` | `redeemReward` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2707 |
| CONTRACT-2514 | API-1035 | `GET /api/v1/crowd-alerts` | `listCrowdAlerts` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2515 | API-1036 | `POST /api/v1/crowd-alerts` | `createCrowdAlert` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 201 | COMPATIBLE | - |
| CONTRACT-2516 | API-1037 | `DELETE /api/v1/crowd-alerts/{alert_id}` | `deleteCrowdAlert` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2517 | API-1030 | `GET /api/v1/crowds/conditions` | `getCrowdConditions` | yes | bearer optional | PASS | 4 decoded, 2 errors mapped | 200; 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2705, CONTRACT-2710 |
| CONTRACT-2518 | API-1032 | `GET /api/v1/crowds/heatmap` | `getCrowdHeatmap` | no | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2519 | API-1033 | `GET /api/v1/crowds/predictions` | `getCrowdPredictions` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2520 | API-1029 | `GET /api/v1/crowds/presence` | `getCommunityPresence` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2521 | API-1028 | `POST /api/v1/crowds/presence` | `submitPresenceEvent` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2522 | API-1031 | `GET /api/v1/crowds/typical-week` | `getTypicalWeek` | no | bearer optional | PASS | 2 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2710 |
| CONTRACT-2523 | API-1016 | `GET /api/v1/destinations` | `listDestinations` | yes | none | PASS | 4 decoded, 4 errors mapped | 200; 200 page 2: 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2705 |
| CONTRACT-2524 | API-1019 | `GET /api/v1/destinations/{destination_id}` | `getDestination` | yes | bearer optional | PASS | 6 decoded, 2 errors mapped | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2705, CONTRACT-2710 |
| CONTRACT-2525 | API-1018 | `GET /api/v1/destinations/{destination_id}/boundary` | `getDestinationBoundary` | no | none | PASS | 2 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2526 | API-1064 | `DELETE /api/v1/devices/push-token` | `unregisterPushToken` | no | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2527 | API-1063 | `PUT /api/v1/devices/push-token` | `registerPushToken` | no | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2528 | API-1068 | `GET /api/v1/entitlements` | `getEntitlements` | yes | bearer required | PASS | 2 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2529 | API-1069 | `GET /api/v1/entitlements/keys` | `getEntitlementKeys` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2530 | API-1000 | `GET /api/v1/environment` | `getEnvironment` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2709 |
| CONTRACT-2531 | API-1014 | `GET /api/v1/explore` | `getExplore` | yes | bearer optional | PASS | 4 decoded, 2 errors mapped | 200; 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2705, CONTRACT-2710 |
| CONTRACT-2532 | API-1015 | `GET /api/v1/explore/hidden-gems` | `getHiddenGems` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2533 | API-1048 | `GET /api/v1/footprints` | `listMyFootprints` | yes | bearer required | PASS | 1 decoded | 200 page 2: 500 | COMPATIBLE_PAGE_1_ONLY | CONTRACT-2702, CONTRACT-2703 |
| CONTRACT-2534 | API-1047 | `POST /api/v1/footprints` | `createFootprint` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 201 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702 |
| CONTRACT-2535 | API-1051 | `GET /api/v1/footprints/community` | `getCommunityFootprints` | yes | bearer optional | PASS | 2 decoded | 200 page 2: 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702, CONTRACT-2710 |
| CONTRACT-2536 | API-1052 | `GET /api/v1/footprints/community/summary` | `getCommunityFootprintSummary` | no | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2537 | API-1050 | `DELETE /api/v1/footprints/{footprint_id}` | `deleteFootprint` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2538 | API-1049 | `PATCH /api/v1/footprints/{footprint_id}` | `updateFootprint` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702 |
| CONTRACT-2539 | API-1055 | `POST /api/v1/footprints/{footprint_id}/flags` | `flagFootprint` | no | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2540 | API-1054 | `DELETE /api/v1/footprints/{footprint_id}/reactions/{kind}` | `removeFootprintReaction` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2541 | API-1053 | `PUT /api/v1/footprints/{footprint_id}/reactions/{kind}` | `addFootprintReaction` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2542 | API-1017 | `GET /api/v1/geofences` | `getGeofenceCell` | yes | none | PASS | 2 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2543 | API-1021 | `GET /api/v1/local-awareness` | `getLocalAwareness` | yes | bearer optional | PASS | 3 decoded | 200 page 2: 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702, CONTRACT-2710 |
| CONTRACT-2544 | API-1022 | `POST /api/v1/local-awareness` | `createLocalAwarenessReport` | yes | bearer required | PASS | 1 decoded | 201 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702 |
| CONTRACT-2545 | API-1026 | `DELETE /api/v1/local-awareness/{report_id}` | `deleteLocalAwarenessReport` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2546 | API-1025 | `POST /api/v1/local-awareness/{report_id}/flags` | `flagLocalAwareness` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2547 | API-1024 | `DELETE /api/v1/local-awareness/{report_id}/vote` | `unvoteLocalAwareness` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2548 | API-1023 | `PUT /api/v1/local-awareness/{report_id}/vote` | `voteLocalAwareness` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2549 | API-1043 | `GET /api/v1/maps/files/{token}` | `downloadMapFile` | no | none | PASS | 1 decoded | 206 | COMPATIBLE | - |
| CONTRACT-2550 | API-1039 | `GET /api/v1/maps/regions` | `listMapRegions` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2551 | API-1040 | `GET /api/v1/maps/regions/{region_id}` | `getMapRegion` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2552 | API-1041 | `GET /api/v1/maps/regions/{region_id}/manifest` | `getMapRegionManifest` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702 |
| CONTRACT-2553 | API-1042 | `GET /api/v1/maps/terrain/manifest` | `getTerrainManifest` | no | bearer required | PASS | 1 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702 |
| CONTRACT-2554 | API-1005 | `GET /api/v1/me` | `getMe` | yes | bearer required | PASS | 1 decoded, 3 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2555 | API-1006 | `PATCH /api/v1/me` | `updateMe` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2556 | API-1009 | `PUT /api/v1/me/consents/{purpose}` | `setConsent` | yes | bearer required | PASS | 4 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2704 |
| CONTRACT-2557 | API-1011 | `POST /api/v1/me/delete` | `deleteAccount` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE | - |
| CONTRACT-2558 | API-1010 | `GET /api/v1/me/export` | `exportMyData` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2559 | API-1012 | `GET /api/v1/me/location-authorization` | `getLocationAuthorization` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2560 | API-1013 | `PUT /api/v1/me/location-authorization` | `setLocationAuthorization` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 422 disclosure_version_outdated; 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2701 |
| CONTRACT-2561 | API-1007 | `GET /api/v1/me/preferences` | `getPreferences` | no | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2562 | API-1008 | `PATCH /api/v1/me/preferences` | `updatePreferences` | yes | bearer required | PASS | 2 decoded, 1 errors mapped | 200; 200 | COMPATIBLE | - |
| CONTRACT-2563 | API-1056 | `POST /api/v1/media` | `uploadPhoto` | yes | bearer required | PASS | 1 decoded, 1 errors mapped | 201 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2702, CONTRACT-2706 |
| CONTRACT-2564 | API-1057 | `GET /api/v1/media/{media_id}` | `getPhoto` | no | bearer optional | PASS | 1 decoded, 1 errors mapped | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2710 |
| CONTRACT-2565 | API-1058 | `GET /api/v1/notifications` | `listNotifications` | yes | bearer required | PASS | 1 decoded | 200 page 2: 500 | COMPATIBLE_PAGE_1_ONLY | CONTRACT-2703 |
| CONTRACT-2566 | API-1061 | `GET /api/v1/notifications/preferences` | `getNotificationPreferences` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2567 | API-1062 | `PATCH /api/v1/notifications/preferences` | `updateNotificationPreferences` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2568 | API-1060 | `POST /api/v1/notifications/read-all` | `markAllNotificationsRead` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2569 | API-1059 | `POST /api/v1/notifications/{notification_id}/read` | `markNotificationRead` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2570 | API-1067 | `GET /api/v1/plans` | `listPlans` | yes | bearer optional | PASS | 2 decoded | 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2710 |
| CONTRACT-2571 | API-1034 | `GET /api/v1/quiet-nearby` | `getQuietNearby` | yes | bearer optional | PASS | 3 decoded | 200; 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2700, CONTRACT-2705, CONTRACT-2710 |
| CONTRACT-2572 | API-1020 | `GET /api/v1/search` | `search` | yes | none | PASS | 3 decoded, 1 errors mapped | 200 page 2: 200 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2705 |
| CONTRACT-2573 | API-1066 | `POST /api/v1/support` | `createSupportRequest` | yes | bearer optional | PASS | 1 decoded | 201 | COMPATIBLE_WITH_SEMANTIC_ISSUES | CONTRACT-2710 |
| CONTRACT-2574 | API-1065 | `GET /api/v1/support/contact` | `getSupportContact` | yes | none | PASS | 1 decoded | 200 | COMPATIBLE | - |
| CONTRACT-2575 | API-1044 | `GET /api/v1/wishlist` | `getWishlist` | yes | bearer required | PASS | 2 decoded | 200; 200 page 2: 500 | COMPATIBLE_PAGE_1_ONLY | CONTRACT-2703, CONTRACT-2705 |
| CONTRACT-2576 | API-1046 | `DELETE /api/v1/wishlist/{destination_id}` | `removeFromWishlist` | yes | bearer required | PASS | 1 decoded | 204 | COMPATIBLE | - |
| CONTRACT-2577 | API-1045 | `PUT /api/v1/wishlist/{destination_id}` | `saveToWishlist` | yes | bearer required | PASS | 1 decoded | 200 | COMPATIBLE | - |

## 4. Field records by schema

Each row counts the field records of one schema. The details, including backend type, nullability and default, the Android kind and default, the DB table and column, the mapper and the runtime observations, are in the JSON.

| Schema | Fields | Compatible | Semantic mismatch | Observed in backend responses | Mismatch IDs |
|---|---|---|---|---|---|
| `AlertCreate` | 2 | 2 | 0 | 0 | - |
| `AlertSubscription` | 6 | 6 | 0 | 6 | - |
| `Application` | 8 | 8 | 0 | 8 | - |
| `ApplicationCreate` | 6 | 6 | 0 | 0 | - |
| `Availability` | 2 | 2 | 0 | 2 | - |
| `BBox` | 4 | 4 | 0 | 4 | - |
| `BestTime` | 3 | 3 | 0 | 0 | - |
| `BoundaryInfo` | 7 | 7 | 0 | 7 | - |
| `Catalogue` | 4 | 4 | 0 | 4 | - |
| `CommunityFootprint` | 11 | 10 | 1 | 11 | CONTRACT-2702 |
| `CommunityFootprintPage` | 3 | 3 | 0 | 3 | - |
| `CommunityPresence` | 7 | 7 | 0 | 7 | - |
| `CommunitySummary` | 4 | 4 | 0 | 4 | - |
| `ConditionsResponse` | 3 | 3 | 0 | 3 | - |
| `Consent` | 4 | 4 | 0 | 4 | - |
| `ConsentUpdate` | 2 | 1 | 1 | 0 | CONTRACT-2704 |
| `ContactInfo` | 3 | 3 | 0 | 3 | - |
| `CreatorMe` | 4 | 4 | 0 | 4 | - |
| `CreatorProfile` | 5 | 5 | 0 | 5 | - |
| `CrowdCondition` | 13 | 9 | 4 | 13 | CONTRACT-2705 |
| `DataExport` | 2 | 2 | 0 | 2 | - |
| `DeleteAccountRequest` | 1 | 1 | 0 | 0 | - |
| `DeleteAccountResult` | 2 | 2 | 0 | 2 | - |
| `DemoAccountInfo` | 2 | 2 | 0 | 0 | - |
| `DemoSignInRequest` | 1 | 1 | 0 | 0 | - |
| `DestinationBoundary` | 7 | 7 | 0 | 7 | - |
| `DestinationDetail` | 24 | 24 | 0 | 24 | - |
| `DestinationPage` | 4 | 4 | 0 | 4 | - |
| `DestinationSummary` | 13 | 13 | 0 | 13 | - |
| `Eligibility` | 4 | 4 | 0 | 0 | - |
| `EntitlementOut` | 7 | 7 | 0 | 7 | - |
| `EntitlementsResponse` | 8 | 8 | 0 | 8 | - |
| `EnvironmentInfo` | 7 | 6 | 1 | 7 | CONTRACT-2709 |
| `ErrorResponse` | 4 | 3 | 1 | 0 | CONTRACT-2706 |
| `ExploreResponse` | 6 | 6 | 0 | 6 | - |
| `ExploreSection` | 5 | 5 | 0 | 5 | - |
| `Features` | 3 | 3 | 0 | 3 | - |
| `FieldError` | 3 | 3 | 0 | 0 | - |
| `FlagRequest` | 1 | 1 | 0 | 0 | - |
| `Footprint` | 13 | 12 | 1 | 13 | CONTRACT-2702 |
| `FootprintCreate` | 10 | 10 | 0 | 0 | - |
| `FootprintFlagRequest` | 1 | 1 | 0 | 0 | - |
| `FootprintPage` | 2 | 1 | 1 | 2 | CONTRACT-2703 |
| `FootprintUpdate` | 4 | 4 | 0 | 0 | - |
| `Freshness` | 4 | 4 | 0 | 4 | - |
| `GeoPoint` | 2 | 2 | 0 | 2 | - |
| `GeofenceCellResponse` | 5 | 5 | 0 | 5 | - |
| `GeofenceVenue` | 9 | 9 | 0 | 9 | - |
| `GoogleSignInRequest` | 2 | 2 | 0 | 0 | - |
| `HTTPValidationError` | 1 | 0 | 1 | 0 | CONTRACT-2707 |
| `HeatCell` | 5 | 5 | 0 | 5 | - |
| `HeatmapResponse` | 4 | 4 | 0 | 4 | - |
| `History` | 5 | 5 | 0 | 5 | - |
| `Item` | 5 | 5 | 0 | 5 | - |
| `Jwk` | 6 | 6 | 0 | 6 | - |
| `Jwks` | 1 | 1 | 0 | 1 | - |
| `LedgerEntry` | 5 | 5 | 0 | 0 | - |
| `LocalAwarenessAuthor` | 1 | 1 | 0 | 1 | - |
| `LocalAwarenessCategory` | 2 | 2 | 0 | 2 | - |
| `LocalAwarenessCreate` | 13 | 13 | 0 | 0 | - |
| `LocalAwarenessFeed` | 5 | 5 | 0 | 5 | - |
| `LocalAwarenessItem` | 17 | 16 | 1 | 17 | CONTRACT-2702 |
| `LocalAwarenessVotes` | 3 | 3 | 0 | 3 | - |
| `LocationAuthorization` | 7 | 7 | 0 | 7 | - |
| `LocationAuthorizationUpdate` | 3 | 2 | 1 | 0 | CONTRACT-2701 |
| `ManifestAsset` | 7 | 6 | 1 | 7 | CONTRACT-2702 |
| `MapRegion` | 8 | 8 | 0 | 8 | - |
| `MapRegionDetail` | 10 | 10 | 0 | 10 | - |
| `Me` | 11 | 11 | 0 | 11 | - |
| `MeUpdate` | 2 | 2 | 0 | 0 | - |
| `MediaOut` | 8 | 7 | 1 | 8 | CONTRACT-2702 |
| `Money` | 2 | 2 | 0 | 2 | - |
| `MonitoringCircle` | 2 | 2 | 0 | 2 | - |
| `Navigation` | 3 | 3 | 0 | 3 | - |
| `NotificationOut` | 8 | 8 | 0 | 8 | - |
| `NotificationPage` | 3 | 2 | 1 | 3 | CONTRACT-2703 |
| `NotificationPrefs` | 8 | 8 | 0 | 8 | - |
| `NotificationPrefsUpdate` | 8 | 8 | 0 | 0 | - |
| `OfflinePolicy` | 4 | 4 | 0 | 4 | - |
| `OpeningHours` | 6 | 6 | 0 | 6 | - |
| `OsmObjectRef` | 4 | 4 | 0 | 0 | - |
| `PackageManifest` | 19 | 19 | 0 | 19 | - |
| `PackageSummary` | 7 | 7 | 0 | 7 | - |
| `Photo` | 7 | 7 | 0 | 7 | - |
| `PlaceRef` | 5 | 5 | 0 | 5 | - |
| `PlanOut` | 12 | 12 | 0 | 12 | - |
| `PlansResponse` | 3 | 3 | 0 | 3 | - |
| `PredictionResponse` | 9 | 9 | 0 | 9 | - |
| `PredictionWindow` | 4 | 4 | 0 | 0 | - |
| `Preferences` | 5 | 5 | 0 | 5 | - |
| `PreferencesUpdate` | 4 | 4 | 0 | 0 | - |
| `PresenceEventIn` | 6 | 6 | 0 | 0 | - |
| `PresenceEventResult` | 5 | 5 | 0 | 5 | - |
| `PresencePolicy` | 7 | 7 | 0 | 7 | - |
| `Programme` | 6 | 6 | 0 | 6 | - |
| `ProviderHeatCell` | 6 | 6 | 0 | 6 | - |
| `ProviderProduct` | 3 | 3 | 0 | 0 | - |
| `PushTokenIn` | 2 | 2 | 0 | 0 | - |
| `QuietAlternative` | 11 | 10 | 1 | 11 | CONTRACT-2700 |
| `QuietNearbyResponse` | 7 | 7 | 0 | 7 | - |
| `QuietReason` | 2 | 2 | 0 | 2 | - |
| `ReactionCounts` | 3 | 3 | 0 | 3 | - |
| `ReferralApplied` | 2 | 2 | 0 | 2 | - |
| `ReferralApply` | 1 | 1 | 0 | 0 | - |
| `ReferralItem` | 3 | 3 | 0 | 3 | - |
| `ReferralStats` | 6 | 5 | 1 | 6 | CONTRACT-2703 |
| `RefreshRequest` | 1 | 1 | 0 | 0 | - |
| `RegionPage` | 2 | 2 | 0 | 2 | - |
| `RequestOrder` | 5 | 5 | 0 | 0 | - |
| `Rewards` | 9 | 9 | 0 | 9 | - |
| `SearchResponse` | 4 | 4 | 0 | 4 | - |
| `SearchResult` | 5 | 5 | 0 | 5 | - |
| `SignInResponse` | 7 | 7 | 0 | 7 | - |
| `SupportCreate` | 5 | 5 | 0 | 0 | - |
| `SupportCreated` | 3 | 3 | 0 | 3 | - |
| `TagCount` | 2 | 2 | 0 | 0 | - |
| `TerrainManifestResponse` | 3 | 3 | 0 | 3 | - |
| `TokenPair` | 5 | 5 | 0 | 5 | - |
| `TypicalDay` | 8 | 8 | 0 | 8 | - |
| `TypicalHour` | 2 | 2 | 0 | 2 | - |
| `TypicalNow` | 5 | 5 | 0 | 5 | - |
| `TypicalOpening` | 2 | 2 | 0 | 2 | - |
| `TypicalWeekResponse` | 13 | 13 | 0 | 13 | - |
| `ValidationError` | 5 | 5 | 0 | 0 | - |
| `VenueInfo` | 11 | 11 | 0 | 11 | - |
| `VerifyPurchaseRequest` | 4 | 4 | 0 | 0 | - |
| `VerifyPurchaseResponse` | 3 | 3 | 0 | 3 | - |
| `VoteRequest` | 1 | 1 | 0 | 0 | - |
| `WeeklyHours` | 3 | 3 | 0 | 3 | - |
| `WishlistEntry` | 4 | 4 | 0 | 4 | - |
| `WishlistPage` | 3 | 2 | 1 | 3 | CONTRACT-2703 |
| `app__domains__discovery__schemas__Attribution` | 8 | 8 | 0 | 8 | - |
| `app__domains__maps__schemas__Attribution` | 3 | 3 | 0 | 3 | - |

## 5. Mismatch summary

| ID | Severity | Kind | Title | Findings |
|---|---|---|---|---|
| CONTRACT-2700 | P2 | SEMANTIC_GAP | QuietAlternative carries a bare primary_photo_url without licence attribution; Android refuses to show it | FINDING-2500, FINDING-523 |
| CONTRACT-2701 | P3 | REQUEST_VALUE_MISMATCH | Setup crowd-contribution grant would send placeholder disclosure_version 'pending-b13'; the server accepts only its configured version | FINDING-2501, FINDING-503, FINDING-537 |
| CONTRACT-2702 | P2 | URL_FORMAT_DEPENDENCY | Absolute photo and map-file URLs are built from ROVA_API_BASE_URL, which defaults to http://localhost:8000 and is not validated or documented for deployment | FINDING-2502, FINDING-1018, FINDING-512 |
| CONTRACT-2703 | P1 | PAGINATION_BROKEN | Cursor round trip fails on page 2 for wishlist, my footprints and notifications (independent reproduction of FINDING-1000) | FINDING-1000 |
| CONTRACT-2704 | P1 | REQUEST_VALUE_SEMANTICS | Consent policy_version accepted as any 1-32 character string; Android sends the placeholder 'pending-b13' (FINDING-503) | FINDING-503 |
| CONTRACT-2705 | P3 | UNDOCUMENTED_INVARIANT | Crowd invariants the Android display logic depends on are enforced by backend code but not stated in the contract | FINDING-2503, FINDING-514 |
| CONTRACT-2706 | P3 | ERROR_MAPPING_LOSS | Some error codes are lost in the Android error mapping | FINDING-2504, FINDING-533 |
| CONTRACT-2707 | P3 | DOCUMENTED_ERROR_SCHEMA_DRIFT | OpenAPI declares HTTPValidationError for 422 on six operations; the server always returns ErrorResponse (FINDING-1020) | FINDING-1020 |
| CONTRACT-2708 | P3 | DOCUMENTATION_DRIFT | Android contract documents state an older pin (0.7.0, two different SHA-256 values) than the enforced pin (0.11.0) | FINDING-2505 |
| CONTRACT-2709 | P3 | VERSION_NEGOTIATION_GAP | No runtime contract-version check: EnvironmentInfo.contract_version and X-ROVA-Mode are never compared by the app | FINDING-2506 |
| CONTRACT-2710 | P3 | DOCUMENTED_AUTH_DRIFT | Ten optional-sign-in operations are documented as requiring a bearer token | FINDING-2507, FINDING-1020 |

## 6. Checks section 15 asks for, and where each is answered

| Check | Result |
|---|---|
| Methods, prefixes, versions, base URLs | 78/78 method+path pairs identical. Android base URL is the host root with absolute `/api/v1/...` paths (`ApiBaseUrl.kt`); backend prefix `/api/v1` (`main.py:32`); contract 0.11.0 on both sides |
| Auth headers | Bearer on the API client when a session exists; the 3 public auth calls use the client without a token. 10 optional-auth operations are documented as bearer-required (CONTRACT-2710) |
| Content types | JSON everywhere except multipart `POST /media` (Android `createFormData("file", ...)` + `purpose` part; replay 201) and binary `GET /media/{id}`, `GET /maps/files/{token}` (206 with Range) |
| Query parameter naming, required/optional | Every parameter matched by name and location; repeated `destination_id` and `category` lists accepted (replay 200) |
| JSON naming, aliases | Explicit `@SerialName` = backend field names; no backend aliases on app-facing models |
| Types, integer ranges, floats, booleans | All field types compatible; integer enums (`VoteRequest.value`, `LocalAwarenessVotes.my_vote` = -1/1) are Kotlin `Int` |
| Nullability, missing fields, defaults | Kotlin nullability equals schema nullability for all 705 records; the backend emits all declared fields, so the absence of Kotlin defaults is safe |
| Nested objects, arrays, empty arrays and objects | Empty Explore, quiet-nearby, local-awareness and community lists decoded (fixtures `explore_no_location`, `quiet_nearby_no_candidates`) |
| Unknown fields, unknown enums, enum casing | `ignoreUnknownKeys`; `WireEnum` → UNKNOWN; casing identical (lower snake case, `IN`/`INTL` markets) |
| UUIDs | Strings on Android; malformed path UUID → 422 `validation_failed` → `Validation` |
| Timestamps, UTC, local time | 0 unparseable timestamps in 95 decoded payloads; local `HH:MM` strings for hours and typical openings with `timezone`; weekday 0 = Monday on both sides (`DestinationScreen.kt:442-443` uses `DayOfWeek.entries`) |
| Currency | `Money{amount_minor:int, currency}` → `Long` + ISO 4217 |
| Distance units, coordinate order | Metres everywhere; `{lat,lon}` objects; `bbox = min_lon,min_lat,max_lon,max_lat` on both sides (`core/geo.py:43-55`, `CommonMappers.kt:228`). `distance_m` on detail is null (FINDING-1029). `distance_unit=mi` is stored but no Android screen uses it |
| Image URL formats, relative or absolute | Destination photos are absolute external URLs; user photos and local map files are absolute URLs built from `api_base_url` (CONTRACT-2702); quiet alternatives have an uncredited bare URL (CONTRACT-2700) |
| Pagination cursors, page numbering, limits | Opaque cursors, no page numbers; limits clamped on Android to the contract maxima (`Pagination.kt:24-38`); page 2 broken on 4 lists (CONTRACT-2703) |
| Error payloads, status codes, no-content, validation errors, rate limits | See [`ERROR_CONTRACT_AUDIT.md`](ERROR_CONTRACT_AUDIT.md) |

## 7. Verification gaps

- **Response fields never present in any capture:** 27. These are structurally compared only, and runtime-unverified: `BestTime.end`, `BestTime.level`, `BestTime.start`, `DemoAccountInfo.description`, `DemoAccountInfo.key`, `Eligibility.active_paying_subscribers_at_qualification`, `Eligibility.qualified_at`, `Eligibility.reward`, `Eligibility.status`, `LedgerEntry.created_at`, `LedgerEntry.delta`, `LedgerEntry.id`, `LedgerEntry.reason`, `LedgerEntry.source_type`, `OsmObjectRef.osm_id`, `OsmObjectRef.osm_type`, `OsmObjectRef.role`, `OsmObjectRef.url`, `PredictionWindow.confidence`, `PredictionWindow.level`, `PredictionWindow.window_end`, `PredictionWindow.window_start`, `ProviderProduct.base_plan_id`, `ProviderProduct.product_id`, `ProviderProduct.provider`, `TagCount.count`, `TagCount.tag`. They are mostly nested items of empty lists, such as prediction windows, ledger entries and OSM references.
- **Android rendering:** UI rendering of every field was not run (TEST-2509 BLOCKED). The Android side was compiled and run on a plain JVM, not through AGP. Two Hilt or Android wiring files were excluded: `di/NetworkModule.kt` and `common/network/ConnectivityMonitor.kt`.
- **Production configuration:** the backend ran in the test configuration, with `ROVA_API_BASE_URL=http://test` and a test location disclosure version. Production values are unknown (FINDING-1018).
