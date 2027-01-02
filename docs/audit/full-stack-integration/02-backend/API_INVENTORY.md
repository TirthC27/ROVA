# Backend API inventory (Agent B)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Contract 0.11.0. Full per-endpoint attributes: `API_INVENTORY.json`; field-level schemas and observed payloads: `ACTUAL_DATA_CONTRACTS.json`.

## Counts

| Measure | Count |
|---|---|
| Application routes registered | 115 |
| Of which in OpenAPI (`/api/v1`) | 113 |
| Unversioned operational probes (`/healthz`, `/readyz`) | 2 |
| FastAPI built-in routes (openapi.json, docs) | 3 |
| Routers implemented but not registered | 0 |
| Classification: admin | 32 |
| Classification: depends-on-unavailable-service | 3 |
| Classification: deprecated | 1 |
| Classification: dev-only | 1 |
| Classification: implemented+registered | 73 |
| Classification: internal | 4 |
| Classification: static-response-by-default | 1 |
| Authentication: X-Service-Key | 1 |
| Authentication: bearer optional | 10 |
| Authentication: bearer required | 85 |
| Authentication: none | 19 |

All 115 application routes answered a real request in TEST-1007.

Method: routes read from the running app object (`fastapi.routing.iter_route_contexts`), OpenAPI generated from the same app, implementation read in `app/domains/*`.

## Classification meanings

- **implemented+registered**: working code path, reachable.
- **admin**: role `admin` or `reviewer`; there is no admin UI.
- **internal**: operational or machine-to-machine (health, webhook, service-key ingestion).
- **dev-only**: demo sign-in (404 in live).
- **deprecated**: `POST /crowds/observations` (503 by default).
- **static-response-by-default**: `GET /crowds/presence` returns `display_disabled` with default settings.
- **depends-on-unavailable-service**: needs BestTime, Google Play or contributor history that the default configuration does not provide.
- Placeholder or documentation-only routes: none found.

## Cross-cutting behaviour

- **Middleware**: `RequestContextMiddleware` (request id, `X-ROVA-Mode`, security headers, access log without query strings). CORS only if `ROVA_CORS_ALLOW_ORIGINS` is set.
- **Errors**: one envelope for `ApiError`, validation (422), Starlette HTTP errors and unhandled exceptions (500).
- **Auth**: HS256 access token (15 min) checked against the session row on every request; rotating refresh token (60 days).
- **Idempotency**: `Idempotency-Key` on POST /footprints, /local-awareness, /billing/verify, /creators/applications, /support; required (UUID) on /creators/rewards/orders.
- **Rate limits**: in-process fixed window (Redis if `ROVA_REDIS_URL`); per-IP limits rely on proxy headers (FINDING-1011).
- **DB sessions**: one async session per request, pool 10 + 10 overflow, `pool_pre_ping`.
- **Lifespan**: `ensure_mode` refuses to start on demo/live mismatch.
- **Workers** (`app.workers.run`): crowd_aggregate 5 min, crowd_alerts 5 min, crowd_purge 1 h, crowd_train 24 h, billing_reconcile 6 h, entitlement_expire 30 min, creator_rewards 6 h, housekeeping 1 h, besttime_housekeeping 1 h, besttime_proactive_live 30 min (no-op by default), push_send, ingest_wikidata, demo_crowd_tick (demo).

## Endpoints

### environment

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1000 | `GET /api/v1/environment` | implemented+registered | public | 200 EnvironmentInfo | - | Reports mode, contract version and demo accounts. |

### auth

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1001 | `POST /api/v1/auth/demo` | dev-only | public | 200 SignInResponse | - | Demo mode only; 404 in live. |
| API-1002 | `POST /api/v1/auth/google` | implemented+registered | public | 200 SignInResponse | - | - |
| API-1003 | `POST /api/v1/auth/refresh` | implemented+registered | public | 200 TokenPair | - | FINDING-1019. |
| API-1004 | `POST /api/v1/auth/logout` | implemented+registered | bearer | 204  | - | - |

