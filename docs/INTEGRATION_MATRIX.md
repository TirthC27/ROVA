# Integration matrix

Shared file. **Kiro Cloud** maintains the backend columns; **Kiro Local** maintains the Android screen, route
and Android status columns. Edit only your own columns to avoid merge conflicts.

* Android onboarding: **docs/HANDOVER_KIRO_LOCAL.md**.
* Contract: `contracts/openapi.yaml` version **0.3.0**, SHA-256 in `contracts/openapi.sha256`.
* Status values: `NOT_STARTED` `IN_PROGRESS` `IMPLEMENTED` `BLOCKED` `READY_FOR_INTEGRATION` `INTEGRATED` `VERIFIED`.
* `READY_FOR_INTEGRATION` (backend) = implemented, covered by automated tests against real PostGIS, and
  published in the contract.
* **Integration test** column refers to the **demo environment**, which the owner authorised for testing. Live
  integration stays blocked by instruction until authorised. `BLOCKED` entries for data were cleared by the Goa
  demo dataset (DEMO_AND_LIVE_MODES.md).
* Android columns marked `NOT_STARTED*` mean **not yet reported by Kiro Local on this branch**. They are not an
* Kiro Local reported the Android columns on 2026-12-17 (`android/initial`). The Android column is LIVE-mode client status. Lane C-contract (2026-12-17): `IN_PROGRESS` means the typed client for the row's endpoints exists in `:core:network` and passes the contract tests, but no screen uses it yet. Demo-mode coverage is tracked in `docs/android/DEMO_MODE.md` and is never counted as integration.
* Lane C-impl (2026-12-17, `android/lane-c-impl`): every row except sign-in, session refresh/logout, entitlements (Lane C-session), billing webhooks and points redemption (no endpoint) now also has a `:core:data` repository implementation with caching and MockWebServer tests (`docs/android/API_CONSUMPTION.md`, "Repository implementations and caching"). The rows stay `IN_PROGRESS` because no screen consumes the repositories on this branch; a row becomes `IMPLEMENTED` only when a screen does.
  assessment of Android progress.
* `VERIFIED` is used only after a real Android ↔ backend test has been executed.
* Screen references are the approved files in `ROVA_UI/`. Navigation routes are owned by Kiro Local.

