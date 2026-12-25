# API consumption (Android)

Owner: Kiro Local (Lane C maintains the shared sections, and feature lanes fill in their screen sections). For each screen this file lists the endpoints it calls, the request and response fields it needs from the backend, auth and subscription requirements, the states it handles and its caching behaviour.

**Pinned contract:** `contracts/openapi.yaml` version **0.7.0**, SHA-256 `5746842f02369be199a5dab9004163f526600ff83e1c387a1a1abddcbed05429` (Kiro Cloud, final for Sprint 1; re-pinned 2026-12-25, CC-24). Pin file: `android/contract/CONTRACT_PIN`. The typed client in `:core:network` passes the conformance tests against it (`ContractConformanceTest`, `ResponseDecodingTest`, 2026-12-25), but **no real API test has been run**. Additions adopted since 0.4.0: `GET /destinations?bbox=`, `GET /destinations/{id}/boundary`, `DestinationSummary`/`DestinationDetail` `subcategory` and `boundary_type`, `DestinationDetail.venue`, `Attribution.attribution_url`/`license_notice`/`database_url`, top-level `attributions` on `DestinationPage`, `ExploreResponse`, `SearchResponse` and `DestinationDetail` (0.6.0), and on `QuietNearbyResponse` (0.7.0).

**Both modes use this contract.** In DEMO the app calls Kiro Cloud's demo backend, and in LIVE it calls the live backend (ADR-A013, ADR-A415).

## Client conventions (as implemented in `:core:network`)