### me

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1005 | `GET /api/v1/me` | implemented+registered | bearer | 200 Me | - | - |
| API-1006 | `PATCH /api/v1/me` | implemented+registered | bearer | 200 Me | - | No avatar, bio or username fields (FINDING-1015). |
| API-1007 | `GET /api/v1/me/preferences` | implemented+registered | bearer | 200 Preferences | - | - |
| API-1008 | `PATCH /api/v1/me/preferences` | implemented+registered | bearer | 200 Preferences | - | locale and distance_unit are stored only; the server always returns metres. |
| API-1009 | `PUT /api/v1/me/consents/{purpose}` | implemented+registered | bearer | 200 Me | - | Uploaded photos stay publicly served (FINDING-1008). |
| API-1010 | `GET /api/v1/me/export` | implemented+registered | bearer | 200 DataExport | - | Omits reward orders and uploads (FINDING-1009). |
| API-1011 | `POST /api/v1/me/delete` | implemented+registered | bearer | 200 DeleteAccountResult | - | - |
| API-1012 | `GET /api/v1/me/location-authorization` | implemented+registered | bearer | 200 LocationAuthorization | - | - |
| API-1013 | `PUT /api/v1/me/location-authorization` | implemented+registered | bearer | 200 LocationAuthorization | - | - |

### explore

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1014 | `GET /api/v1/explore` | implemented+registered | optional | 200 ExploreResponse | freshness.max_age_seconds=300 (client-side) | Sections capped at `limit`; no pagination; nearest 200 rows considered. |
| API-1015 | `GET /api/v1/explore/hidden-gems` | implemented+registered | Plus | 200 DestinationPage | cursor (base64 JSON); distance+id; max_age 300 | Hidden Gems: under development (deferred). |

### destinations

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1016 | `GET /api/v1/destinations` | implemented+registered | public | 200 DestinationPage | cursor (base64 JSON); distance+id; max_age 300 | Point or bbox (<=4 deg2) mode; category filter; no other sort. |
| API-1018 | `GET /api/v1/destinations/{destination_id}/boundary` | implemented+registered | public | 200 DestinationBoundary | - | detail=full returns unbounded geometry. |
| API-1019 | `GET /api/v1/destinations/{destination_id}` | implemented+registered | optional | 200 DestinationDetail | - | distance_m always null; related[].distance_m is from this destination (FINDING-1029). |

### geofences

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1017 | `GET /api/v1/geofences` | implemented+registered | public | 200 GeofenceCellResponse (pre-serialized bytes) | ETag + Cache-Control public max-age=86400; in-process 32 MB cell cache | Returns 304 on If-None-Match; gzip. |

### search

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1020 | `GET /api/v1/search` | implemented+registered | public | 200 SearchResponse | cursor (base64 JSON); offset (max 200) | Pages can repeat/skip results (FINDING-1012). |

### local-awareness

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1021 | `GET /api/v1/local-awareness` | implemented+registered | optional | 200 LocalAwarenessFeed | cursor (base64 JSON); created_at+id; max_age 120 | Free callers: 5 newest in area, before category filter. |
| API-1022 | `POST /api/v1/local-awareness` | implemented+registered | bearer | 201 LocalAwarenessItem | - | Idempotency-Key supported. |
| API-1023 | `PUT /api/v1/local-awareness/{report_id}/vote` | implemented+registered | bearer | 200 LocalAwarenessVotes | - | - |
| API-1024 | `DELETE /api/v1/local-awareness/{report_id}/vote` | implemented+registered | bearer | 200 LocalAwarenessVotes | - | - |
| API-1025 | `POST /api/v1/local-awareness/{report_id}/flags` | implemented+registered | bearer | 204  | - | - |
| API-1026 | `DELETE /api/v1/local-awareness/{report_id}` | implemented+registered | bearer | 204  | - | Attached photo row and public URL remain (FINDING-1008). |

### crowds

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1027 | `POST /api/v1/crowds/observations` | deprecated | bearer | 200 ObservationResult | - | Disabled by default. |
| API-1028 | `POST /api/v1/crowds/presence` | implemented+registered | bearer | 200 PresenceEventResult | - | Never feeds crowd_conditions. |
| API-1029 | `GET /api/v1/crowds/presence` | static-response-by-default | public | 200 CommunityPresence | - | Returns display_disabled unless ROVA_PRESENCE_PUBLIC_ENABLED (default false). |
| API-1030 | `GET /api/v1/crowds/conditions` | implemented+registered | optional | 200 ConditionsResponse | max_age 120; BestTime shared DB cache until end of local hour | Anonymous demand allowed (FINDING-1010). Unknown ids return 'unavailable'; bbox truncated at 500 silently. |
| API-1031 | `GET /api/v1/crowds/typical-week` | depends-on-unavailable-service | optional | 200 TypicalWeekResponse | BestTime week cached 7-14 days | status=unavailable unless BestTime is enabled and the venue is mapped. |
| API-1032 | `GET /api/v1/crowds/heatmap` | implemented+registered | public | 200 HeatmapResponse | max_age 120 | Cache only; 1000-row cap without truncation flag. |
| API-1033 | `GET /api/v1/crowds/predictions` | depends-on-unavailable-service | Plus | 200 PredictionResponse | - | Always unavailable in default live config (FINDING-1003). |

