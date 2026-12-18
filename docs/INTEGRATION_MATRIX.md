# Integration matrix

Shared file. **Kiro Cloud** maintains the backend columns; **Kiro Local** maintains the Android screen, route
and Android status columns. Edit only your own columns to avoid merge conflicts.

* Android onboarding: **docs/HANDOVER_KIRO_LOCAL.md**.
* Contract: `contracts/openapi.yaml` version **0.4.0**, SHA-256 in `contracts/openapi.sha256`.
* Status values: `NOT_STARTED` `IN_PROGRESS` `IMPLEMENTED` `BLOCKED` `READY_FOR_INTEGRATION` `INTEGRATED` `VERIFIED`.
* `READY_FOR_INTEGRATION` (backend) = implemented, covered by automated tests against real PostGIS, and
  published in the contract.
* **Integration test** column refers to the **demo environment**, which the owner authorised for testing. Live
  integration stays blocked by instruction until authorised. `BLOCKED` entries for data were cleared by the Goa
  demo dataset (DEMO_AND_LIVE_MODES.md).
* Android columns marked `NOT_STARTED*` mean **not yet reported by Kiro Local on this branch**. They are not an
  assessment of Android progress.
* `VERIFIED` is used only after a real Android ↔ backend test has been executed.
* Screen references are the approved files in `ROVA_UI/`. Navigation routes are owned by Kiro Local.