| Convention | Android behaviour |
|---|---|
| Base URL | The Retrofit base URL is the host root (`scheme://host[:port]/`); service paths are absolute (`/api/v1/...`), exactly as in the contract (`ApiBaseUrl`). DEMO always uses `https://demo.rova.invalid/`. LIVE uses `AppConfig.apiBaseUrl`; a trailing `/api/v1` is tolerated. Any other path, a query, user info, or cleartext `http` outside DEBUG counts as not configured. There is no production default. |
| Not configured | Without a usable base URL every service call returns `DataResult.Failure(RovaError.NotConfigured("api"))` **without sending a request** (`RovaRetrofit` not-configured proxy). |
| Services | 13 Retrofit interfaces in `service/Services.kt` (`AuthService`, `SessionService`, `ProfileService`, `ExploreService`, `LocalAwarenessService`, `CrowdService`, `MapsService`, `WishlistService`, `FootprintsService`, `NotificationsService`, `SupportService`, `BillingService`, `CreatorService`). Function names are the contract `operationId`s. Every method returns `Response<T>` and is called through `safeApiCall` / `safeApiCallNoContent`. |
| DTOs | Hand-written `@Serializable` classes in `dto/`. The class `@SerialName` is the schema name and property `@SerialName`s are the snake_case names. Required properties have no default; nullable ones are `T?`. Timestamps and dates stay ISO 8601 strings until the mapper. `RovaJson`: `ignoreUnknownKeys`, `explicitNulls = true`, `encodeDefaults = false`, `coerceInputValues = false`. |
| Unknown enum values | Every contract enum is a `WireEnum` with an `UNKNOWN` constant. Values a newer server adds decode to `UNKNOWN` instead of failing the response. Mappers drop or neutralise them: an unknown crowd status is unavailable, an unknown tier is free, an unknown visibility is private. `UNKNOWN` can never be sent. |
| PATCH | `MeUpdate`, `PreferencesUpdate`, `NotificationPrefsUpdate` and `FootprintUpdate` use `PatchField`: `Absent` omits the field (unchanged), `Value(null)` sends an explicit `null` (clears it), `Value(x)` sets it. The backend uses `exclude_unset`. |
| Auth | `AuthInterceptor` adds `Authorization: Bearer <token>` from `AuthTokenSource` whenever a token exists, including on `public`/`public+` endpoints. `/auth/google` and `/auth/refresh` use a separate auth client with no token, no authenticator and its own dispatcher. |
| Token refresh | `TokenRefreshCoordinator` is single-flight (Mutex): concurrent 401s cause one `refreshAccessToken` call, and the waiting requests retry with the new token. Only `401 token_expired` (or a 401 without a readable code) refreshes. Other 401 codes, a failed refresh, or a rejected retry call `onSessionRevoked()` once and surface `RovaError.SessionExpired`. The same rules apply to 401s from environment interceptors (DEMO), which OkHttp's authenticator never sees. |
| Errors | `{code, message, request_id, field_errors}` (and FastAPI's `{detail: [...]}`) â†’ `RovaError`. 400/409/422 â†’ `Validation(message, fieldErrors, code, requestId, httpStatus)`. 401 â†’ `SessionExpired`, except the sign-in `id_token` codes â†’ `Forbidden(code)`. 403 â†’ `Forbidden(code)`. 404 â†’ `NotFound`. 429 â†’ `RateLimited(Retry-After)`. 503 `<dependency>_not_configured` â†’ `NotConfigured("<dependency>")`, e.g. `google_sign_in`, `billing`; `creator_terms_not_published` â†’ `NotConfigured("creator_terms")`. Other 5xx â†’ `Server(status, code, message, requestId)`. `IOException` â†’ `Offline`. An undecodable body â†’ `Unknown`. |
| Request IDs | Each call sends `X-Request-ID` (UUID), shared by its retries. The echoed header is recorded in `RequestIdTracker.lastRequestId`; error results carry `request_id` from the body, or the header as a fallback. |
| Idempotency | Only the five operations that declare `Idempotency-Key` (`@Idempotent`): `POST /local-awareness`, `/footprints`, `/support`, `/billing/verify`, `/creators/applications`. The key is added once per logical call, in an application interceptor, so OkHttp and auth retries reuse it. A caller-supplied key, for example from a pending-mutation queue, is never replaced. `PUT`/`DELETE` wishlist calls are idempotent by design and get no key. |
| IDs / time / geo / money | Opaque UUID strings. UTC ISO 8601 â†’ `Instant` (dates â†’ `LocalDate`). WGS84 lat/lon; `BBox` â†’ `GeoBounds`; the `bbox` query is `min_lon,min_lat,max_lon,max_lat`. Money is integer minor units plus an ISO 4217 currency. |
| Location in queries | Never assumed: `AreaSelection.None` fails with `Validation(code = "location_required")` without a request. Discovery queries round device coordinates to 3 decimals (about 110 m). A manual area sends `place_id` where accepted, otherwise its centre. Verification payloads (footprints, tips, crowd observations) are sent unrounded and never logged. |
| Pagination | Opaque `cursor` â†’ `next_cursor` (null or blank = end). `CursorPageDto.toPage { }` drops items that map to null. `collectAllPages` follows cursors up to a page limit and stops on a repeated cursor or the first failure. `PageLimits` holds the per-operation `limit` maxima. |
| Freshness | The contract `Freshness` becomes the domain `Freshness`: `as_of` â†’ `asOf`, `stale_after` â†’ `validUntil`, plus `generatedAt` and `maxAgeSeconds`. `safeApiCall` fills `DataResult.Success.freshness` for every DTO that carries `freshness`. `cacheableUntil()` = `stale_after`, or `generated_at + max_age_seconds`. Crowd conditions keep their own `as_of` / `valid_until`. |
| Crowd honesty | A missing crowd object, an `unavailable` status or an unknown status becomes `CrowdCondition.Unavailable`, never low. Requested destinations that are absent from `/crowds/conditions` are unavailable. `occupancyPercent` is always null: the contract has no denominator. `estimatedVisitors` is kept only for `observed`. |
| Logging | `RedactingHttpLogger` is a network interceptor, DEBUG builds only. It logs method, host, path, status, duration and a header allowlist. Bodies, `Authorization`, cookies, coordinates, `q`, cursors, signed URL parameters and `/maps/files/{token}` tokens are never logged. DTOs that hold tokens, coordinates or emails redact `toString()`. |
| User-Agent | `ROVA-Android/<versionName> (Android <release>)` plus `Accept: application/json`; no device model. |
| Data attributions (0.6.0) | Top-level `attributions` map to `Page.attributions` (`/destinations`, `/explore/hidden-gems`, `/search`), `ExploreFeed.attributions` and `Destination.attributions`; `Attribution` gains `attributionUrl`, `licenseNotice`, `databaseUrl`. They are stored with the cached response DTO, so offline copies keep them. `VenueDataCredit(attributions)` shows one line per distinct source (OpenStreetMap once, opening openstreetmap.org/copyright) and the static "Venue data © OpenStreetMap contributors" line when the list is empty. `boundary_type` maps to `BoundaryType` (unknown → `NONE`); `subcategory` and `venue` stay in the DTOs (no screen uses them). |
| OkHttp clients | `@BaseOkHttpClient` (shared): User-Agent â†’ X-Request-ID â†’ Idempotency-Key â†’ `@EnvironmentInterceptors` (last), with no bearer token. API client = base + `AuthInterceptor` inserted **before** the environment interceptors + refresh authenticator. Auth client = base + its own dispatcher. Other modules derive from the base client with `newBuilder()` (ADR-A205). |
| DI | `NetworkModule` provides `Json`, the three clients, `@ApiRetrofit` / `@AuthRetrofit` and every service. `AuthTokenSource` is bound by `:core:session` (Task 11); until then an app-level Hilt graph that injects a service does not validate. |

### Using `@BaseOkHttpClient` (other modules)

```kotlin
class PackageDownloader @Inject constructor(@BaseOkHttpClient base: OkHttpClient) {
    // Derive; never build a fresh OkHttpClient. DEMO interceptors and the shared pool come along.
    private val client = base.newBuilder()
        .readTimeout(Duration.ofMinutes(2))
        .build()
}
```

- No bearer token is added. Signed map URLs and public tiles must not receive one.
- To add an application interceptor that the DEMO backend must see, insert it before the environment interceptors: `with(RovaHttpClients) { builder.insertBeforeEnvironment(interceptor, envInterceptors) }`, where `envInterceptors` is the injected `@EnvironmentInterceptors Set<Interceptor>`. Plain `addInterceptor` puts it after the DEMO backend, which never calls the network, so it would never run in DEMO.
- For API calls, inject the services rather than `@ApiHttpClient`.

## Endpoint catalogue

Contract 0.7.0 has **75** app-facing operations (every `/api/v1` operation except `/internal/**`, `/billing/webhooks/**` and `/ingest/**`). Each has exactly one Retrofit method; `ContractConformanceTest` fails if one is missing or differs. The table lists the 65 operations of 0.2.0 plus `getDestinationBoundary` (0.5.0). Not yet listed here (methods exist in `service/Services.kt`): `AuthService.signInDemo`, `EnvironmentService.getEnvironment`, `MediaService.uploadPhoto`/`getPhoto`, `ProfileService.getLocationAuthorization`/`setLocationAuthorization`, `FootprintsService.flagFootprint`, `CreatorService.getRewardCatalogue`/`redeemReward`. "Audience" is the access level from `docs/backend/API_ROUTES.md`. The Plus and user checks are always made by the server. Request DTOs and response DTOs are in `com.rova.core.network.dto`.

| Method | Path | Service function | Request DTO | Response DTO | Audience | Auth (Android) |
|---|---|---|---|---|---|---|
| POST | `/api/v1/auth/google` | `AuthService.signInWithGoogle` | GoogleSignInRequestDto | SignInResponseDto | public | none (auth client) |
| POST | `/api/v1/auth/refresh` | `AuthService.refreshSession` | RefreshRequestDto | TokenPairDto | public | none (auth client) |
| POST | `/api/v1/auth/logout` | `SessionService.logout` | - | - (204) | user | bearer |
| GET | `/api/v1/me` | `ProfileService.getMe` | - | MeDto | user | bearer |
| PATCH | `/api/v1/me` | `ProfileService.updateMe` | MeUpdateDto | MeDto | user | bearer |
| GET | `/api/v1/me/preferences` | `ProfileService.getPreferences` | - | PreferencesDto | user | bearer |
| PATCH | `/api/v1/me/preferences` | `ProfileService.updatePreferences` | PreferencesUpdateDto | PreferencesDto | user | bearer |
| PUT | `/api/v1/me/consents/{purpose}` | `ProfileService.setConsent` | ConsentUpdateDto | MeDto | user | bearer |
| GET | `/api/v1/me/export` | `ProfileService.exportMyData` | - | DataExportDto | user | bearer |
| POST | `/api/v1/me/delete` | `ProfileService.deleteAccount` | DeleteAccountRequestDto | DeleteAccountResultDto | user | bearer |
| GET | `/api/v1/explore` | `ExploreService.getExplore` | - | ExploreResponseDto | public+ | optional bearer |
| GET | `/api/v1/explore/hidden-gems` | `ExploreService.getHiddenGems` | - | DestinationPageDto | plus | bearer + Plus (server-checked) |
| GET | `/api/v1/destinations` | `ExploreService.listDestinations` (point `lat`/`lon`/`radius_m`, or viewport `bbox` from `GeoBounds.toBboxQuery()`) | - | DestinationPageDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/destinations/{destination_id}/boundary` | `ExploreService.getDestinationBoundary` (`detail`, `tolerance_m`) | - | DestinationBoundaryDto | public | none (bearer sent if signed in). No repository or screen uses it yet |
| GET | `/api/v1/destinations/{destination_id}` | `ExploreService.getDestination` | - | DestinationDetailDto | public+ | optional bearer |
| GET | `/api/v1/search` | `ExploreService.search` | - | SearchResponseDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/local-awareness` | `LocalAwarenessService.getLocalAwareness` | - | LocalAwarenessFeedDto | public+ | optional bearer |
| POST | `/api/v1/local-awareness` | `LocalAwarenessService.createLocalAwarenessReport` | LocalAwarenessCreateDto | LocalAwarenessItemDto | user | bearer; Idempotency-Key |
| PUT | `/api/v1/local-awareness/{report_id}/vote` | `LocalAwarenessService.voteLocalAwareness` | VoteRequestDto | LocalAwarenessVotesDto | user | bearer |
| DELETE | `/api/v1/local-awareness/{report_id}/vote` | `LocalAwarenessService.unvoteLocalAwareness` | - | LocalAwarenessVotesDto | user | bearer |
| POST | `/api/v1/local-awareness/{report_id}/flags` | `LocalAwarenessService.flagLocalAwareness` | FlagRequestDto | - (204) | user | bearer |
| DELETE | `/api/v1/local-awareness/{report_id}` | `LocalAwarenessService.deleteLocalAwarenessReport` | - | - (204) | user | bearer |
| POST | `/api/v1/crowds/observations` | `CrowdService.submitCrowdObservations` | ObservationBatchDto | ObservationResultDto | user | bearer |
| GET | `/api/v1/crowds/conditions` | `CrowdService.getCrowdConditions` | - | ConditionsResponseDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/crowds/heatmap` | `CrowdService.getCrowdHeatmap` | - | HeatmapResponseDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/crowds/predictions` | `CrowdService.getCrowdPredictions` | - | PredictionResponseDto | plus | bearer + Plus (server-checked) |
| GET | `/api/v1/quiet-nearby` | `CrowdService.getQuietNearby` | - | QuietNearbyResponseDto | public+ | optional bearer |
| GET | `/api/v1/crowd-alerts` | `CrowdService.listCrowdAlerts` | - | List<AlertSubscriptionDto> | user | bearer |
| POST | `/api/v1/crowd-alerts` | `CrowdService.createCrowdAlert` | AlertCreateDto | AlertSubscriptionDto | user | bearer |
| DELETE | `/api/v1/crowd-alerts/{alert_id}` | `CrowdService.deleteCrowdAlert` | - | - (204) | user | bearer |
| GET | `/api/v1/maps/regions` | `MapsService.listMapRegions` | - | RegionPageDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/maps/regions/{region_id}` | `MapsService.getMapRegion` | - | MapRegionDetailDto | public | none (bearer sent if signed in) |
| GET | `/api/v1/maps/regions/{region_id}/manifest` | `MapsService.getMapRegionManifest` | - | PackageManifestDto | user (Plus if package entitlement = plus) | bearer |
| GET | `/api/v1/maps/terrain/manifest` | `MapsService.getTerrainManifest` | - | TerrainManifestResponseDto | plus | bearer + Plus (server-checked) |
| GET | `/api/v1/maps/files/{token}` | `MapsService.downloadMapFile` | - | ResponseBody | public | none (bearer sent if signed in) |
| GET | `/api/v1/wishlist` | `WishlistService.getWishlist` | - | WishlistPageDto | user | bearer |
| PUT | `/api/v1/wishlist/{destination_id}` | `WishlistService.saveToWishlist` | - | WishlistEntryDto | user | bearer |
| DELETE | `/api/v1/wishlist/{destination_id}` | `WishlistService.removeFromWishlist` | - | - (204) | user | bearer |
| GET | `/api/v1/footprints` | `FootprintsService.listMyFootprints` | - | FootprintPageDto | user | bearer |
| POST | `/api/v1/footprints` | `FootprintsService.createFootprint` | FootprintCreateDto | FootprintDto | user | bearer; Idempotency-Key |
| PATCH | `/api/v1/footprints/{footprint_id}` | `FootprintsService.updateFootprint` | FootprintUpdateDto | FootprintDto | user | bearer |
| DELETE | `/api/v1/footprints/{footprint_id}` | `FootprintsService.deleteFootprint` | - | - (204) | user | bearer |
| GET | `/api/v1/footprints/community` | `FootprintsService.getCommunityFootprints` | - | CommunityFootprintPageDto | public+ | optional bearer |
| GET | `/api/v1/footprints/community/summary` | `FootprintsService.getCommunityFootprintSummary` | - | CommunitySummaryDto | public | none (bearer sent if signed in) |
| PUT | `/api/v1/footprints/{footprint_id}/reactions/{kind}` | `FootprintsService.addFootprintReaction` | - | ReactionCountsDto | user | bearer |
| DELETE | `/api/v1/footprints/{footprint_id}/reactions/{kind}` | `FootprintsService.removeFootprintReaction` | - | ReactionCountsDto | user | bearer |
| GET | `/api/v1/notifications` | `NotificationsService.listNotifications` | - | NotificationPageDto | user | bearer |
| POST | `/api/v1/notifications/{notification_id}/read` | `NotificationsService.markNotificationRead` | - | - (204) | user | bearer |
| POST | `/api/v1/notifications/read-all` | `NotificationsService.markAllNotificationsRead` | - | - (204) | user | bearer |
| GET | `/api/v1/notifications/preferences` | `NotificationsService.getNotificationPreferences` | - | NotificationPrefsDto | user | bearer |
| PATCH | `/api/v1/notifications/preferences` | `NotificationsService.updateNotificationPreferences` | NotificationPrefsUpdateDto | NotificationPrefsDto | user | bearer |
| PUT | `/api/v1/devices/push-token` | `NotificationsService.registerPushToken` | PushTokenInDto | - (204) | user | bearer |
| DELETE | `/api/v1/devices/push-token` | `NotificationsService.unregisterPushToken` | PushTokenInDto | - (204) | user | bearer |
| GET | `/api/v1/support/contact` | `SupportService.getSupportContact` | - | ContactInfoDto | public | none (bearer sent if signed in) |
| POST | `/api/v1/support` | `SupportService.createSupportRequest` | SupportCreateDto | SupportCreatedDto | public+ | optional bearer; Idempotency-Key |
| GET | `/api/v1/plans` | `BillingService.listPlans` | - | PlansResponseDto | public+ | optional bearer |
| GET | `/api/v1/entitlements` | `BillingService.getEntitlements` | - | EntitlementsResponseDto | user | bearer |
| GET | `/api/v1/entitlements/keys` | `BillingService.getEntitlementKeys` | - | JwksDto | public | none (bearer sent if signed in) |
| POST | `/api/v1/billing/verify` | `BillingService.verifyPurchase` | VerifyPurchaseRequestDto | VerifyPurchaseResponseDto | user | bearer; Idempotency-Key |
| GET | `/api/v1/creators/me` | `CreatorService.getCreatorMe` | - | CreatorMeDto | user | bearer |
| GET | `/api/v1/creators/applications` | `CreatorService.listMyCreatorApplications` | - | List<ApplicationDto> | user | bearer |
| POST | `/api/v1/creators/applications` | `CreatorService.submitCreatorApplication` | ApplicationCreateDto | ApplicationDto | user | bearer; Idempotency-Key |
| POST | `/api/v1/creators/applications/{application_id}/withdraw` | `CreatorService.withdrawCreatorApplication` | - | ApplicationDto | user | bearer |
| GET | `/api/v1/creators/referrals` | `CreatorService.getMyReferrals` | - | ReferralStatsDto | user | bearer |
| POST | `/api/v1/creators/referrals` | `CreatorService.applyReferralCode` | ReferralApplyDto | ReferralAppliedDto | user | bearer |
| GET | `/api/v1/creators/rewards` | `CreatorService.getRewards` | - | RewardsDto | user | bearer |

Notes:
- `List<â€¦Dto>` responses are top-level JSON arrays. `- (204)` means no body (`Response<Unit>`).
- `GET /api/v1/maps/files/{token}` is `@Streaming` with an optional `Range` header, the only header not declared by the contract. Manifest asset URLs may also point at object storage, which the Lane D downloader fetches directly with `@BaseOkHttpClient`.
- Query parameters: every contract query parameter has a nullable Retrofit parameter; null omits it, so the server default applies.

## Repository implementations and caching (Lane C-impl)

Every published repository in `core/data/.../Repositories.kt` has an implementation in `:core:data`, bound with Hilt `@Binds` in `RepositoryModule` (DEMO and LIVE use the same bindings; the DEMO backend answers the same requests). `UserPreferencesRepository` is the DataStore implementation from Lane C-data; `SessionRepository` belongs to Lane C-session. Tests: MockWebServer with the production OkHttp stack, Retrofit services and `safeApiCall`, plus an in-memory `rova-cache.db` (`docs/android/TEST_REPORT.md`, Lane C-impl). No screen uses them yet and no real backend has been called.

Shared rules (ADR-A270, ADR-A271):
- **Read-through**: a successful response is stored (`cached_documents`, namespaces in `LOCAL_DATA_AND_CACHING.md`) and returned with the server `Freshness`.
- **Offline or 5xx or 429 with a copy**: the copy is returned as `DataResult.Success`; its `Freshness` has the server `as_of` (or the fetch time) and a `validUntil` no later than the fetch time, so `UiStateContent` shows it with the stale banner. **Without a copy**: `Failure(RovaError.Offline)` (or the original error), which `toUiState()` maps to `UiState.Offline()`.
- **404 / 403**: the copy is deleted and the error returned (`plus_required` never leaves Plus content in the cache).
- **Device location**: cached under `device` without the echoed origin and without distances. Coordinate-only queries are not cached.
- **Inputs checked before any request**: `AreaSelection.None` (`location_required`), idempotency keys (8 to 128 printable ASCII), crowd alert thresholds (LOW/HIGH), Local Awareness categories, referral codes, consent policy versions, push tokens and provider (`fcm`). These return `RovaError.Validation` with `code = "validation_failed"` or the contract code.

| Repository | Implementation | Endpoints | Caching and offline behaviour |
|---|---|---|---|
| `ExploreRepository` | `NetworkExploreRepository` | `GET /explore` | Cached per area (`explore/place/<id>` or `explore/device`). Offline: last copy for that area, stale |
| `SearchRepository` | `NetworkSearchRepository` | `GET /search` | First page cached under a hash of type, query and whether `near` was sent; later pages network only |
| `DestinationRepository` | `NetworkDestinationRepository` | `GET /destinations/{id}`, `GET /destinations` | Details cached (`destination/<id>`); `observeDestination` emits the copy, then the refresh (or the copy again as served-offline), then later refreshes. `nearby` is never cached |
| `HiddenGemsRepository` | `NetworkHiddenGemsRepository` | `GET /explore/hidden-gems`, `GET /destinations/{id}` | First page cached per area; any `403` deletes every Hidden Gems copy. `hiddenGem(id)` shares the destination cache and is `NotFound` unless `is_hidden_gem` |
| `CrowdRepository` | `NetworkCrowdRepository` | `/crowds/conditions`, `/crowds/heatmap`, `/crowds/predictions`, `/quiet-nearby`, `/crowd-alerts` | Crowd reads are live and never cached (offline â†’ `Offline`; the UI shows crowd data as unavailable). More than 100 ids are split into several requests. Alert subscriptions are cached (`crowd-alerts/list`) and updated after subscribe and unsubscribe |
| `CrowdContributionRepository` | `NetworkCrowdContributionRepository` | `POST /crowds/observations` | Never cached. Sends nothing without the local consent flag or a session; drops fixes older than 10 minutes; batches of 20 (ADR-A281) |
| `LocalAwarenessRepository` | `NetworkLocalAwarenessRepository` | `/local-awareness` (feed, post, vote, flag, delete) | First feed page cached per area and category filter. `tip(id)` from loaded or cached pages, expired tips `NotFound` (CC-21). `post` passes the caller's `Idempotency-Key` (generated when null). Votes update the loaded tip; delete drops cached feeds |
| `FootprintRepository` | `NetworkFootprintRepository` | `/footprints`, `/footprints/community`, `/footprints/community/summary`, reactions, `GET /creators/rewards` | Community first page cached per scope and sort; summaries per destination; my first page; wallet first page (`rewards/first`). `communityFootprint(id)` from loaded or cached pages (CC-22). `create` passes the `Idempotency-Key`; create/update/delete drop my pages, summaries and rewards |
| `MapRegionRepository` | `NetworkMapRegionRepository` | `/maps/regions`, `/maps/regions/{id}`, `/maps/regions/{id}/manifest`, `/maps/terrain/manifest` | Region search first page (without bbox) and region details cached. Manifests never cached (signed URLs) |
| `OfflineManifestSource` (`:core:maps`) | `ApiOfflineManifestSource` | `GET /maps/regions/{id}/manifest` | A fresh manifest on every call, for expired signed URLs; mapped to `OfflinePackageManifest` (ADR-A278) |
| `WishlistRepository` | `OfflineFirstWishlistRepository` | `GET /wishlist?since=`, `PUT/DELETE /wishlist/{id}` | Offline-first in Room (`wishlist_items` + `pending_mutations`). `add`/`remove` work offline (need a session) and queue one intent per destination with an idempotency key, which is not sent because the contract declares none. `sync()` replays, then applies the `since` delta with tombstones (ADR-A274). Background sync: ADR-A275 |
| `NotificationRepository` | `CachedNotificationRepository` | `/notifications`, `/notifications/{id}/read`, `/notifications/read-all`, `/notifications/preferences`, `/devices/push-token` | Inbox merged into Room; offline first page from Room, stale. Unread count = server `unread_count` minus unsent local reads. `markRead` is queued when offline. Preferences cached (`notification-prefs/me`) (ADR-A277) |
| `ProfileRepository` | `NetworkProfileRepository` | `/me`, `/me/preferences`, `/me/consents/{purpose}`, `/me/export`, `/me/delete` | `observeProfile` follows the cached `/me`. `syncPreferences` sends theme and appearance only. Local contribution consent follows the server (revoked first). Export never cached. Photo upload `NotConfigured("profile_photo_upload")` (ADR-A279) |
| `SupportRepository` | `NetworkSupportRepository` | `POST /support`, `GET /support/contact` | Contact cached (`support/contact`); submit passes the `Idempotency-Key` |
| `PlansRepository` | `NetworkPlansRepository` | `GET /plans` | Cached per market for display only |
| `PurchaseRepository` | `NetworkPurchaseRepository` | `POST /billing/verify` | Never cached; grants nothing locally. The caller refreshes `PlusGate` (ADR-A280) |
| `CreatorRepository` | `NetworkCreatorRepository` | `/creators/me`, `/creators/applications`, `â€¦/withdraw`, `/creators/referrals`, `/creators/rewards` | `me`, applications, referrals and rewards first pages cached. `dashboard()` composes the three reads (referrals only for creators; a `403` means none) and carries the oldest part's freshness |

Integration hooks for the coordinator (not wired on this branch): `DataSync.start()` from `RovaApplication.onCreate()`, `DataSync.onSignedIn()` after sign-in, and `DataCleanup.onSignedOut()` / `onAccountDeleted()` from Lane C-session's cleanup hook (ADR-A273, ADR-A275).

## Screens

_Feature lanes add one section per screen using this template:_

```
### <Screen> (`<Route>`)
- Endpoints: METHOD /path (purpose)
- Required response fields: ...
- Request fields sent: ...
- Auth / entitlement: Public | Account | Plus:<FEATURE>
- States handled: loading, content, empty, offline (cached?), stale, permission denied, session expired, not configured, error
- Caching: none | Room table <name> (TTL / freshness rule) | DataStore
- Integration status: see INTEGRATION_MATRIX.md
```

### Explore home (`ExploreRoute`) â€” Agent 2, 2026-12-18
- Endpoints: GET /explore (sections, `place`, `hidden_gems`, freshness) via `ExploreRepository.explore(area)`; GET /explore/hidden-gems (first item for the hero, Plus users only) via `HiddenGemsRepository.hiddenGems(area)`; GET /entitlements through `PlusGate.access(HIDDEN_GEMS)`.
- Required response fields: `sections[].key/title/items[]` (`DestinationSummary.name`, `place.name`, `primary_photo` + `attribution.text`, `crowd`), `place.id/name`, `freshness`. Optional (0.6.0): the Hidden Gems page `attributions` credit the featured gem (`ExploreUiState.featuredAttributions`); without them the static OSM line is shown.
- Request fields sent: `place_id` (manual area) or `lat`/`lon` (device fix from `LocationProvider`; the demo build returns the labelled simulated Palolem fix). With `AreaSelection.None` and no fix nothing is sent and the "Choose area" CTA opens `SearchRoute("area")`.
- Auth / entitlement: Public; hero content Plus:HIDDEN_GEMS (free and signed-out users get the blank teaser and `PlusUpgradeRoute("HIDDEN_GEMS")`).
- States handled: loading (skeleton), content, empty sections hidden, offline (cached feed with banner), stale (banner), no area (`location_required` or no fix), not configured, error; pull-to-refresh.
- Caching: repository read-through cache (C-impl); the ViewModel keeps the last content for the offline banner.
- Integration status: see INTEGRATION_MATRIX.md

### Search (`SearchRoute`) â€” Agent 2, 2026-12-18
- Endpoints: GET /search via `SearchRepository.search(query, near = null, cursor, type)`.
- Required response fields: `items[].type`, `destination.id`, `place {id, name, admin_name}`, `location`, `next_cursor`. Optional (0.6.0): `attributions` of every loaded page (merged in `SearchResults.attributions`) for the list credit; without them the static OSM line is shown.
- Request fields sent: `q` (2â€“100 chars, 300 ms debounce, stale requests cancelled), `type=destination` or `type=place`, `cursor`. Never `lat`/`lon` (no GPS request).
- Auth / entitlement: Public
- States handled: idle, loading, content, empty, offline, not configured, error; page-load failure keeps loaded rows.
- Caching: none in the ViewModel; query kept in `SavedStateHandle`.
- Integration status: see INTEGRATION_MATRIX.md

### Destination details (`DestinationRoute`) â€” Agent 2, 2026-12-18
- Endpoints: GET /destinations/{id} via `DestinationRepository.observeDestination`/`refresh`; PUT/DELETE /wishlist/{destination_id} via `WishlistRepository.add`/`remove` (+ `observeIsWishlisted`).
- Required response fields: `name`, `place.name`, `description` (nullable, card hidden), `description_attribution`, `photos[]`/`primary_photo` with `attribution`, `provenance.text`, `opening_hours` (unknown unless `verified` with `weekly[]`), `crowd` (`status`, `level`, `basis`, `as_of`, `valid_until`, `reason`), `related[]`, `navigation.geo_uri`. Optional (0.6.0): `attributions` (other sources shown on the page under the provenance credit, OpenStreetMap once) and `license_notice` / `database_url` of the provenance or `attributions` (shown in the "Place information" dialog; `database_url` linked only when it is an http(s) URL).
- Request fields sent: destination id only.
- Auth / entitlement: Public; wishlist needs Account (signed-out users get a sign-in prompt and no request is sent).
- States handled: loading, content, offline (cached detail), not found / error, session expired, not configured; crowd unavailable (never shown as a level), crowd simulated (labelled), crowd stale (as-of).
- Caching: repository cache; wishlist is offline-first in `:core:data`.
- Integration status: see INTEGRATION_MATRIX.md

### Name setup (`SetupNameRoute`) â€” Agent 1 (batch 2), 2026-12-18
- Endpoints: GET /me via `ProfileRepository.observeProfile()` (cache) with `refreshProfile()` fallback for the pre-fill; PATCH /me `{display_name}` via `updateDisplayName`.
- Required response fields: `Me.display_name`, `Me.setup_required` (cleared by the server once the name is set; read by the start gate).
- Request fields sent: `display_name`, trimmed, 1â€“60 characters, no control characters (checked on the client before sending).
- Auth / entitlement: Account
- States handled: pre-filled, empty (Continue disabled), too long, server `422` field error (server message or interim copy), saving, offline (error, Continue retries; no pending `/me` queue), other failure, session expired (`replaceAll(SignInRoute)`).
- Caching: none in the ViewModel; typed value kept in `SavedStateHandle`. Step flag `nameConfirmed` in DataStore.
- Integration status: see INTEGRATION_MATRIX.md

### Theme setup (`SetupThemeRoute`) â€” Agent 1 (batch 2), 2026-12-18
- Endpoints: PATCH /me/preferences via `ProfileRepository.syncPreferences` on Continue (best effort, 5 s cap).
- Required response fields: none read on this screen.
- Request fields sent: `travel_theme` and `appearance` (what `syncPreferences` sends). Consent is not sent here.
- Auth / entitlement: Account
- States handled: preselected current theme, selected (applied immediately through `UserPreferencesRepository.setVisualTheme`), continuing; offline or failed sync does not block.
- Caching: DataStore (`visualTheme`, step flag `themeChosen`).
- Integration status: see INTEGRATION_MATRIX.md

### Permission setup (`SetupPermissionsRoute`) â€” Agent 1 (batch 2), 2026-12-18
- Endpoints: PUT /me/consents/location_contribution via `ProfileRepository.setConsent(LOCATION_CONTRIBUTION, granted, PENDING_POLICY_VERSION)` only when the user flips the crowd-contribution switch; PATCH /me `{onboarding_completed: true}` via `completeOnboarding()` on finish (best effort, 5 s cap).
- Required response fields: none read on this screen.
- Request fields sent: `granted`, `policy_version` = `"pending-b13"` (constant `PENDING_POLICY_VERSION`, pending B-13).
- Auth / entitlement: Account
- States handled: location not asked / granted precise / approximate only / denied / permanently denied (Settings link) / revoked; notifications not asked / granted / denied (Settings link) / not applicable below API 33 (shown as allowed); consent off by default, saving, offline or failed (switch keeps the confirmed value); finishing. Denying anything never blocks setup.
- Caching: DataStore (`crowdContributionConsent` after a successful PUT, step flag `permissionsExplained`).

### Quiet Nearby tab (`QuietNearbyRoute`) â€” Agent 2 (batch 2), 2026-12-18
- Endpoints: GET /explore (`sections[key = nearby_favourites]`: item 0 is the interim hero, A-INV-12; items 1â€¦ are Nearby Favourites) via `ExploreRepository.explore(area)`; GET /quiet-nearby?destination_id={hero} (or the area point when there is no hero) via `CrowdRepository.quietNearby(area, heroId)`; GET /destinations/{id} for each shown alternative without a credited photo (`DestinationRepository.observeDestination`, CC-20); PUT/DELETE /wishlist/{destination_id} via `WishlistRepository` (+ `observeWishlist`); GET/POST /crowd-alerts and DELETE /crowd-alerts/{id} via `observeAlertSubscriptions`/`subscribeAlert(id, LOW)`/`unsubscribeAlert`.
- Required response fields: `DestinationSummary {id, name, place.name/admin_name, location, distance_m, primary_photo + attribution, crowd}`; `QuietNearbyResponse {origin_destination_id, origin_crowd, alternatives[] {destination_id, name, crowd, verification, reasons[].text, distance_m, distance_from_origin_m, primary_photo_url}, availability}`; `CrowdCondition {status, level, basis, confidence, as_of, valid_until, reason}`; `AlertSubscription {id, destination_id, trigger_level}`.
- Request fields sent: `place_id` (saved manual area) or `lat`/`lon` (`LocationProvider` fix; the demo build's simulated Palolem fix is labelled "Simulated demo location"); `destination_id` for /quiet-nearby; `AlertCreate {destination_id, trigger_level = low}`. With no saved area and no fix nothing is sent and "Choose area" opens `SearchRoute("area")`.
- Display rules: hero badge uses `origin_crowd` when it belongs to the hero; `basis = simulated` labelled "Simulated"; confidence and as-of shown; unavailable crowd shows "Crowd data unavailable" (+ known reason), never a level or "quiet". No percentages, travel minutes or "NN% less crowded" (CC-11). Alternative labels follow `verification`: `verified_quieter` â†’ "Quieter Alternative" (only label that may carry the `less_crowded` reason), `verified_low` â†’ "Low crowd now", `unverified` (or a verified flag without usable evidence) â†’ "Nearby option, crowd not verified". Photos only with their credit, otherwise `PhotoUnavailable`. Best-time stat not shown on the tab (Plus value lives in Crowd insights). Venue credit (0.7.0): `QuietNearbyContent.attributions`, the `/explore` sources plus the `/quiet-nearby` `attributions` of the shown page, OpenStreetMap once; the static "Venue data © OpenStreetMap contributors" line when both are empty.
- Auth / entitlement: Public; bookmark and crowd alert need Account (alert toggle hidden when signed out; `403 consent_required` shows "Crowd alerts need your consentâ€¦"; an alert list that cannot be loaded disables the toggle).
- States handled: loading (skeleton), content, empty (no places and no alternatives), no area, offline (cached content with banner), stale (banner), session expired, not configured, error; alternatives `unverified_only`/`no_candidates`/request failure each have their own note; pull-to-refresh.
- Caching: repository caches (explore, destination detail, crowd-alert list); wishlist offline-first. Mountain theme uses the same layout through theme tokens.
- Integration status: see INTEGRATION_MATRIX.md

### Crowd insights (`CrowdInsightsRoute`) â€” Agent 2 (batch 2), 2026-12-18
- Presentation: dialog destination drawn as a bottom sheet (scrim, handle, Close) over the screen that opened it.
- Endpoints: GET /destinations/{id} (name, `opening_hours.timezone`, cached crowd); GET /crowds/conditions?destination_id= (current crowd, free) via `CrowdRepository.conditions`; GET /crowds/predictions?destination_id=&day=today|tomorrow (Plus) via `CrowdRepository.forecast`; GET /entitlements through `PlusGate.access(CROWD_PREDICTIONS)`.
- Required response fields: `PredictionResponse {status, reason, windows[] {window_start, level}, best_time {start, end}}`; `CrowdCondition` as above.
- Request fields sent: `destination_id`, `day` (selected day kept in `SavedStateHandle`). No prediction request unless the gate says Granted.
- Auth / entitlement: current crowd Public; forecast Plus:CROWD_PREDICTIONS. Locked or signed-out â†’ compact prompt â†’ `PlusUpgradeRoute("CROWD_PREDICTIONS")`. A server `403 plus_required` while the gate says Granted locks the slot, triggers `PlusGate.refresh()` and stops re-requesting until Retry. Offline-expired / unknown access ask to go online (no paywall).
- States handled: place loading/content/not found/offline/error; forecast checking, locked, loading, available (bars by level only, no invented intensities, times in the destination time zone or the device zone), `unavailable` with reason (`insufficient_history`, `failed_validation`, other), offline, session expired, error with retry.
- Caching: destination detail from the repository cache; forecasts are not cached.
- Integration status: see INTEGRATION_MATRIX.md
## Offline Maps library, storage (`OfflineMapsRoute`, `OfflineStorageRoute`) - Agent 1 batch 3

- Data: `OfflineRegionManager.observePackages()` (local Room only, works offline), `availableStorageBytes()`, `delete` (after a confirmation dialog), `pause`/`resume`/`cancel`/`retry`.
- Update: `OfflineManifestSource.fetchManifest(regionId)` (`GET /maps/regions/{id}/manifest`, user) then `OfflineRegionManager.download`.
- States: Empty (no packages), Content; notices for enqueued, already present, low storage, manifest failure.

## Offline region search (`OfflineSearchRoute`) - Agent 1 batch 3

- `MapRegionRepository.regions(q)` -> `GET /maps/regions?q=` (public), debounced 300 ms. Name search only: no location request and no `bbox`.
- Shows `name` and the `basemap_2d` `PackageSummary.size_bytes`; regions without a 2D package say so.
- States: idle, loading, results, no results, offline/error through `UiStateContent`.

## Offline region selection and download (`OfflineRegionRoute`) - Agent 1 batch 3

- `MapRegionRepository.region(id)` -> `GET /maps/regions/{id}`: `boundary` GeoJSON drawn on `RovaMap` (ConfiguredOnline basemap); when null, the `bounds` rectangle with a "boundary not available" note. `boundary_attribution` shown when present.
- Estimated size = `PackageSummary.size_bytes` of the `basemap_2d` package. Download disabled without one.
- Download: signed out -> sign-in prompt (`SignInRoute`), no request. Signed in -> `fetchManifest` -> `OfflineRegionManager.download`; `InsufficientStorage` -> low-storage notice; `AlreadyPresent` and any running package -> no second request.
- Progress from `observePackage(regionId)`: real `bytesDownloaded / totalBytes`, pause/resume/cancel/retry.
- Not built: map-tap selection for `regionId = null`, 3D Plus toggle.

## Offline viewer (`OfflineViewerRoute`) - Agent 1 batch 3

- `OfflineRegionManager.installedPackage(regionId)`; null (not installed, or tiles file missing) -> honest error with a Download action. No online fallback.
- `RovaMap(MapSource.OfflinePackageSource(regionId))`: local `pmtiles://file://` style with no network; attribution overlay from the package.
- Location dot only while `LocationPermissionController.state` is Granted (`LocationProvider.locationUpdates()`); nothing is requested from this screen.
- States "offline map only, no turn-by-turn routing" (`offline_routing: false`).

### Profile (`ProfileRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET /me via `ProfileRepository.observeProfile`/`refreshProfile`; GET /footprints (first page, count shown only when `next_cursor` is null because `FootprintPage` has no total, CC-17) via `FootprintRepository.mine`; GET /entitlements through `PlusGate.entitlements` (banner copy); POST /auth/logout via `SessionRepository.logout`. Saved-places count comes from the Room wishlist (`WishlistRepository.observeWishlist`).
- Required response fields: `display_name`, `email`; `tier`.
- Request fields sent: none.
- Auth / entitlement: Account
- States handled: loading, content, offline (cached `Me` with banner; sign out still clears local credentials), session expired (sign-in â†’ `SignInRoute` via `replaceAll`), error. Avatar is initials only (no photo field, B-18).
- Caching: repository cache for `Me`; Room for the wishlist count.
- Integration status: see INTEGRATION_MATRIX.md

### Edit profile (`EditProfileRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: PATCH /me {display_name} via `ProfileRepository.updateDisplayName`.
- Required response fields: `display_name`, `email` (shown masked: first three characters + "***@domain").
- Request fields sent: `display_name` (trimmed, 1â€“60 characters; save disabled when unchanged or invalid).
- Auth / entitlement: Account
- States handled: loading, saving, 422 field error (`display_name` field error or message), offline, session expired, error. No photo control (B-18). Draft kept in `SavedStateHandle`.
- Caching: none in the ViewModel.
- Integration status: see INTEGRATION_MATRIX.md
### Wishlist (`WishlistRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET /wishlist?since= via `WishlistRepository.sync` (best effort on open and retry); DELETE /wishlist/{destination_id} via `remove` (optimistic, queued offline); PUT /wishlist/{destination_id} via `add` for Undo (idempotent).
- Required response fields: `destination.id`, `name`, `place.name` (`regionName`), `primary_photo` (+ `attribution.text`), `pendingSync` (local).
- Request fields sent: destination id only. Search filters the Room copy by name and place (no server search parameter).
- Auth / entitlement: Account
- States handled: loading (skeleton), content (2-column grid, pending-sync marker with icon and text), empty (INV-SYS-03 copy), no search matches, offline (Room copy with banner), sync failed (banner), session expired (sign in when nothing is cached).
- Caching: Room through `observeWishlist` (offline-first in `:core:data`); query in `SavedStateHandle`.
- Integration status: see INTEGRATION_MATRIX.md
### Notifications inbox (`NotificationsRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET /notifications?cursor= via `NotificationRepository.inbox` (first page, then "Load older" with `next_cursor`); POST /notifications/{id}/read via `markRead` (on tap, unread only); POST /notifications/read-all via `markAllRead`.
- Required response fields: `id`, `type` (icon), `title`, `body`, `created_at` (Today / Earlier by local date; time today, "Yesterday", else medium date), `read_at`, `deep_link`, `next_cursor`.
- Request fields sent: `cursor`.
- Auth / entitlement: Account
- States handled: loading, content, empty, offline (cached items with banner, or offline state), session expired, error; load-more failure keeps loaded rows. A tap marks read, then navigates only when `DeepLinks.parse(deep_link)` returns a route; otherwise a snackbar and the user stays on the inbox. Notification permission denied (Android 13+) or disabled: banner with "Open system settings" (`ACTION_APP_NOTIFICATION_SETTINGS`), re-checked on resume; the inbox keeps working (push is skipped in the demo).
- Caching: repository (`CachedNotificationRepository`).
- Integration status: see INTEGRATION_MATRIX.md

### Notification preferences (`NotificationPreferencesRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET/PATCH /notifications/preferences via `preferences`/`updatePreferences` (full desired state); GET /crowd-alerts via `CrowdRepository.observeAlertSubscriptions`; DELETE /crowd-alerts/{id} via `unsubscribeAlert`.
- Required response fields: `push_enabled`, `crowd_alerts`, `community_activity`, `creator_updates`, `subscription_updates`, `quiet_hours_start/end`, `timezone`; alert `destination_name`, `trigger_level`.
- Request fields sent: every `NotificationPrefs` field; quiet hours and time zone are sent back unchanged (no editor drawn; shown read-only when set).
- Auth / entitlement: Account
- States handled: loading, content, optimistic toggle reverted on failure (snackbar), offline, session expired, error; permission denied/disabled banner; empty alert list.
- Caching: none in the ViewModel.
- Integration status: see INTEGRATION_MATRIX.md
### Settings and Privacy (`SettingsRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: PATCH /me/preferences {travel_theme, appearance} via `ProfileRepository.syncPreferences` (best effort, 5 s timeout, after the local DataStore write); POST /auth/logout via `SessionRepository.logout`; GET /entitlements through `PlusGate.entitlements` (Manage subscription â†’ `SubscriptionRoute` for Plus, `PlusPlansRoute` otherwise).
- Required response fields: none beyond the synced preferences.
- Request fields sent: `travel_theme`, `appearance`.
- Auth / entitlement: Account
- States handled: theme/appearance apply at once and stay applied offline or on sync failure; privacy policy row shows "Not configured yet" (A-INV-01, B-13); replay intro (`resetIntro` â†’ `IntroRoute`); links to `NotificationPreferencesRoute`, `PrivacyRoute` (also Delete account), `OfflineStorageRoute`, system app details (location). App version from `AppConfig.versionName`. Demo section only when `Optional<DemoControls>` is present: dataset label, simulated-location switch, reset with confirmation â†’ `resetDemoData` â†’ `replaceAll(SignInRoute)` (reset revokes sessions).
- Caching: DataStore (`UserPreferencesRepository`).
- Integration status: see INTEGRATION_MATRIX.md

### Privacy (`PrivacyRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET /me (consents) via `refreshProfile`; PUT /me/consents/{purpose} via `setConsent` (all four purposes, revocable; `location_contribution` also updates the local DataStore copy); GET /me/export via `exportData`; POST /me/delete via `deleteAccount`, then `SessionRepository.onAccountDeleted` â†’ `replaceAll(SignInRoute)`.
- Required response fields: `consents[] {purpose, granted, policy_version}`; export `generated_at` + `data` (JSON text); deletion `subscription_notice`.
- Request fields sent: `granted`, `policy_version` (interim `pending-b13` when granting, as setup does; revocation reuses the stored version, B-13); `{"confirm": "DELETE"}` (repository).
- Auth / entitlement: Account
- States handled: loading, content, offline (cached consents read-only), session expired, error; consent failure keeps the server state with a snackbar; export summary (date, size) and share through a FileProvider (`${applicationId}.rova.dataexport`, cache `exports/`); deletion always behind a confirmation dialog; `subscription_notice` shown before sign-in.
- Caching: none in the ViewModel.
- Integration status: see INTEGRATION_MATRIX.md
### Help and Support (`HelpSupportRoute`) â€” Agent 2 (batch 3), 2026-12-18
- Endpoints: GET /support/contact via `SupportRepository.contact` (public); POST /support via `submit` (stable idempotency key per unchanged draft, kept in `SavedStateHandle`).
- Required response fields: `support_email`, `travel_agency_email` (null = "not configured", B-06), `help_topics[]` (shown as plain rows, filtered locally; no answers in the contract, CC-17); `SupportCreated.id`.
- Request fields sent: `category`, `subject` (3â€“120), `message` (10â€“4000), `contact_email` (only asked for when signed out), `app_version`.
- Auth / entitlement: Public (form works signed in or out).
- States handled: loading, content, offline / error with retry, support email or travel agency email not configured (disabled button / text), form validation, sending, sent (reference id), offline, rate limited, failed. Travel agencies are offered an email address only. Version line "ROVA v{versionName} (Android)" from `AppConfig`.
- Caching: none.
- Integration status: see INTEGRATION_MATRIX.md

### Local Awareness feed (`LocalAwarenessRoute`) â€” Agent 1 (batch 4), 2026-12-18
- Endpoints: GET /local-awareness via `LocalAwarenessRepository.feed(area, categories, cursor)`; PUT /local-awareness/{id}/vote via `vote`; DELETE /local-awareness/{id}/vote via `removeVote`; POST /local-awareness via `post` (post-a-tip sheet); PUT /me/consents/community_sharing via `ProfileRepository.setConsent`.
- Required response fields: `categories[] {code, label}` (filter menu; unknown codes not offered), `items[]` (`id`, `category_label`, `title`, `photo_url` (null â†’ `PhotoUnavailable`), `author.display_name` (initials), `votes {up, down, my_vote}`, `is_mine`, `valid_until`), `next_cursor`, `freshness`.
- Request fields sent: `place_id` (route `placeId` or manual area) or `lat`/`lon` (device fix), one `category` or none, `cursor`. Vote `{value: 1 | -1}`. Post: `category`, `title` (3â€“60), `body` (3â€“280), `location_label` (2â€“80), `lat`/`lon` = `current_lat`/`current_lon` (current fix), `current_accuracy_m` (â‰¤ 500), `place_id` when known, `Idempotency-Key` per draft. No `photo_upload_id` (not in `LocalAwarenessTipDraft`).
- Auth / entitlement: public+ feed; votes and posting need Account; posting needs `community_sharing` consent. No Plus gate, no item limit, no refresh gate (A-LA-01).
- States handled: loading (skeleton cards), content, empty, filtered empty (clear filter), no area (Choose area), offline / stale (cached first page with as-of banner), session expired, not configured, error; vote failure revert, own tip, removed tip (404), sign in required; post: sign in, consent prompt, field validation, permission/services/accuracy problems, `location_not_verified`, `consent_required` (prompt again), rate limited, offline.
- Caching: repository first-page cache per area and category; the client drops items past `valid_until`.
- Integration status: see INTEGRATION_MATRIX.md

### Local Awareness tip (`LocalAwarenessDetailRoute`) â€” Agent 1 (batch 4), 2026-12-18
- Endpoints: `LocalAwarenessRepository.tip(id)` (loaded pages only, CC-21); PUT/DELETE /local-awareness/{id}/vote; POST /local-awareness/{id}/flags via `flag(reason)`; DELETE /local-awareness/{id} via `delete` (own tips).
- Required response fields: `category_label`, `title`, `location_label`, `created_at`, `body`, `author.display_name`, `location_verified`, `votes`, `is_mine`, `valid_until`.
- Request fields sent: vote value; flag `reason` (`inaccurate`, `outdated`, `offensive`, `spam`, `personal_info`, `other`).
- Auth / entitlement: public view; vote, report and delete need Account.
- States handled: tip not cached (not found, never a fabricated card), voting, reported, deleting (confirm dialog), removed by moderation (closes), session expired â†’ sign in, offline / failure notices.
- Caching: none beyond the repository index.

### ROVA Plus popups (`PlusUpgradeRoute`, `PlusPlansRoute`, `TripPassRoute`) â€” Agent 2 (batch 4), 2026-12-18
- Endpoints: GET /plans via `PlansRepository.catalog()` (no market argument: the server decides, matching the catalogue `SimulatedBillingChannel` reads; no IN/INTL switch because plus.md has none); POST /billing/verify via `PurchaseRepository.verify(kind, productId, purchaseToken, idempotencyKey, provider)`; GET /entitlements via `PlusGate.refresh()` after every verification.
- Required response fields: `plans[].code/kind/price{amount_minor,currency}/min_units/max_units/purchasable/unavailable_reason/provider_products[{provider,product_id}]`, `billing_account_id` (used by the store channel); `VerifyPurchaseResponse.result` (granted / already_processed / pending / not_entitled), `entitlements.tier/features/plus_until/simulated`.
- Request fields sent: `provider` (`demo` when `BillingChannel.kind` is SIMULATED, `google_play` when PLAY), `kind` (`subscription` or `trip_pass`), `product_id` from the plan's provider product for that provider, `purchase_token` from the store event, `Idempotency-Key` (new UUID per purchase event; reused only when re-verifying the same token after offline/5xx/429 or session expiry). Trip Pass quantity = stepper days (min `min_units`, fallback 3; no maximum unless `max_units`).
- Auth / entitlement: Account (signed-out users get a sign-in action). Nothing unlocks from a store event: only a granted/already_processed result whose entitlements are Plus shows success, and the period shown is `plus_until`.
- States handled: plans loading, offline, error with retry, empty, no Trip Pass for the market, plan not purchasable, store not configured (LIVE `BillingChannel` NONE, missing provider product, or `PurchaseLaunchResult.NotConfigured`), in progress, cancelled (silent), pending (store or server), success (with simulated label), "Payment unsuccessful" (store failure, not_entitled, 403/409/422 such as `purchase_not_found`; Try again relaunches the store), transient failure (Try again re-verifies the kept token), `422 trip_pass_duration_invalid` (inline duration message), session expired (sign in, then verify again), restore result (restored / nothing / not available / failed).
- Caching: none in the feature (the repository caches `/plans`).
- Integration status: see INTEGRATION_MATRIX.md

### Your subscription (`SubscriptionRoute`) â€” Agent 2 (batch 4), 2026-12-18
- Endpoints: GET /entitlements via `PlusGate.refresh()`; GET /plans via `PlansRepository.catalog()` for the plan line.
- Required response fields: `plus_until`, `simulated`, `entitlements[].source/status/auto_renewing/plan_code`; `plans[].code/kind/price`.
- Request fields sent: none.
- Auth / entitlement: Account.
- States handled: loading, content (Active and other status labels, Monthly price line, Trip pass / creator / support grant lines, next billing date only when auto-renewing, otherwise "until"), not Plus ("See plans"), offline with cached entitlements, session expired, error. Google Play "Manage subscription" and "Billing history" links appear only for Play purchases.
- Caching: `PlusGate.entitlements` when offline.
- Integration status: see INTEGRATION_MATRIX.md

### Hidden Gems (`HiddenGemsRoute`) â€” Agent 2 (batch 4), 2026-12-18
- Endpoints: GET /explore/hidden-gems via `HiddenGemsRepository.hiddenGems(area, cursor)`; GET /entitlements via `PlusGate.access(HIDDEN_GEMS)` and `refresh()`.
- Required response fields: `items[].id/name/distance_m/primary_photo{url,alt_text,attribution.text}`, `next_cursor`.
- Request fields sent: manual area (`UserPreferencesRepository.areaSelection`) or the permitted device location (`LocationProvider`); cursor for the next page.
- Auth / entitlement: Plus (HIDDEN_GEMS). The request is sent only when the gate grants access.
- States handled: checking, locked (upgrade popup opened once, locked message with "See ROVA Plus"), server `403 plus_required` (locks, clears gems, refreshes entitlements), signed out, offline proof expired, unknown, no area, loading, empty, content with load more, error with retry. Gems open `DestinationRoute`.
- Venue credit: `VenueDataCredit` below the action row with the page `attributions` (0.6.0, merged over loaded pages, cleared when access ends); the static OSM line when the server sent none. Gem photos: shown only when the photo carries a credit (CC-20, A-INV-04), otherwise `PhotoUnavailable`; the front card has the same info button as the destination photo pager, opening the attribution and licence (`PhotoCreditButton`, tag `hidden-gems-photo-credit`).
- Caching: none in the feature; cached gems are not shown after access ends.
- Integration status: see INTEGRATION_MATRIX.md

### Creator Program (`CreatorProgramRoute`, `CreatorApplicationRoute`, `CreatorDashboardRoute`) â€” Agent 2 (batch 4), 2026-12-18
- Endpoints: GET /creators/me via `CreatorRepository.overview()`; POST /creators/applications via `apply(draft, idempotencyKey)`; POST /creators/applications/{id}/withdraw via `withdraw`; dashboard via `dashboard()` (composed from /creators/me, /creators/referrals, /creators/rewards).
- Required response fields: `application_status`, `application.id`, `creator.status/referral_code/plus_included`, `programme.capacity/is_full/terms_version/terms_url/trip_threshold`; dashboard `verifiedReferrals`, `pendingReferrals`, `activePayingSubscribers`, `tripEligibilityThreshold`, `remainingToThreshold`, `tripEligibleForReview`, `points`.
- Request fields sent: `full_name` (2â€“120), `contact_email`, `instagram_handle` / `x_handle` (`^@?[A-Za-z0-9._]{1,30}$` or an instagram.com / x.com / twitter.com profile URL; at least one), `audience_range`, `accepted_terms_version` (from `programme.terms_version`), `Idempotency-Key` (kept per unchanged draft).
- Auth / entitlement: Account; dashboard for creators (`403 not_a_creator` returns to the programme page).
- States handled: programme loading/offline/error; apply, pending (withdraw), rejected (apply again; server decides), withdrawn, approved active (opens the dashboard), suspended/revoked; terms not published (Apply disabled, `503 creator_terms_not_published` explained, submit disabled); programme full; form validation and server field errors; `409 application_exists` / `already_creator` / `creator_capacity_reached`; `422 terms_version_mismatch` (reload terms, re-accept); offline. Dashboard: paid subscribers / threshold with progress bar, "{n} to go", "Eligible for review. Nothing is booked or paid automatically.", referral code copy and share (code only, no link: A-LINK-01), joined, paid conversions, points.
- Caching: repository caches.
- Integration status: see INTEGRATION_MATRIX.md