### quiet-nearby

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1034 | `GET /api/v1/quiet-nearby` | implemented+registered | optional | 200 QuietNearbyResponse | max_age 120 | No pagination (limit<=30). |

### crowd-alerts

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1035 | `GET /api/v1/crowd-alerts` | implemented+registered | bearer | 200 AlertSubscription[] | - | - |
| API-1036 | `POST /api/v1/crowd-alerts` | implemented+registered | bearer | 201 AlertSubscription | - | Alerts never fire from BestTime data (FINDING-1005). |
| API-1037 | `DELETE /api/v1/crowd-alerts/{alert_id}` | implemented+registered | bearer | 204  | - | - |

### ingest

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1038 | `POST /api/v1/ingest/crowd-readings` | internal | service key | 200 ObservationResult | - | No way to create a service key except SQL (FINDING-1017). |

### maps

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1039 | `GET /api/v1/maps/regions` | implemented+registered | public | 200 RegionPage | cursor (base64 JSON); name+id | - |
| API-1040 | `GET /api/v1/maps/regions/{region_id}` | implemented+registered | public | 200 MapRegionDetail | - | - |
| API-1041 | `GET /api/v1/maps/regions/{region_id}/manifest` | implemented+registered | bearer | 200 PackageManifest | - | Signed URLs expire (default 3600 s). |
| API-1042 | `GET /api/v1/maps/terrain/manifest` | implemented+registered | Plus | 200 TerrainManifestResponse | - | - |
| API-1043 | `GET /api/v1/maps/files/{token}` | implemented+registered | public | 200 application/octet-stream | private max-age=3600; HTTP Range | local storage backend only. |

### wishlist

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1044 | `GET /api/v1/wishlist` | implemented+registered | bearer | 200 WishlistPage | cursor (base64 JSON); updated_at+id; page 2 returns 500 (FINDING-1000) | `since` delta sync with tombstones; inactive destination -> destination null (FINDING-1028). |
| API-1045 | `PUT /api/v1/wishlist/{destination_id}` | implemented+registered | bearer | 200 WishlistEntry | - | - |
| API-1046 | `DELETE /api/v1/wishlist/{destination_id}` | implemented+registered | bearer | 204  | - | - |

### footprints

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1047 | `POST /api/v1/footprints` | implemented+registered | bearer | 201 Footprint | - | Verification ignores venue polygon (FINDING-1007). |
| API-1048 | `GET /api/v1/footprints` | implemented+registered | bearer | 200 FootprintPage | cursor (base64 JSON); created_at+id; page 2 returns 500 (FINDING-1000) | - |
| API-1049 | `PATCH /api/v1/footprints/{footprint_id}` | implemented+registered | bearer | 200 Footprint | - | - |
| API-1050 | `DELETE /api/v1/footprints/{footprint_id}` | implemented+registered | bearer | 204  | - | Photo remains publicly served (FINDING-1008). |
| API-1051 | `GET /api/v1/footprints/community` | implemented+registered | optional | 200 CommunityFootprintPage | cursor (base64 JSON); offset; max_age 120 | Anonymous (no author). |
| API-1052 | `GET /api/v1/footprints/community/summary` | implemented+registered | public | 200 CommunitySummary | - | Suppressed below 3 distinct users. |
| API-1053 | `PUT /api/v1/footprints/{footprint_id}/reactions/{kind}` | implemented+registered | bearer | 200 ReactionCounts | - | - |
| API-1054 | `DELETE /api/v1/footprints/{footprint_id}/reactions/{kind}` | implemented+registered | bearer | 200 ReactionCounts | - | - |
| API-1055 | `POST /api/v1/footprints/{footprint_id}/flags` | implemented+registered | bearer | 204  | - | - |

