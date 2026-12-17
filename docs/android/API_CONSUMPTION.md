# API consumption (Android)

Owner: Kiro Local (Lane C maintains the shared sections, and feature lanes fill in their screen sections). For each screen this file lists the endpoints it calls, the request and response fields it needs from the backend, auth and subscription requirements, the states it handles and its caching behaviour.

**Pinned contract:** `contracts/openapi.yaml` version **0.2.0**, SHA-256 `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640` (Kiro Cloud, `backend/initial` @ `f421d54`). Pin file: `android/contract/CONTRACT_PIN`. The typed client in `:core:network` passes the conformance tests against it (2026-12-17), but **no real API test has been run**.

**Both modes use this contract.** In DEMO mode the in-app demo backend answers the same paths and schemas (ADR-A013).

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
| Errors | `{code, message, request_id, field_errors}` (and FastAPI's `{detail: [...]}`) → `RovaError`. 400/409/422 → `Validation(message, fieldErrors, code, requestId, httpStatus)`. 401 → `SessionExpired`, except the sign-in `id_token` codes → `Forbidden(code)`. 403 → `Forbidden(code)`. 404 → `NotFound`. 429 → `RateLimited(Retry-After)`. 503 `<dependency>_not_configured` → `NotConfigured("<dependency>")`, e.g. `google_sign_in`, `billing`; `creator_terms_not_published` → `NotConfigured("creator_terms")`. Other 5xx → `Server(status, code, message, requestId)`. `IOException` → `Offline`. An undecodable body → `Unknown`. |
| Request IDs | Each call sends `X-Request-ID` (UUID), shared by its retries. The echoed header is recorded in `RequestIdTracker.lastRequestId`; error results carry `request_id` from the body, or the header as a fallback. |
| Idempotency | Only the five operations that declare `Idempotency-Key` (`@Idempotent`): `POST /local-awareness`, `/footprints`, `/support`, `/billing/verify`, `/creators/applications`. The key is added once per logical call, in an application interceptor, so OkHttp and auth retries reuse it. A caller-supplied key, for example from a pending-mutation queue, is never replaced. `PUT`/`DELETE` wishlist calls are idempotent by design and get no key. |
| IDs / time / geo / money | Opaque UUID strings. UTC ISO 8601 → `Instant` (dates → `LocalDate`). WGS84 lat/lon; `BBox` → `GeoBounds`; the `bbox` query is `min_lon,min_lat,max_lon,max_lat`. Money is integer minor units plus an ISO 4217 currency. |
| Location in queries | Never assumed: `AreaSelection.None` fails with `Validation(code = "location_required")` without a request. Discovery queries round device coordinates to 3 decimals (about 110 m). A manual area sends `place_id` where accepted, otherwise its centre. Verification payloads (footprints, tips, crowd observations) are sent unrounded and never logged. |
| Pagination | Opaque `cursor` → `next_cursor` (null or blank = end). `CursorPageDto.toPage { }` drops items that map to null. `collectAllPages` follows cursors up to a page limit and stops on a repeated cursor or the first failure. `PageLimits` holds the per-operation `limit` maxima. |
| Freshness | The contract `Freshness` becomes the domain `Freshness`: `as_of` → `asOf`, `stale_after` → `validUntil`, plus `generatedAt` and `maxAgeSeconds`. `safeApiCall` fills `DataResult.Success.freshness` for every DTO that carries `freshness`. `cacheableUntil()` = `stale_after`, or `generated_at + max_age_seconds`. Crowd conditions keep their own `as_of` / `valid_until`. |
| Crowd honesty | A missing crowd object, an `unavailable` status or an unknown status becomes `CrowdCondition.Unavailable`, never low. Requested destinations that are absent from `/crowds/conditions` are unavailable. `occupancyPercent` is always null: the contract has no denominator. `estimatedVisitors` is kept only for `observed`. |
| Logging | `RedactingHttpLogger` is a network interceptor, DEBUG builds only. It logs method, host, path, status, duration and a header allowlist. Bodies, `Authorization`, cookies, coordinates, `q`, cursors, signed URL parameters and `/maps/files/{token}` tokens are never logged. DTOs that hold tokens, coordinates or emails redact `toString()`. |
| User-Agent | `ROVA-Android/<versionName> (Android <release>)` plus `Accept: application/json`; no device model. |
| OkHttp clients | `@BaseOkHttpClient` (shared): User-Agent → X-Request-ID → Idempotency-Key → `@EnvironmentInterceptors` (last), with no bearer token. API client = base + `AuthInterceptor` inserted **before** the environment interceptors + refresh authenticator. Auth client = base + its own dispatcher. Other modules derive from the base client with `newBuilder()` (ADR-A205). |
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

All **65** app-facing operations of contract 0.2.0 (every `/api/v1` operation except `/internal/**`, `/billing/webhooks/**` and `/ingest/**`). Each has exactly one Retrofit method; `ContractConformanceTest` fails if one is missing or differs. "Audience" is the access level from `docs/backend/API_ROUTES.md`. The Plus and user checks are always made by the server. Request DTOs and response DTOs are in `com.rova.core.network.dto`.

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
| GET | `/api/v1/destinations` | `ExploreService.listDestinations` | - | DestinationPageDto | public | none (bearer sent if signed in) |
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
- `List<…Dto>` responses are top-level JSON arrays. `- (204)` means no body (`Response<Unit>`).
- `GET /api/v1/maps/files/{token}` is `@Streaming` with an optional `Range` header, the only header not declared by the contract. Manifest asset URLs may also point at object storage, which the Lane D downloader fetches directly with `@BaseOkHttpClient`.
- Query parameters: every contract query parameter has a nullable Retrofit parameter; null omits it, so the server default applies.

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
