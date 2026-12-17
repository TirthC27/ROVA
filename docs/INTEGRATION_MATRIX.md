# Integration matrix (shared)

The OpenAPI document is the authoritative contract. Kiro Local updates the Android columns and Kiro Cloud updates the Backend columns. Edit only your own columns and rows to avoid merge conflicts. Record breaking changes in the coordination docs before changing any row.

**Status values:** `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `BLOCKED`, `READY_FOR_INTEGRATION`, `INTEGRATED`, `VERIFIED`. A row is `VERIFIED` only after a real test has run against a real backend.

**Contract in use by Android:** `android/contract/openapi.android-draft.yaml` (temporary Android draft, BLK-API-01). The canonical `contracts/openapi.yaml` was not present on 2026-12-17. Methods marked *(draft)* come from the Android draft and need Kiro Cloud confirmation.

**Backend column:** Kiro Cloud has not reported backend status in this checkout. `NOT_STARTED` here is the conservative default, not a confirmed backend state.

| Feature | Android screen / route | Endpoint (method) | Request / response model | Auth / entitlement | Android status | Backend status | Integration test | Blockers |
|---|---|---|---|---|---|---|---|---|
| Google sign-in | SignIn / `SignInRoute` | `POST /api/v1/auth/google` *(draft)* | GoogleSignInRequest → SessionTokens | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-AUTH-01, BLK-API-01 |
| Token refresh | (network layer) | `POST /api/v1/auth/refresh` *(draft)* | RefreshRequest → SessionTokens | Refresh token | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Logout | Settings / `SettingsRoute` | `POST /api/v1/auth/logout` *(draft)* | none → 204 | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Profile read/update | Profile, EditProfile, SetupName | `GET /api/v1/me`, `PATCH /api/v1/me` *(draft)* | UserProfile | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Preferences sync | SetupTheme, Settings | `GET/PUT /api/v1/me/preferences` *(draft)* | UserPreferences | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Account deletion | Settings / `SettingsRoute` | `POST /api/v1/me/delete` *(draft)* | none → 202/204 | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Explore home | Explore / `ExploreRoute` | `GET /api/v1/explore` *(draft)* | ExploreFeed (+ freshness) | Public | IN_PROGRESS (scaffold) | NOT_STARTED | NOT_STARTED | BLK-API-01, BLK-COPY-01 |
| Search | Search / `SearchRoute` | `GET /api/v1/search` *(draft)* | Page\<SearchResult\> | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Destination details | Destination / `DestinationRoute` | `GET /api/v1/destinations/{id}` *(draft)* | Destination | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Local Awareness | LocalAwareness / `LocalAwarenessRoute` | `GET /api/v1/local-awareness` *(draft)* | LocalAwarenessFeed (quota, canRefresh, safety flags) | Public; the limit is server-enforced | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-LA-01, BLK-API-01 |
| Community footprints | CommunityFootprints | `GET /api/v1/footprints/community` *(draft)* | Page\<CommunityFootprint\> | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| My footprints / leave footprint | MyFootprints, LeaveFootprint | `GET/POST /api/v1/footprints` *(draft)* | Footprint, FootprintDraft | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Points wallet | PointsWallet, Rewards | proposed `GET /api/v1/me/points` (not in baseline) | PointsWallet | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | Contract proposal pending |
| Crowd conditions | Destination, QuietNearby | `GET /api/v1/crowds/conditions` *(draft)* | CrowdCondition (classification, confidence, as-of, validity) | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Crowd contribution | (background, consented only) | `POST /api/v1/crowds/observations` *(draft, ingestion)* | Aggregated, consented observation | Account + explicit consent | NOT_STARTED | NOT_STARTED | NOT_STARTED | Consent design, BLK-API-01 |
| Crowd predictions | CrowdInsights | `GET /api/v1/crowds/predictions` *(draft)* | CrowdPrediction[] | Plus: CROWD_PREDICTIONS | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Quiet Nearby | QuietNearby / `QuietNearbyRoute` | `GET /api/v1/quiet-nearby` *(draft)* | QuietNearbyResult | Public | IN_PROGRESS (scaffold) | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Crowd alerts | QuietNearby, CrowdInsights, NotificationPreferences | `GET/POST /api/v1/crowd-alerts`, `DELETE /api/v1/crowd-alerts/{id}` *(draft)* | CrowdAlertSubscription | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Offline regions | OfflineSearch, OfflineRegion | `GET /api/v1/maps/regions` *(draft)* | Page\<MapRegion\> | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-MAP-01, BLK-API-01 |
| Region manifest | OfflineRegion / download | `GET /api/v1/maps/regions/{id}/manifest` *(draft)* | MapRegionManifest | Public or Account (server decides) | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-MAP-01 |
| Terrain manifest | Terrain / `TerrainRoute` | `GET /api/v1/maps/terrain/manifest` *(draft)* | TerrainManifest | Plus: TERRAIN_3D | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-MAP-01 |
| Wishlist | Wishlist, Destination | `GET/POST /api/v1/wishlist`, `DELETE /api/v1/wishlist/{destinationId}` *(draft)* | WishlistItem | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Notifications inbox | Notifications | `GET /api/v1/notifications` *(draft)* | Page\<AppNotification\> | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Notification preferences | NotificationPreferences | `GET/PUT /api/v1/notifications/preferences` *(draft)* | NotificationPreferences | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Push token | (app start, after consent) | `POST /api/v1/devices/push-token` *(draft)* | PushTokenRegistration | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-PUSH-01 |
| Support | HelpSupport | `POST /api/v1/support` *(draft)* | SupportRequest | Public or Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-CONTACT-01 |
| Plans catalog | PlusUpgrade, PlusPlans, TripPass | `GET /api/v1/plans` *(draft)* | Plan[] (prices in minor units) | Public | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-BILL-01 |
| Entitlements | PlusGate (all Plus entry points) | `GET /api/v1/entitlements` *(draft)* | Entitlements | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-ENT-01 |
| Purchase verification | PlusPlans, TripPass | `POST /api/v1/billing/verify` *(draft)* | PurchaseVerificationRequest → Entitlements | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-BILL-01, BLK-BILL-02 |
| Billing webhooks | (server-to-server, not used by Android) | `POST /api/v1/billing/webhooks/{provider}` | provider payload | Provider signature | N/A | NOT_STARTED | NOT_STARTED | none |
| Hidden Gems | HiddenGems, HiddenGemDetail | proposed `GET /api/v1/hidden-gems` (not in baseline) | Page\<HiddenGem\> | Plus: HIDDEN_GEMS | NOT_STARTED | NOT_STARTED | NOT_STARTED | Contract proposal pending |
| Creator application | CreatorApplication | `POST /api/v1/creators/applications` *(draft)* | CreatorApplicationDraft → CreatorApplication | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Creator status | CreatorProgram, CreatorDashboard | `GET /api/v1/creators/me` *(draft)* | CreatorDashboard | Account | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Creator referrals | CreatorDashboard | `GET /api/v1/creators/referrals` *(draft)* | Page\<Referral\> | Account (creator) | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
| Creator rewards | CreatorDashboard | `GET /api/v1/creators/rewards` *(draft)* | Rewards / eligibility | Account (creator) | NOT_STARTED | NOT_STARTED | NOT_STARTED | BLK-API-01 |