| Feature | Android screen (ROVA_UI ref) / route | Backend endpoint(s) | Request / response models | Auth / entitlement | Android | Backend | Integration test | Blockers |
|---|---|---|---|---|---|---|---|---|
| Google sign-in | auth/exec-*.png / TBD | `POST /auth/google` | GoogleSignInRequest / SignInResponse | public | NOT_STARTED* | READY_FOR_INTEGRATION | BLOCKED | B-01 |
| Session refresh / logout | — / TBD | `POST /auth/refresh`, `POST /auth/logout` | RefreshRequest / TokenPair | public / user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Name setup | Setup Screen/ROVA Beach Name Setup Screen-1.png | `PATCH /me` | MeUpdate / Me | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Theme setup (Beach/Mountain) + appearance | Setup Screen/ROVA theme setup_ beach or mountain-2.png; Mountain Theme | `GET/PATCH /me/preferences` | PreferencesUpdate / Preferences | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Permissions: unified location + notifications | Setup Screen/ROVA beach permissions onboarding screen.png | `GET/PUT /me/location-authorization`; `PUT /me/consents/{purpose}` (community_sharing, crowd_alerts, push_notifications) | LocationAuthorizationUpdate / LocationAuthorization; ConsentUpdate / Me | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-13, B-29, B-30 |
| Profile, export, delete account | ROVA PROFILE/*, profile boarding/* | `GET /me`, `GET /me/export`, `POST /me/delete` | Me, DataExport, DeleteAccountResult | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Explore: Nearby Favourites + discovery | main_screen/Explore Rova_*.png | `GET /explore` | ExploreResponse | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| City / destination search | main_screen, Offline_Maps/02-search-destination.png | `GET /search` | SearchResponse | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Destination list / map pins | Quiet Nearby UI/ROVA South Goa crowd map-1.png | `GET /destinations` | DestinationPage | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Destination details, View on Map, navigation | Quiet Nearby UI/Cola Beach destination details-2.png; ROVA route to Cola Beach-1.png | `GET /destinations/{id}` | DestinationDetail (photos, hours, provenance, related, navigation.geo_uri) | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Local Awareness feed + filter | local awareness/01_Feed, 02_Filter, 03_Polaroid | `GET /local-awareness` | LocalAwarenessFeed | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Local Awareness post / vote / flag / delete | local awareness/* | `POST /local-awareness`, `PUT/DELETE /local-awareness/{id}/vote`, `POST …/flags`, `DELETE /local-awareness/{id}` | LocalAwarenessCreate / LocalAwarenessItem, VoteRequest / LocalAwarenessVotes | user + `community_sharing` consent | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-18 (photos) |
| Community footprints feed (Nearby/Recent/Discoveries) | community footprints/ROVA_01_Community_Footprints.png | `GET /footprints/community`, `GET /footprints/community/summary` | CommunityFootprintPage, CommunitySummary | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Leave a footprint / My Footprints | community footprints/ROVA_02_Leave_a_Footprint.png, 03_Footprint_Details | `POST/GET /footprints`, `PATCH/DELETE /footprints/{id}`, `PUT/DELETE /footprints/{id}/reactions/{kind}` | FootprintCreate / Footprint, ReactionCounts | user (+ `community_sharing` to share) | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-18 (photos) |
| Wishlist + offline sync | Quiet Nearby UI/ROVA saved beaches in South Goa-3.png | `GET /wishlist?since=`, `PUT/DELETE /wishlist/{destination_id}` | WishlistPage / WishlistEntry | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Current crowd conditions | Quiet Nearby UI/*, main_screen/Quiet Nearby at Cola Beach-3.png | `GET /crowds/conditions`, `GET /crowds/heatmap` | ConditionsResponse, HeatmapResponse | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-08 (needs destinations) |
| Crowd contribution (automatic with location authorization) | — (background, foreground use) | `POST /crowds/observations` | ObservationBatch / ObservationResult | user + unified location authorization `granted` (403 `location_authorization_required`) | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-13 (live disclosure text), B-30 |
| Quiet Nearby alternatives | main_screen/Quiet Nearby at Cola Beach-3.png | `GET /quiet-nearby` | QuietNearbyResponse | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Crowd insights: expected crowd + best time (Plus) | Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png | `GET /crowds/predictions` | PredictionResponse | **plus** | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | Needs ≥ 6 weeks of real history per place |
| Crowd alerts | — / TBD | `GET/POST /crowd-alerts`, `DELETE /crowd-alerts/{id}` | AlertCreate / AlertSubscription | user + `crowd_alerts` | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-04 for push |
| Hidden Gems (Plus) | hidden gems/Hidden Nearby Gem_ Cola Beach.png | `GET /explore/hidden-gems` | DestinationPage | **plus** | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 curation |
| Offline Maps: region search + boundary preview | Offline_Maps/02-search-destination, 03-select-region | `GET /maps/regions`, `GET /maps/regions/{id}` | RegionPage, MapRegionDetail | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-08 (live data load) |
| Offline Maps: download + progress + library | Offline_Maps/04-download-progress, 05-downloaded-library | `GET /maps/regions/{id}/manifest`, `GET /maps/files/{token}` (Range) | PackageManifest | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | on-device MapLibre Native render (Kiro Local) |
| Advanced 3D terrain (Plus) | ROVA PLUS/*, main_screen/Rove Offline Maps_ South Goa-1.png | `GET /maps/terrain/manifest` | TerrainManifestResponse | **plus** | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-11 confirm source; on-device render |
| Notifications inbox + preferences | Settings boarding/* | `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `GET/PATCH /notifications/preferences` | NotificationPage, NotificationPrefs | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Push token lifecycle | — | `PUT/DELETE /devices/push-token` | PushTokenIn | user | NOT_STARTED* | READY_FOR_INTEGRATION | BLOCKED | B-04 |
| Help & Support, travel agency contact | Settings boarding/* | `GET /support/contact`, `POST /support` | ContactInfo, SupportCreate / SupportCreated | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-06 |
| Plans + compact upgrade popups | ROVA PLUS/Four ROVA Plus modal concepts (1).png | `GET /plans` | PlansResponse | public+ | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-02; B-21 |
| Purchase verification (monthly, Trip Pass) | ROVA PLUS/* (success / failure popups) | `POST /billing/verify` | VerifyPurchaseRequest / VerifyPurchaseResponse | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | demo: provider `demo`; live: B-02, B-16 |
| Entitlements + offline proof | — (app-wide) | `GET /entitlements`, `GET /entitlements/keys` | EntitlementsResponse, Jwks | user / public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Billing webhooks (RTDN) | — (server only) | `POST /billing/webhooks/{provider}` | PubSubPush | Pub/Sub OIDC | n/a | READY_FOR_INTEGRATION | BLOCKED | B-02, B-03 |
| Creator programme + application | Referral pagess/ROVA_Creator_Program.png, ROVA_Creator_Application.png | `GET /creators/me`, `POST/GET /creators/applications`, `POST …/{id}/withdraw` | ApplicationCreate / Application, CreatorMe | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live: B-17 (draft terms) |
| Creator dashboard: referrals, progress to 2,500 | Referral pagess/ROVA_Creator_Dashboard.png | `GET /creators/referrals`, `GET /creators/rewards` | ReferralStats, Rewards | user (creator) | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-15 |
| Apply referral code | — / TBD (onboarding) | `POST /creators/referrals` | ReferralApply / ReferralApplied | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| FP wallet (points) | community footprints/ROVA_04_FP_Wallet.png | `GET /creators/rewards` | Rewards | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-14, B-19 |
| Environment label (demo/live) | — (app-wide banner) | `GET /environment` | EnvironmentInfo | public | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Demo sign-in (demo APK only) | auth/* (demo account picker) | `POST /auth/demo` | DemoSignInRequest / SignInResponse | public, demo only | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | B-28 |
| Photo upload (footprints, Local Awareness) | community footprints/ROVA_02_Leave_a_Footprint.png; local awareness/* | `POST /media` (multipart), `GET /media/{id}` | MediaOut | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | live moderation policy (B-18) |
| Report footprint / photo | community footprints/* | `POST /footprints/{id}/flags`, `POST /local-awareness/{id}/flags` | FootprintFlagRequest, FlagRequest | user | NOT_STARTED* | READY_FOR_INTEGRATION | NOT_STARTED | — |
| Points redemption catalogue | community footprints/ROVA_05_Rewards.png | — | — | — | — | NOT_STARTED (not in spec) | — | B-20 |

## Breaking-change log

| Date | Version | Change | Android notified |
|---|---|---|---|
| 2026-12-17 | 0.1.0 | Initial publication | Published on `backend/initial`; acknowledgement pending (B-25) |
| 2026-12-17 | **0.4.0 (BREAKING)** | SHA-256 `fc58bc96f37c4d34250c0cffc08fec62705ed995556732abf967309b3f491c4a`. **Removed:** consent purpose `location_contribution` from `PUT /me/consents/{purpose}` (now 422) and from `Me.consents`. **Added:** `GET /me/location-authorization`, `PUT /me/location-authorization` (`LocationAuthorizationUpdate {granted, disclosure_version}` → `LocationAuthorization {status, disclosure_version, required_disclosure_version, purposes, crowd_contribution_active, updated_at}`); required field `Me.location_authorization`. **Changed:** `POST /crowds/observations` now authorizes against the unified location authorization; error `403 consent_required` → `403 location_authorization_required`. New error codes `disclosure_version_outdated` (422), `location_disclosure_not_configured` (503). Everything else unchanged | **Notified 2026-12-17** via HANDOVER_KIRO_LOCAL.md §0 and BLOCKERS B-30; acknowledgement pending |
| 2026-12-17 | 0.3.0 (unchanged) | **Data only, no contract change** (hash still `58e4fbb9…5b62`): demo seed now has 303 destinations (OpenStreetMap secondary source merged). OSM destinations have `description: null`, `primary_photo: null` and `provenance.source_name: "OpenStreetMap"`; all were already nullable | Recorded in HANDOVER_KIRO_LOCAL.md |
| 2026-12-17 | 0.3.0 | **Additive, plus two enum widenings Android must accept.** New: `GET /environment`, `POST /auth/demo`, `POST /media`, `GET /media/{id}`, `POST /footprints/{id}/flags`, internal media/footprint moderation. New fields: `FootprintCreate/Update.photo_upload_id`, `LocalAwarenessCreate.photo_upload_id`, `EntitlementsResponse.simulated`. Widened enums: `CrowdCondition.basis` adds `simulated`; `VerifyPurchaseRequest.provider` / `ProviderProduct.provider` add `demo`; flag reasons add `inappropriate_photo`. Header `X-ROVA-Mode` on every response | Recorded here and in DEMO_AND_LIVE_MODES.md; **Kiro Local acknowledgement pending (B-25)** |
| 2026-12-17 | 0.2.0 | Additive: `POST /internal/admin/ingestion/wikidata` (internal admin only). No change to app-facing endpoints or schemas | Not required (internal); noted here |