| Feature | Android screen (ROVA_UI ref) / route | Backend endpoint(s) | Request / response models | Auth / entitlement | Android | Backend | Integration test | Blockers |
|---|---|---|---|---|---|---|---|---|
| Google sign-in | auth/exec-*.png / `SignInRoute` | `POST /auth/google` | GoogleSignInRequest / SignInResponse | public | IN_PROGRESS | READY_FOR_INTEGRATION | BLOCKED | B-01 |
| Session refresh / logout | — / network layer; `SettingsRoute` | `POST /auth/refresh`, `POST /auth/logout` | RefreshRequest / TokenPair | public / user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Name setup | Setup Screen/ROVA Beach Name Setup Screen-1.png / `SetupNameRoute` | `PATCH /me` | MeUpdate / Me | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Theme setup (Beach/Mountain) + appearance | Setup Screen/ROVA theme setup_ beach or mountain-2.png; Mountain Theme / `SetupThemeRoute`, `SettingsRoute` | `GET/PATCH /me/preferences` | PreferencesUpdate / Preferences | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Permissions / consents | Setup Screen/ROVA beach permissions onboarding screen.png / `SetupPermissionsRoute`, `PrivacyRoute` | `PUT /me/consents/{purpose}` | ConsentUpdate / Me | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-13 |
| Profile, export, delete account | ROVA PROFILE/*, profile boarding/* / `ProfileRoute`, `EditProfileRoute`, `SettingsRoute` | `GET /me`, `GET /me/export`, `POST /me/delete` | Me, DataExport, DeleteAccountResult | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Explore: Nearby Favourites + discovery | main_screen/Explore Rova_*.png / `ExploreRoute` | `GET /explore` | ExploreResponse | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| City / destination search | main_screen, Offline_Maps/02-search-destination.png / `SearchRoute`, `OfflineSearchRoute` | `GET /search` | SearchResponse | public | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Destination list / map pins | Quiet Nearby UI/ROVA South Goa crowd map-1.png / `MapDiscoveryRoute` | `GET /destinations` | DestinationPage | public | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Destination details, View on Map, navigation | Quiet Nearby UI/Cola Beach destination details-2.png; ROVA route to Cola Beach-1.png / `DestinationRoute`, `MapDiscoveryRoute` | `GET /destinations/{id}` | DestinationDetail (photos, hours, provenance, related, navigation.geo_uri) | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Local Awareness feed + filter | local awareness/01_Feed, 02_Filter, 03_Polaroid / `LocalAwarenessRoute`, `LocalAwarenessDetailRoute` | `GET /local-awareness` | LocalAwarenessFeed | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Local Awareness post / vote / flag / delete | local awareness/* / `LocalAwarenessRoute` (post route proposed) | `POST /local-awareness`, `PUT/DELETE /local-awareness/{id}/vote`, `POST …/flags`, `DELETE /local-awareness/{id}` | LocalAwarenessCreate / LocalAwarenessItem, VoteRequest / LocalAwarenessVotes | user + `community_sharing` consent | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-18 (photos) |
| Community footprints feed (Nearby/Recent/Discoveries) | community footprints/ROVA_01_Community_Footprints.png / `CommunityFootprintsRoute`, `CommunityFootprintDetailRoute` | `GET /footprints/community`, `GET /footprints/community/summary` | CommunityFootprintPage, CommunitySummary | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Leave a footprint / My Footprints | community footprints/ROVA_02_Leave_a_Footprint.png, 03_Footprint_Details / `LeaveFootprintRoute`, `MyFootprintsRoute` | `POST/GET /footprints`, `PATCH/DELETE /footprints/{id}`, `PUT/DELETE /footprints/{id}/reactions/{kind}` | FootprintCreate / Footprint, ReactionCounts | user (+ `community_sharing` to share) | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-18 (photos) |
| Wishlist + offline sync | Quiet Nearby UI/ROVA saved beaches in South Goa-3.png / `WishlistRoute`, `DestinationRoute` | `GET /wishlist?since=`, `PUT/DELETE /wishlist/{destination_id}` | WishlistPage / WishlistEntry | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Current crowd conditions | Quiet Nearby UI/*, main_screen/Quiet Nearby at Cola Beach-3.png / `QuietNearbyRoute`, `DestinationRoute` | `GET /crowds/conditions`, `GET /crowds/heatmap` | ConditionsResponse, HeatmapResponse | public | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-08 (needs destinations) |
| Crowd contribution (opt-in) | — (background) / background, consent-gated | `POST /crowds/observations` | ObservationBatch / ObservationResult | user + `location_contribution` | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-05 (secret in prod) |
| Quiet Nearby alternatives | main_screen/Quiet Nearby at Cola Beach-3.png / `QuietNearbyRoute` | `GET /quiet-nearby` | QuietNearbyResponse | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Crowd insights: expected crowd + best time (Plus) | Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png / `CrowdInsightsRoute` | `GET /crowds/predictions` | PredictionResponse | **plus** | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | Needs ≥ 6 weeks of real history per place |
| Crowd alerts | — / `CrowdInsightsRoute`, `NotificationPreferencesRoute` | `GET/POST /crowd-alerts`, `DELETE /crowd-alerts/{id}` | AlertCreate / AlertSubscription | user + `crowd_alerts` | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-04 for push |
| Hidden Gems (Plus) | hidden gems/Hidden Nearby Gem_ Cola Beach.png / `HiddenGemsRoute`, `HiddenGemDetailRoute` | `GET /explore/hidden-gems` | DestinationPage | **plus** | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 curation |
| Offline Maps: region search + boundary preview | Offline_Maps/02-search-destination, 03-select-region / `OfflineSearchRoute`, `OfflineRegionRoute` | `GET /maps/regions`, `GET /maps/regions/{id}` | RegionPage, MapRegionDetail | public | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Offline Maps: download + progress + library | Offline_Maps/04-download-progress, 05-downloaded-library / `OfflineMapsRoute`, `OfflineViewerRoute` | `GET /maps/regions/{id}/manifest`, `GET /maps/files/{token}` (Range) | PackageManifest | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | on-device MapLibre Native render (Kiro Local) |
| Advanced 3D terrain (Plus) | ROVA PLUS/*, main_screen/Rove Offline Maps_ South Goa-1.png / `TerrainRoute` | `GET /maps/terrain/manifest` | TerrainManifestResponse | **plus** | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-11 confirm source; on-device render |
| Notifications inbox + preferences | Settings boarding/* / `NotificationsRoute`, `NotificationPreferencesRoute` | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `GET/PATCH /notifications/preferences` | NotificationPage, NotificationPrefs | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Push token lifecycle | — / app start after sign-in | `PUT/DELETE /devices/push-token` | PushTokenIn | user | IN_PROGRESS | READY_FOR_INTEGRATION | BLOCKED | B-04 |
| Help & Support, travel agency contact | Settings boarding/* / `HelpSupportRoute` | `GET /support/contact`, `POST /support` | ContactInfo, SupportCreate / SupportCreated | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-06 |
| Plans + compact upgrade popups | ROVA PLUS/Four ROVA Plus modal concepts (1).png / `PlusUpgradeRoute`, `PlusPlansRoute`, `TripPassRoute` | `GET /plans` | PlansResponse | public+ | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-02; B-21 |
| Purchase verification (monthly, Trip Pass) | ROVA PLUS/* (success / failure popups) / `PlusPlansRoute`, `TripPassRoute` | `POST /billing/verify` | VerifyPurchaseRequest / VerifyPurchaseResponse | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | demo: provider `demo`; live: B-02, B-16 |
| Entitlements + offline proof | — (app-wide) / `PlusGate` (app-wide) | `GET /entitlements`, `GET /entitlements/keys` | EntitlementsResponse, Jwks | user / public | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Billing webhooks (RTDN) | — (server only) | `POST /billing/webhooks/{provider}` | PubSubPush | Pub/Sub OIDC | n/a | READY_FOR_INTEGRATION | BLOCKED | B-02, B-03 |
| Creator programme + application | Referral pagess/ROVA_Creator_Program.png, ROVA_Creator_Application.png / `CreatorProgramRoute`, `CreatorApplicationRoute` | `GET /creators/me`, `POST/GET /creators/applications`, `POST …/{id}/withdraw` | ApplicationCreate / Application, CreatorMe | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | live: B-17 (draft terms) |
| Creator dashboard: referrals, progress to 2,500 | Referral pagess/ROVA_Creator_Dashboard.png / `CreatorDashboardRoute` | `GET /creators/referrals`, `GET /creators/rewards` | ReferralStats, Rewards | user (creator) | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-15 |
| Apply referral code | — / TBD (onboarding) / route proposed (setup) | `POST /creators/referrals` | ReferralApply / ReferralApplied | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | — |
| FP wallet (points) | community footprints/ROVA_04_FP_Wallet.png / `PointsWalletRoute` | `GET /creators/rewards` | Rewards | user | IN_PROGRESS | READY_FOR_INTEGRATION | NOT_STARTED | B-14, B-19 |
| Environment label (demo/live) | — (app-wide banner) | `GET /environment` | EnvironmentInfo | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Demo sign-in (demo APK only) | auth/* (demo account picker) | `POST /auth/demo` | DemoSignInRequest / SignInResponse | public, demo only | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-28 |
| Photo upload (footprints, Local Awareness) | community footprints/ROVA_02_Leave_a_Footprint.png; local awareness/* | `POST /media` (multipart), `GET /media/{id}` | MediaOut | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live moderation policy (B-18) |
| Report footprint / photo | community footprints/* | `POST /footprints/{id}/flags`, `POST /local-awareness/{id}/flags` | FootprintFlagRequest, FlagRequest | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Points redemption catalogue | community footprints/ROVA_05_Rewards.png | — | — | — | — | NOT_STARTED (not in spec) | — | B-20 |

## Breaking-change log

| Date | Version | Change | Android notified |
|---|---|---|---|
| 2026-12-17 | 0.1.0 | Initial publication | Published on `backend/initial`; acknowledgement pending (B-25) |
| 2026-12-17 | 0.3.0 (unchanged) | **Data only, no contract change** (hash still `58e4fbb9…5b62`): demo seed now has 303 destinations (OpenStreetMap secondary source merged). OSM destinations have `description: null`, `primary_photo: null` and `provenance.source_name: "OpenStreetMap"`; all were already nullable | Recorded in HANDOVER_KIRO_LOCAL.md |
| 2026-12-17 | 0.3.0 | **Additive, plus two enum widenings Android must accept.** New: `GET /environment`, `POST /auth/demo`, `POST /media`, `GET /media/{id}`, `POST /footprints/{id}/flags`, internal media/footprint moderation. New fields: `FootprintCreate/Update.photo_upload_id`, `LocalAwarenessCreate.photo_upload_id`, `EntitlementsResponse.simulated`. Widened enums: `CrowdCondition.basis` adds `simulated`; `VerifyPurchaseRequest.provider` / `ProviderProduct.provider` add `demo`; flag reasons add `inappropriate_photo`. Header `X-ROVA-Mode` on every response | Recorded here and in DEMO_AND_LIVE_MODES.md; **Kiro Local acknowledgement pending (B-25)** |
| 2026-12-17 | 0.2.0 | Additive: `POST /internal/admin/ingestion/wikidata` (internal admin only). No change to app-facing endpoints or schemas | Not required (internal); noted here |