### media

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1056 | `POST /api/v1/media` | implemented+registered | bearer | 201 MediaOut | - | Stored on local disk regardless of storage backend (FINDING-1016). |
| API-1057 | `GET /api/v1/media/{media_id}` | implemented+registered | optional | 200 image/jpeg | public max-age=86400 once approved | Pending: owner only. |

### notifications

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1058 | `GET /api/v1/notifications` | implemented+registered | bearer | 200 NotificationPage | cursor (base64 JSON); created_at+id; page 2 returns 500 (FINDING-1000) | - |
| API-1059 | `POST /api/v1/notifications/{notification_id}/read` | implemented+registered | bearer | 204  | - | - |
| API-1060 | `POST /api/v1/notifications/read-all` | implemented+registered | bearer | 204  | - | - |
| API-1061 | `GET /api/v1/notifications/preferences` | implemented+registered | bearer | 200 NotificationPrefs | - | - |
| API-1062 | `PATCH /api/v1/notifications/preferences` | implemented+registered | bearer | 200 NotificationPrefs | - | community_activity and subscription_updates have no producers (FINDING-1027). |

### devices

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1063 | `PUT /api/v1/devices/push-token` | implemented+registered | bearer | 204  | - | - |
| API-1064 | `DELETE /api/v1/devices/push-token` | implemented+registered | bearer | 204  | - | DELETE with JSON body. |

### support

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1065 | `GET /api/v1/support/contact` | implemented+registered | public | 200 ContactInfo | - | Values from configuration; null until set. |
| API-1066 | `POST /api/v1/support` | implemented+registered | optional | 201 SupportCreated | - | No admin endpoint reads support requests (FINDING-1017). |

### plans

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1067 | `GET /api/v1/plans` | implemented+registered | optional | 200 PlansResponse | - | Without `market` signed-in users get INTL (users.market is never written). |

### entitlements

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1068 | `GET /api/v1/entitlements` | implemented+registered | bearer | 200 EntitlementsResponse | - | - |
| API-1069 | `GET /api/v1/entitlements/keys` | implemented+registered | public | 200 Jwks | - | Empty key list until a signing key is configured. |

### billing

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1070 | `POST /api/v1/billing/verify` | depends-on-unavailable-service | bearer | 200 VerifyPurchaseResponse | - | Play not configured (B-02). |
| API-1071 | `POST /api/v1/billing/webhooks/{provider}` | internal | public | 204  | - | - |

### creators

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1072 | `GET /api/v1/creators/rewards/catalogue` | implemented+registered | bearer | 200 Catalogue | - | bag/book/hotel disabled by migration data. |
| API-1073 | `POST /api/v1/creators/rewards/orders` | implemented+registered | bearer | 200 Catalogue | - | Idempotency-Key (UUID) required. |
| API-1074 | `GET /api/v1/creators/me` | implemented+registered | bearer | 200 CreatorMe | - | - |
| API-1075 | `POST /api/v1/creators/applications` | implemented+registered | bearer | 201 Application | - | 503 in live until terms published (B-17). |
| API-1076 | `GET /api/v1/creators/applications` | implemented+registered | bearer | 200 Application[] | - | - |
| API-1077 | `POST /api/v1/creators/applications/{application_id}/withdraw` | implemented+registered | bearer | 200 Application | - | - |
| API-1078 | `POST /api/v1/creators/referrals` | implemented+registered | bearer | 201 ReferralApplied | - | - |
| API-1079 | `GET /api/v1/creators/referrals` | implemented+registered | bearer | 200 ReferralStats | cursor (base64 JSON); attributed_at+id; page 2 returns 500 (FINDING-1000) | - |
| API-1080 | `GET /api/v1/creators/rewards` | implemented+registered | bearer | 200 Rewards | cursor (base64 JSON); ledger id | - |

### internal/admin

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1081 | `GET /api/v1/internal/admin/rewards/orders/{order_id}/production` | admin | admin | 200 untyped object | - | - |
| API-1082 | `PATCH /api/v1/internal/admin/rewards/orders/{order_id}` | admin | admin | 200 untyped object | - | - |
| API-1083 | `GET /api/v1/internal/admin/creators/applications` | admin | admin or reviewer | 200 AdminApplication[] | - | - |
| API-1084 | `POST /api/v1/internal/admin/creators/applications/{application_id}/approve` | admin | admin or reviewer | 200 Ok | - | - |
| API-1085 | `POST /api/v1/internal/admin/creators/applications/{application_id}/reject` | admin | admin or reviewer | 200 Ok | - | - |
| API-1086 | `POST /api/v1/internal/admin/creators/{creator_id}/end` | admin | admin | 200 Ok | - | - |
| API-1087 | `PATCH /api/v1/internal/admin/creators/programme` | admin | admin | 200 Ok | - | - |
| API-1088 | `GET /api/v1/internal/admin/creators/rewards` | admin | admin | 200 array | - | - |
| API-1089 | `POST /api/v1/internal/admin/creators/rewards/{eligibility_id}/review` | admin | admin | 200 Ok | - | - |
| API-1090 | `GET /api/v1/internal/admin/abuse/referrals` | admin | admin | 200 array | - | - |
| API-1091 | `GET /api/v1/internal/admin/abuse/local-awareness` | admin | admin | 200 array | - | - |
| API-1092 | `POST /api/v1/internal/admin/abuse/local-awareness/{report_id}` | admin | admin | 200 Ok | - | - |
| API-1093 | `PATCH /api/v1/internal/admin/destinations/{destination_id}` | admin | admin | 200 Ok | - | 500 on null flag / unknown user (FINDING-1014). |
| API-1094 | `GET /api/v1/internal/admin/destinations/integrity` | admin | admin | 200 untyped object | - | - |
| API-1095 | `GET /api/v1/internal/admin/providers` | admin | admin | 200 array | - | - |
| API-1096 | `POST /api/v1/internal/admin/billing/plan-products` | admin | admin | 200 Ok | - | - |
| API-1097 | `GET /api/v1/internal/admin/billing/reconciliation` | admin | admin | 200 untyped object | - | - |
| API-1098 | `POST /api/v1/internal/admin/billing/reconcile` | admin | admin | 200 Ok | - | - |
| API-1099 | `POST /api/v1/internal/admin/entitlements/grant` | admin | admin | 200 Ok | - | 500 on null flag / unknown user (FINDING-1014). |
| API-1100 | `POST /api/v1/internal/admin/data-sources` | admin | admin | 200 Ok | - | - |
| API-1101 | `POST /api/v1/internal/admin/maps/regions` | admin | admin | 200 Ok | - | - |
| API-1102 | `POST /api/v1/internal/admin/maps/packages` | admin | admin | 200 Ok | - | - |
| API-1103 | `POST /api/v1/internal/admin/maps/packages/{package_id}/publish` | admin | admin | 200 Ok | - | - |
| API-1104 | `POST /api/v1/internal/admin/ingestion/wikidata` | admin | admin | 200 Ok | - | - |
| API-1105 | `GET /api/v1/internal/admin/media` | admin | admin or reviewer | 200 array | - | - |
| API-1106 | `GET /api/v1/internal/admin/media/{media_id}/file` | admin | admin or reviewer | 200  | - | - |
| API-1107 | `POST /api/v1/internal/admin/media/{media_id}` | admin | admin or reviewer | 200 Ok | - | - |
| API-1108 | `GET /api/v1/internal/admin/abuse/footprints` | admin | admin | 200 array | - | - |
| API-1109 | `POST /api/v1/internal/admin/abuse/footprints/{footprint_id}` | admin | admin | 200 Ok | - | - |
| API-1110 | `GET /api/v1/internal/admin/diagnostics` | admin | admin | 200 untyped object | - | - |
| API-1111 | `GET /api/v1/internal/admin/besttime/usage` | admin | admin | 200 untyped object | - | - |
| API-1112 | `POST /api/v1/internal/admin/besttime/reconcile` | admin | admin | 200 untyped object | - | - |

### healthz

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1113 | `GET /healthz` | internal | public | 200 untyped object | - | Not in OpenAPI. |

### readyz

| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |
|---|---|---|---|---|---|---|
| API-1114 | `GET /readyz` | internal | public | 200 untyped object | - | Not in OpenAPI. |

### Framework routes

| ID | Path | Notes |
|---|---|---|
| API-1115 | `/api/v1/openapi.json` | FastAPI built-in |
| API-1116 | `/docs` | FastAPI built-in; disabled when environment=production |
| API-1117 | `/docs/oauth2-redirect` | FastAPI built-in; disabled when environment=production |
