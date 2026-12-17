# Reference-to-screen inventory

Owner: Kiro Local (Lane B). This file maps every approved reference in `ROVA_UI/` (read-only) to its target route and composable, owning module, states and status, together with discrepancies and how they are resolved. Detailed per-screen specs are in `docs/android/screen-specs/`. Data fields use the canonical contract `contracts/openapi.yaml` **0.2.0** (SHA-256 `dbd8af62…f640`).

Spec files: `onboarding.md`, `auth-setup.md`, `system-states.md`, `explore.md`, `quiet-nearby-destination.md`, `offline-maps.md`, `local-awareness.md`, `community-footprints.md`, `hidden-gems.md`, `profile-settings.md`, `plus.md`, `creator.md`. Local Awareness monetization research: `research/LOCAL_AWARENESS_REQUIREMENTS.md`.

Resolution rules:
1. `KIRO_LOCAL.md` (the latest brief) wins over older references. No Group tab or feature.
2. The latest approved layout wins (file dates are listed in "Coverage check").
3. Logos in mockups are never a logo source (brand rules). A-BRAND-01.
4. Excluded features shown in references are removed, not built. Gaps left by removed copy are recorded as A-COPY-* blockers. Only deletion-only variants of approved sentences are used in the interim.
5. "Rove" or "Rova" spellings become "ROVA" and "ROVA Plus".
6. Mockup data (distances, percentages, times, prices, counts, people, photos, "Simulated" labels) is illustrative only. Real values come from the server. Percentages appear only if the server provides them.
7. Plus: Hidden Gems, advanced 3D terrain and future crowd predictions only, shown through compact popups. Prices come from the server catalogue (INR 499/month India, USD 5/month international, Trip Pass INR 100/day with a minimum of 3 days). No yearly plan (B-21). Points redemption is not built (B-20).

One UI serves both DEMO and LIVE modes (`DEMO_MODE.md`). Demo data flows through the same contract; nothing in these specs is demo-only except the demo ribbon and the Settings → Demo section.

State abbreviations used in the table: L loading, E empty, O offline, S stale, PD permission denied, SX session expired, NC not configured, ER error.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED` (as NAVIGATION_ROUTES), plus `SUPERSEDED` (older layout, not built separately), `NOT_BUILT` (excluded or out of scope, nothing is built) and `BLOCKED` (cannot be reached until a named dependency is resolved).

<!-- INVENTORY_TABLE_START -->

## Inventory table

| ID | Reference (relative to `ROVA_UI/`) and panel | Screen | Target route / proposed composable | Owning module | States shown | States required, not shown | Discrepancies and resolution | Status |
|---|---|---|---|---|---|---|---|---|
| INV-ONB-01 | `Onboarding/ROVA_Onboarding_01_Quiet_Nearby.png` | Intro page 1, Quiet Nearby | `IntroRoute` (page 0) / `IntroScreen` → `IntroPage` | feature/onboarding | Default, page 1 active | Reduced motion (static keyframe), animation asset missing, large font | Spaced "R O V A" is mockup lettering: canonical `RovaWordmark` (A-BRAND-01). Illustration is a keyframe, not an asset (A-ART-01). Progress dots equal-size filled/outline, registry says wider active dot: follow reference. | NOT_STARTED |
| INV-ONB-02 | `Onboarding/ROVA_Onboarding_02_Discovery.png` | Intro page 2, Discovery | `IntroRoute` (page 1) / `IntroPage` | feature/onboarding | Default, page 2 active | As INV-ONB-01 | Body "Discover hidden gems and local experiences." names an excluded feature: interim "Discover hidden gems." (A-COPY-02). Rules §7 forbid implying Hidden Gems is free; owner to approve final copy. Market-stall art kept as scenery. | NOT_STARTED |
| INV-ONB-03 | `Onboarding/ROVA_Onboarding_03_Offline_Maps.png` | Intro page 3, Offline Maps | `IntroRoute` (page 2) / `IntroPage` | feature/onboarding | Default, page 3 active | As INV-ONB-01 | Brand letters as INV-ONB-01. Winding road art is not a trail; no trekking labels. Next goes to `SignInRoute`. | NOT_STARTED |
| INV-AUTH-01 | `auth/exec-8f490569-6e9b-410c-939a-29d2832e97ff.png` | Google sign-in | `SignInRoute` / `SignInScreen` | feature/auth | Default | L (signing in), O, NC (`503 google_sign_in_not_configured`, A-AUTH-01), ER, SX/revoked message, cancelled, suspended | "R O V A" plus terracotta dot baked over art: forbidden "rova." dot; native reversed wordmark overlay (A-BRAND-01). Mockup sunset art cannot ship (A-ART-02). "Terms" and "Privacy" have no URLs (A-INV-01). Onboarding rules §6 email/guest options not built (Google-only per KIRO_LOCAL). Button 42 dp tall in reference: use 48 dp minimum. `SignInResponse.user` (`Me`) has no photo field; routing uses `Me.setup_required` (CC-17). | NOT_STARTED |
| INV-SET-01 | `Setup Screen/ROVA Beach Name Setup Screen-1.png` | Name setup | `SetupNameRoute` / `SetupNameScreen` | feature/setup | Pre-filled field, focused | E (Continue disabled), invalid name (`MeUpdate.display_name` 1–60), saving, O/save failed, SX | "Tirth Chudasama" is illustrative: pre-fill from the Google profile or `Me.display_name`. Back arrow on step 1 has no in-flow target: Lane E decides. Label "Step 1 of 3" inconsistent with other steps (A-COPY-03, A-INV-03). Illustration asset missing (A-INV-04). | NOT_STARTED |
| INV-SET-02 | `Setup Screen/ROVA theme setup_ beach or mountain-2.png` | Theme setup | `SetupThemeRoute` / `SetupThemeScreen` | feature/setup | Beach selected, Mountain unselected | O (persist locally), sync failed, SX | Default selection and live re-tint not specified: preselect current theme, apply on selection (Lane E to confirm). Sync with `PATCH /me/preferences {travel_theme}`. Label "2 / 3" (A-COPY-03). Card artwork missing (A-INV-04). | NOT_STARTED |
| INV-SET-03 | `Setup Screen/ROVA beach permissions onboarding screen.png` | Permission setup | `SetupPermissionsRoute` / `SetupPermissionsScreen` | feature/setup | Both permissions not requested | Granted, approximate-only, denied, permanently denied, notifications pre-Android 13 | Crowd-contribution consent is only an informational sentence; rules §6 require a distinct opt-in with collection, aggregation, retention and revocation disclosure. Consent (`PUT /me/consents/location_contribution`) stays off; copy and policy version missing (A-COPY-04, B-13). Granted/denied row copy missing (A-COPY-04). Label "Setup 3 of 3" (A-COPY-03). Banner art has no Mountain variant (A-INV-04). "Crowd and local alerts": no Local Awareness notification type (CC-17). | NOT_STARTED |
| INV-SYS-01 | `Setup Screen/ROVA Beach travel app trio-2.png`, panel 1 (left) | Splash | System `SplashScreen` → `StartRoute` | app | Default with loading dots | Reduced motion (static) | Two-peak mountain drawing and spaced "R O V A" forbidden on splash (brand rules §5): canonical symbol or stacked lockup (A-BRAND-01). | NOT_STARTED |
| INV-SYS-02 | `Setup Screen/ROVA Beach travel app trio-2.png`, panel 2 (centre) | Skeleton loading (main tab) | Tab roots, L state / `RovaSkeleton*` | core/designsystem | L | Reduced motion (no shimmer) | Adjacent mountain glyph + "R O V A" header: canonical header. 3 × 3 dot grid icon purpose unknown (A-INV-06). Skeleton mirrors the real Explore layout, not this panel. | NOT_STARTED |
| INV-SYS-03 | `Setup Screen/ROVA Beach travel app trio-2.png`, panel 3 (right) | Wishlist empty | `WishlistRoute` E state / `WishlistScreen` | feature/wishlist | E | (Populated grid is INV-PRF-04) | "WISHLIST" uppercase toolbar, the same as the profile board panel 4 (16:51). One toolbar style (A-INV-14). | NOT_STARTED |
| INV-SYS-04 | `Setup Screen/ROVA Offline, Location, and Error Screens-1.png`, panel 1 (left) | Offline banner on tab root | Tab roots, O state / `RovaStatusBanner(OFFLINE)` | core/designsystem | O with downloaded maps | O with no downloaded maps (copy missing, A-COPY-06), S on cached content | Dot-matrix "ROVA" + "TRAVEL" wordmark forbidden (brand rules §3, §4). "Explore ROVA Beach" uses forbidden "ROVA Beach" and the three unlabelled tiles have no targets: not built (A-COPY-05). | NOT_STARTED |
| INV-SYS-05 | `Setup Screen/ROVA Offline, Location, and Error Screens-1.png`, panel 2 (centre) | Location unavailable | Any location-dependent screen, PD state / `RovaStateView(PERMISSION_DENIED)` | core/designsystem | PD | Location services off, permanently denied (settings deep link) | Toolbar with back on a tab root: on tab roots render inside the main header. 3 × 3 dot grid (A-INV-06). "Choose area" → `SearchRoute(purpose = "area")`. Also used for `422 location_required`. | NOT_STARTED |
| INV-SYS-06 | `Setup Screen/ROVA Offline, Location, and Error Screens-1.png`, panel 3 (right) | Generic error | Any screen, ER state / `RovaStateView(ERROR)` | core/designsystem | ER | S, SX, NC (no references, A-COPY-06) | "Go back" hidden on tab roots. Error-code mapping in `system-states.md` "Contract mapping". | NOT_STARTED |
| INV-NAV-01 | `main_screen/Explore Rova_ Tirthan Valley hidden gems-2.png`, `main_screen/Quiet Nearby at Cola Beach-3.png`, `Mountain Theme/Mountain theme.png` (header and bottom bar); `main_screen/Rove Offline Maps_ South Goa-1.png` (bottom bar) | Main header and bottom navigation (shared chrome) | App shell / `RovaMainHeader`, `RovaBottomBar` (proposed) | app, core/designsystem | Explore selected, Quiet Nearby selected (Beach and Mountain), Offline selected | Unread dot off, signed-out avatar, large font | Mockup marks "Rova"/"Rove"/angular "M": `RovaBrandLockup` (A-BRAND-01). "Simulated" removed. Selected tab: newest reference (Mountain, 16:31) large pill with icon and label. Offline main tab draws no bell/avatar: shared header on all tabs (A-INV-14). No Group tab. | NOT_STARTED |
| INV-EXP-01 | `main_screen/Explore Rova_ Tirthan Valley hidden gems-2.png` | Explore home | `ExploreRoute` / `ExploreScreen` | feature/explore | Populated | L, no area (PD), E, O, S, hero photo missing, not entitled, ER | Subtitle and Local Experiences card excluded: deletion-only subtitle, slot becomes "Local Awareness" (A-COPY-01). Free-user hero has no teaser data in `ExploreResponse` (`hidden_gems = plus_required` only): chip on a flat surface (CC-14, A-INV-20). No search entry drawn (A-INV-09). Nearby Favourites and discover sections not drawn on Explore (A-INV-08). "Explore Rova" → "Explore ROVA". | IN_PROGRESS (scaffold destination only) |
| INV-QN-01 | `main_screen/Quiet Nearby at Cola Beach-3.png` | Quiet Nearby tab (Beach) | `QuietNearbyRoute` / `QuietNearbyScreen` | feature/quietnearby | Loaded, HIGH reference with a quieter alternative | L, E, insufficient evidence (`availability`, `status = unavailable`), no alternative, O, S, PD, SX, NC, ER | Hero source: `nearby_favourites[0]` from `/explore` (QuietNearbyResponse has no reference name/photo, CC-11). "(24 min)", "68% less crowded", "+18 min" have no contract fields: removed or replaced by `reasons[].text` (CC-11). "Best time" is Plus-only (`PredictionResponse.best_time`). "Quieter Alternative" only for `verified_quieter`. "Simulated" removed. Freshness/confidence copy missing (A-COPY-07). Pager dots, journey line (A-INV-12). Alert controls not drawn (A-INV-13). | IN_PROGRESS (scaffold destination only) |
| INV-QN-01M | `Mountain Theme/Mountain theme.png` | Quiet Nearby tab (Mountain variant of INV-QN-01) | Same as INV-QN-01 | feature/quietnearby | Loaded (Mountain tokens) | As INV-QN-01 | Same layout; green `primary`; crowd colours stay warm (semantic). Header "ROVA" with green angular mark: canonical lockup. Mountain palette proposed only (A-BRAND-02). | NOT_STARTED |
| INV-QN-02 | `Quiet Nearby UI/Cola Beach destination details-2.png` | Destination details | `DestinationRoute(destinationId)` / `DestinationScreen` | feature/destination | Loaded, LOW crowd | L, not found, crowd unavailable, crowd stale, O, PD, SX, NC, ER | Lockup above toolbar is a mockup mark (A-BRAND-01, A-INV-14). `DestinationDetail` has no travel time, no free best time; `opening_hours`, `related`, `provenance` not drawn (not shown except required attribution, A-INV-04). Navigate fires `navigation.geo_uri`. "View on map" casing (A-COPY-07). | NOT_STARTED |
| INV-QN-03 | `Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png` | Crowd insights (bottom sheet) | `CrowdInsightsRoute(destinationId)` as bottom sheet / `CrowdInsightsSheet` | feature/quietnearby | Plus user, Today, LOW | L, no forecast (`status = unavailable`), free user locked slot, current crowd unavailable/stale, O, ER, SX, NC | Forecast part Plus-only (`GET /crowds/predictions`, `403 plus_required`); locked-slot copy missing (A-COPY-08). Bar heights by level only (no intensity field, CC-11). Older Quiet Nearby layout behind the scrim is superseded by INV-QN-01. | NOT_STARTED |
| INV-QN-04 | `Quiet Nearby UI/ROVA saved beaches in South Goa-3.png` | Wishlist "Saved Places" (list layout) | `WishlistRoute` | feature/wishlist | Populated list | — | **Superseded** by INV-PRF-04 (profile board 16:51, grid with search) under rule 2. "Saved Places" title and spaced wordmark not used. | SUPERSEDED |
| INV-QN-05 | `Quiet Nearby UI/ROVA route to Cola Beach-1.png` | Route preview | Proposed `RoutePreviewRoute(destinationId, mode)` / `RoutePreviewScreen` | feature/destination | Drive selected, LOW crowd at destination | L, no route, PD (not offered), O (not offered), ER | No routing endpoint in 0.2.0 (`Navigation.geo_uri` only, `offline_routing_available = false`). Screen unreachable until CC-13 / A-INV-15; Navigate opens the external app directly. | BLOCKED (CC-13) |
| INV-QN-06 | `Quiet Nearby UI/ROVA South Goa crowd map-1.png` | Crowd map (map discovery) | `MapDiscoveryRoute(focusDestinationId?, regionId?)` / `MapDiscoveryScreen` | feature/destination | Loaded with heat layer and selected place | L, no crowd data, stale cells, O, PD, ER | Heat from `GET /crowds/heatmap?bbox=` (venue points, no radius); pins from `GET /destinations?lat&lon&radius_m`. Duplicate locate buttons, layers options, "Near you" chip (A-INV-12). Chip icon dot vs people (A-INV-12). | NOT_STARTED |
| INV-OFF-01 | `main_screen/Rove Offline Maps_ South Goa-1.png` | Offline Maps tab, library with a region | `OfflineMapsRoute` / `OfflineMapsScreen` | feature/offlinemaps | One installed region | Downloading card, update available, corrupt, low storage, ER | Dot-matrix mark (A-BRAND-01). "Demo map" removed. No bell/avatar drawn: shared header (A-INV-14). Overflow options, storage chip, info button not drawn (A-COPY-09, A-INV-17). Manifest path is `/maps/regions/{id}/manifest`. | IN_PROGRESS (scaffold destination only) |
| INV-OFF-02 | `Offline_Maps/02-search-destination.png` | Offline region search | `OfflineSearchRoute` / `OfflineSearchScreen` | feature/offlinemaps | Results for a query | Idle, L, no results, O, location denied, ER | Example distance shown only with permitted location (README). "example result", "Demo map" removed. `MapRegion` has no parent name (CC-18). Location button opt-in only. Group tab removed. | NOT_STARTED |
| INV-OFF-03 | `Offline_Maps/03-select-region.png` | Region selection and preview | `OfflineRegionRoute(regionId)` → proposed `regionId: String? = null` / `OfflineRegionScreen` | feature/offlinemaps | Region selected, 3D Plus selected (illustrative) | L, `bbox_only` boundary, no 2D package, 3D unavailable, not entitled (popup), O, signed out, low storage, ER | Default 2D (README). 3D Plus gated by `features.terrain_3d` and `TerrainManifestResponse.availability` (B-11). Boundary from `MapRegionDetail.boundary`; rectangle for `bbox_only`. "Demo map" removed. | NOT_STARTED |
| INV-OFF-04 | `Offline_Maps/04-download-progress.png` | Download progress | State of `OfflineRegionRoute` (same map instance) and library card / `DownloadProgressSheet` | feature/offlinemaps | Downloading 38% | Queued, paused, verifying, installed, failed, interrupted | Percentage from real bytes only. "Demo download" removed. Header person button not built (A-INV-14). Resume and failure copy missing (A-COPY-09). | NOT_STARTED |
| INV-OFF-05 | `Offline_Maps/05-downloaded-library.png` | Library (older layout) | `OfflineMapsRoute` | feature/offlinemaps | One installed region | — | **Superseded** by INV-OFF-01 (newer main-screen board). Four-tab bar with Group removed. | SUPERSEDED |
| INV-OFF-06 | `Offline_Maps/01-empty-library.png` | Library empty | `OfflineMapsRoute` E state | feature/offlinemaps | E | O | "Search a destination" vs "Add a region" placeholder (A-COPY-09). "Select area on map" needs `OfflineRegionRoute(regionId = null)` (route change). Group removed. Overflow not built (A-INV-17). | NOT_STARTED |
| INV-LA-01 | `local awareness/ROVA_Local_Awareness_01_Feed.png` | Local Awareness feed | `LocalAwarenessRoute(regionId?)` → proposed `placeId` / `LocalAwarenessScreen` | feature/localawareness | Populated (2 tips) | L, no area, E, photo missing (always, B-18), avatar missing, O, S, SX (voting), NC, 429, ER, vote failed | "ROVE" mark (A-BRAND-01). Contributor photos: no contract avatar; tip photos null (A-INV-05). No vote counts drawn. No community disclosure (A-COPY-10). Free limit / no refresh / Plus unlimited not applied (A-LA-01). Posting, reporting, deleting tips not drawn (A-INV-18). | NOT_STARTED |
| INV-LA-02 | `local awareness/ROVA_Local_Awareness_02_Filter.png` | Category filter menu | State of `LocalAwarenessRoute` / `LocalAwarenessFilterMenu` | feature/localawareness | Menu open | Selected category, filter active with menu closed, disabled while loading | Categories match the contract exactly (transport, expenses, food). Selection state, multi-select and clear not drawn: interim single-select with check (A-INV-18). Expenses icon has no exact Material match. | NOT_STARTED |
| INV-LA-03 | `local awareness/ROVA_Local_Awareness_03_Polaroid.png` | Tip detail ("polaroid") | `LocalAwarenessDetailRoute(insightId)` as full-screen dialog / `LocalAwarenessTipDialog` | feature/localawareness | Default | Not in cache (deep link, process death), removed, photo missing, O, large font | No `GET /local-awareness/{id}` (CC-03). Relative-time forms beyond "{n}h ago" (A-COPY-10). Ticket shape and paper texture (A-INV-04, Lane B). | NOT_STARTED |
| INV-FP-01 | `community footprints/ROVA_01_Community_Footprints.png` | Community Footprints feed | `CommunityFootprintsRoute` / `CommunityFootprintsScreen` | feature/footprints | Nearby tab, featured + compact row | L, E, no area, Nearby without location, O, S, signed out, ER | "Rove community" → "ROVA community". "Simulated" removed (B-24). FP chip naming vs "ROVA Points" (A-COPY-12) and scope (B-14). Bookmark = wishlist (A-INV-19). Inner screen with main header and no back arrow drawn: back added (A-INV-14). | NOT_STARTED |
| INV-FP-02 | `community footprints/ROVA_02_Leave_a_Footprint.png` | Leave a footprint | `LeaveFootprintRoute(destinationId?)` / `LeaveFootprintScreen` | feature/footprints | Form with two tags and a photo | Acquiring location, PD, low accuracy, submitting, success, not verified, O, SX, ER | Tags match the contract enum exactly. "Verified location" chip cannot be known before submit (CC-15). Photo section hidden (B-18). Share-with-community toggle and consent not drawn: footprints stay private (A-INV-19, A-COPY-11). | NOT_STARTED |
| INV-FP-03 | `community footprints/ROVA_03_Footprint_Details.png` | Footprint details | `CommunityFootprintDetailRoute(footprintId)` / `CommunityFootprintDetailScreen` | feature/footprints | Verified, anonymous | Not in cache, removed, O, ER | "Anonymous" matches the contract. No fetch-by-id (CC-15). Pager dots hidden (one photo). Relative date from `visited_on` (date only). | NOT_STARTED |
| INV-FP-04 | `community footprints/ROVA_04_FP_Wallet.png` | FP Wallet | `PointsWalletRoute` / `PointsWalletScreen` | feature/footprints | Balance, stats, three transactions | L, E, balance 0 (B-14), O, SX, ER | +50/+5/+1 and two reason types not in spec (B-19). Contributions/verified-visits counts and row subjects have no fields (CC-16). Labels for referral/reversal/adjustment missing (A-COPY-12). "View rewards" removed (B-20). | NOT_STARTED |
| INV-FP-05 | `community footprints/ROVA_05_Rewards.png` | Rewards (redemption catalogue) | `RewardsRoute` → proposed removal | — | Catalogue | — | Redemption not in spec (B-20); "Local experience" excluded; Plus for points bypasses the catalogue. Nothing built. | NOT_BUILT |
| INV-HG-01 | `hidden gems/Hidden Nearby Gem_ Cola Beach.png` | Hidden Nearby Gems (swipe stack) | `HiddenGemsRoute` / `HiddenGemsScreen` | feature/hiddengems | Front card with peek | L, not entitled (popup), E, end of stack, no area, photo missing, O (offline proof), SX, ER | Named contributor and avatar removed (anonymous footprints, A-COPY-13). Vote counts have no field (CC-19). Skip/Save/Unsave and heart semantics (A-INV-20). Heart → bookmark for consistency. `HiddenGemDetailRoute` proposed for removal. | NOT_STARTED |
| INV-PRF-01 | `profile boarding/ROVA beach travel app screens-2.png`, panel 1 | Profile (main) | `ProfileRoute` / `ProfileScreen` | feature/profile | Populated, free user banner | L, O, SX, ER, Plus-user banner | Typed "ROVA PLUS" → `RovaPlusLockup`. No `Me` photo field (CC-17). Footprint count has no total field (CC-17). Rows below 48 dp: extend targets. | NOT_STARTED |
| INV-PRF-02 | `profile boarding/ROVA beach travel app screens-2.png`, panel 2 | Edit profile | `EditProfileRoute` / `EditProfileScreen` | feature/profile | Populated | Saving, validation error, O, SX, ER | "Change photo" removed (no contract photo, B-18, CC-17). Email masked client-side. | NOT_STARTED |
| INV-PRF-03 | `profile boarding/ROVA beach travel app screens-2.png`, panel 3 | My Footprints | `MyFootprintsRoute` / `MyFootprintsScreen` | feature/footprints | Published (3 rows) | L, E, O, SX, ER, Drafts list | "Drafts" has no contract concept: interim = locally queued submissions (A-INV-19). "{n} votes" mapped to `helpful_count` (A-COPY-14). Totals missing (CC-17). Overflow options not drawn. | NOT_STARTED |
| INV-PRF-04 | `profile boarding/ROVA beach travel app screens-2.png`, panel 4 | Wishlist (populated grid) | `WishlistRoute` / `WishlistScreen` | feature/wishlist | Four saved places | E (INV-SYS-03), no search matches, L, O, pending sync, SX, ER | Supersedes INV-QN-04. Search filters locally. "Butterfly Reach" mockup typo. | NOT_STARTED |
| INV-PRF-05 | `Settings boarding/ROVA Beach travel app UI board-1.png`, panel 1 | Notifications inbox | `NotificationsRoute` / `NotificationsScreen` | feature/notifications | Today (2 unread), Earlier (1 read) | L, E, permission denied, O, SX, ER | "Local awareness" item has no contract type; "Offline map ready" is a local event merged into the inbox (A-INV-21, CC-17). Deep-link formats differ (A-INV-10). Banner photo has no asset (A-INV-04). No preferences entry on this screen. | NOT_STARTED |
| INV-PRF-06 | `Settings boarding/ROVA Beach travel app UI board-1.png`, panel 2 | Settings and Privacy | `SettingsRoute` / `SettingsScreen` | feature/settings | Beach + Light selected, contribution switch on (illustrative) | Sync failed, consent failed, O, SX, ER | Contribution switch blocked until disclosure copy and policy version exist (A-COPY-04, B-13). Other consents, replay intro, storage, export, distance unit not drawn (A-INV-21). Delete account confirmation copy missing (A-COPY-14). Privacy policy URL missing (A-INV-01). | NOT_STARTED |
| INV-PRF-07 | `Settings boarding/ROVA Beach travel app UI board-1.png`, panel 3 | Help and Support | `HelpSupportRoute` / `HelpSupportScreen` | feature/support | Four collapsed questions | Contact not configured (A-CONTACT-01), O, ER | Answers not drawn (A-COPY-14). Travel-agency contact not drawn (A-INV-21). "Contact support" = email intent; the in-app form has no layout. | NOT_STARTED |
| INV-PRF-08 | `ROVA PROFILE/ROVA Plus Traveler Profile.png` | Profile (older layout) | `ProfileRoute` | feature/profile | Populated | — | **Superseded** by INV-PRF-01 (16:51 vs 15:50). Handle "@tirthc27" has no field; spaced "R O V A  P L U S" forbidden. | SUPERSEDED |
| INV-PLUS-01 | `ROVA PLUS/Four ROVA Plus modal concepts (1).png`, page behind all four panels | Plus page (full screen) | Not built as a page; parts reused in `PlusPlansRoute` / `PlusUpgradeRoute` dialog | feature/plus | Monthly selected | — | Full-screen paywall not built (KIRO_LOCAL compact popups). Trip planning, organise trips, offline access, Yearly, "Save 16%" removed (B-21). Tagline deletion-only (A-COPY-15). "ROVA PLUS⁺" → `RovaPlusLockup`. | NOT_BUILT (as a page) |
| INV-PLUS-02 | `ROVA PLUS/Four ROVA Plus modal concepts (1).png`, panel 1 | Trip pass dialog | `TripPassRoute` (dialog) / `TripPassDialog` | feature/plus, feature/billing | 3 days, total | Max quantity reached, not purchasable, O | Price, unit and minimum from `PlanOut`; total is display-only; Play price authoritative. Multi-quantity (B-16, A-BILL-02). | NOT_STARTED |
| INV-PLUS-03 | `ROVA PLUS/Four ROVA Plus modal concepts (1).png`, panel 2 | "Your subscription" sheet | Proposed `SubscriptionRoute` (bottom sheet) / `SubscriptionSheet` | feature/plus | Active monthly | Grace, on hold, paused, expired, revoked, refunded, Trip Pass, creator grant, O | Status labels and non-renewing wording missing (A-COPY-15). Billing history has no endpoint: Play order history (A-INV-16). | NOT_STARTED |
| INV-PLUS-04 | `ROVA PLUS/Four ROVA Plus modal concepts (1).png`, panel 3 | Purchase success | State of the purchase flow (no route) | feature/plus | Trip Pass success | Monthly success, demo label | Monthly detail line missing (A-COPY-15). "View receipt" → Play order history (A-INV-16). | NOT_STARTED |
| INV-PLUS-05 | `ROVA PLUS/Four ROVA Plus modal concepts (1).png`, panel 4 | Payment unsuccessful | State of the purchase flow (no route) | feature/plus | Failure | Pending, cancelled (silent) | Pending and restore-result copy missing (A-COPY-15). | NOT_STARTED |
| INV-PLUS-06 | `ROVA PLUS/ROVA Plus Amalfi travel app mockup.png` | Plus paywall (older, full screen) | Not built as a page; source of feature strings and the Trip Pass card | feature/plus | Default | — | "Unlimited Local Awareness" removed (A-LA-01). Spaced "R O V A  P L U S" → lockup. Amalfi photo is not a ROVA destination. Compact dialog composition needs approval (A-INV-16). | NOT_BUILT (as a page) |
| INV-CR-01 | `Referral pagess/ROVA_Creator_Program.png` | Creator Program | `CreatorProgramRoute` / `CreatorProgramScreen` | feature/creator | Not applied | L, terms not published (B-17), full, pending, rejected, suspended, O, SX, ER | "Rove" mark. "unlock your trip" / "paid referrals" vs review-only eligibility (A-COPY-16). "Program" vs "Programme". Capacity vs remaining spots (A-INV-22). | NOT_STARTED |
| INV-CR-02 | `Referral pagess/ROVA_Creator_Application.png` | Creator application (bottom sheet) | `CreatorApplicationRoute` as bottom sheet over INV-CR-01 / `CreatorApplicationSheet` | feature/creator | Empty form | Field errors, submitting, submitted, terms mismatch, O, SX, ER | Fields match `ApplicationCreate`. Audience range labels not drawn (A-COPY-16). Banner art (A-INV-04). | NOT_STARTED |
| INV-CR-03 | `Referral pagess/ROVA_Creator_Dashboard.png` | Creator Dashboard | `CreatorDashboardRoute` / `CreatorDashboardScreen` | feature/creator | Active creator, 684 / 2,500 | L, not a creator, eligibility recorded, suspended, O, SX, ER | No referral link (A-LINK-01): share code only. "Referral activity" target not drawn: proposed route, row hidden (A-INV-22). Eligibility states not drawn (A-COPY-16). | NOT_STARTED |
| INV-BRAND-01 | `ROVA Logo/ROVA Brand Preview.png` | Brand asset preview board (not a screen) | `core/brand` components | core/brand | Variants, exports, adaptive masks, minimum widths | — | Preview PNG only. Tracing is forbidden; vector masters still missing (A-BRAND-01). Lists Standalone symbol, Connected wordmark, Horizontal lockup, Stacked lockup, Monochrome and Inverted variants, App icon 512/1024, Social profile 1024, adaptive masks (Circular, Square, Squircle, Themed monochrome), minimum widths (symbol 24 px, wordmark 88 px, horizontal 144 px, stacked 96 px). Colours Espresso Brown #432719, Burnt Terracotta #BD623E, Warm Ivory #FAF3E7. | BLOCKED (A-BRAND-01) |

<!-- INVENTORY_TABLE_END -->

Totals: 55 rows. 52 rows are screen panels (the other three are the shared chrome INV-NAV-01, the Mountain variant INV-QN-01M and the brand board INV-BRAND-01). Of the 52 panels, 3 are superseded (INV-QN-04, INV-OFF-05, INV-PRF-08), 3 are not built (INV-FP-05, INV-PLUS-01, INV-PLUS-06 as pages) and 1 is blocked (INV-QN-05). 45 panels are build targets.

## Required screens with no reference

These are required by KIRO_LOCAL or NAVIGATION_ROUTES but no reference draws them. Their routes exist (or are proposed) and each has an interim rule in its spec. No copy is invented for them.

| Route | Required by | Interim | Spec |
|---|---|---|---|
| `SearchRoute(purpose)` | KIRO_LOCAL search and manual area | Offline search layout reused (A-INV-09) | `explore.md` |
| `NotificationPreferencesRoute` | KIRO_LOCAL notification preferences, alert controls | Settings row-with-switch pattern; labels missing (A-INV-21, A-COPY-14) | `profile-settings.md` |
| `OfflineViewerRoute(regionId)` | KIRO_LOCAL offline viewer | Full-screen map with toolbar and attribution (A-INV-17) | `offline-maps.md` |
| `OfflineStorageRoute` | KIRO_LOCAL storage management | Reached from the storage chip; layout not drawn (A-INV-17) | `offline-maps.md` |
| `TerrainRoute(regionId?)` | KIRO_LOCAL advanced 3D terrain | 2D/3D toggle is the only drawn control | `offline-maps.md` |
| `PrivacyRoute` | NAVIGATION_ROUTES | Unused: the Settings and Privacy screen holds the privacy controls (A-INV-21) | `profile-settings.md` |
| Crowd alert subscription control | KIRO_LOCAL alert controls | Not built until placed (A-INV-13) | `quiet-nearby-destination.md` |
| Local Awareness post, report, delete | Contract endpoints exist | Not built (A-INV-18) | `local-awareness.md` |
| Referral code entry (`POST /creators/referrals`) | Contract endpoint exists | Not built (A-INV-22) | `creator.md` |
| Referral activity list | Dashboard row | Proposed route, row hidden (A-INV-22) | `creator.md` |
| Delete-account and sign-out confirmations | Hard-to-reverse actions | Dialog local to the screen, copy missing (A-COPY-14) | `profile-settings.md` |
| Compact Plus upgrade/plans dialog | KIRO_LOCAL compact popups | Composed from approved parts (A-INV-16) | `plus.md` |

## Proposed route changes

`Routes.kt` is owned by Lane A and is **not edited here**. These proposals need a Lane A change to `Routes.kt` and `NAVIGATION_ROUTES.md` in one commit.

### New routes

| Proposed route | Arguments | Presentation | Owner (feature / Lane) | Reached from | Reason | Blocked by |
|---|---|---|---|---|---|---|
| `RoutePreviewRoute` | `destinationId: String`, `mode: String = "drive"` (`"drive"` \| `"walk"`) | Screen | feature/destination, Lane G | Navigate on INV-QN-01/02 (only once routing exists) | INV-QN-05 has no route | CC-13 (no routing endpoint). Do not register before then. |
| `SubscriptionRoute` | none | Bottom-sheet dialog | feature/plus, Lane I | Settings "Manage subscription" (Plus users), Profile Plus banner (Plus users) | INV-PLUS-03 has no route | — |
| `CreatorReferralActivityRoute` | none | Screen | feature/creator, Lane I | Creator Dashboard "Referral activity" | Row in the approved layout leads nowhere | Target layout and status labels (A-INV-22). Register only with an approved layout. |

### Changed routes

| Route today | Proposed | Owner | Reason |
|---|---|---|---|
| `OfflineRegionRoute(regionId: String)` | `OfflineRegionRoute(regionId: String? = null)` | feature/offlinemaps, Lane D | "Select area on map" (INV-OFF-06) opens selection with no region. The same route hosts the download progress state (INV-OFF-04) so the map is not remounted (README). |
| `LocalAwarenessRoute(regionId: String? = null)` | `LocalAwarenessRoute(placeId: String? = null)` | feature/localawareness, Lane F | The contract scopes by `place_id` (`PlaceRef`), not by a region id. Rename only. |
| `CrowdInsightsRoute(destinationId)` | Same signature, register as a bottom-sheet destination | feature/quietnearby, Lane G | INV-QN-03 is a sheet |
| `CreatorApplicationRoute` | Same signature, register as a bottom-sheet destination over `CreatorProgramRoute` | feature/creator, Lane I | INV-CR-02 is a sheet |
| `LocalAwarenessDetailRoute(insightId)` | Same signature (optionally rename to `reportId`), register as a full-screen dialog destination | feature/localawareness, Lane F | INV-LA-03 is a dialog over the blurred feed |
| `PlusUpgradeRoute(feature)`, `PlusPlansRoute` | Same signatures, bottom-sheet dialogs | feature/plus, Lane I | Compact sheet (A-INV-16) |

### Routes proposed for removal

| Route | Owner | Reason |
|---|---|---|
| `HiddenGemDetailRoute(gemId)` | Lane A with Lane I | The contract has no gem entity: Hidden Gems are `DestinationSummary` items (`is_hidden_gem = true`). Cards open `DestinationRoute(destinationId)`. |
| `RewardsRoute` | Lane A with Lane F | INV-FP-05 (redemption) is not built (B-20). No other screen needs it. |

### Deep links (A-INV-10)

The Android parser and the backend `deep_link` values disagree. Lane A and Kiro Cloud must agree on one form before notification links can open:

| Backend (`API_ROUTES.md`) | Android parser (`NAVIGATION_ROUTES.md`) |
|---|---|
| `rova://destinations/{id}` | `rova://destination/{id}` |
| `rova://quiet-nearby` | none |
| `rova://notifications` | `rova://notifications` (match) |
| `rova://plus` | `rova://plus` (match) |
| `rova://creator` | `rova://creator/dashboard` |
| `rova://maps/regions/{id}` | `rova://offline-maps` (no id) |
| `rova://local-awareness/{id}` | `rova://local-awareness/{insightId}` (match, but no fetch-by-id, CC-03) |
| `rova://footprints/{id}` | none (and no fetch-by-id, CC-15) |
| none | `rova://crowd-insights/{id}` |

## Navigation structure as shown in references

### Bottom tabs

| Reference (date) | Tabs, left to right, with icons | Selected style |
|---|---|---|
| `Mountain Theme/Mountain theme.png` (12-17 16:31) | Explore (house), Quiet Nearby (compass), Offline (tray with down arrow) | Large `primary` pill with icon and label |
| `main_screen/Quiet Nearby at Cola Beach-3.png` (12-16 20:36) | Same three | Large pill with icon and label |
| `main_screen/Explore Rova_ Tirthan Valley hidden gems-2.png` (12-16 20:35) | Same three | Small pill behind the icon, coloured label |
| `main_screen/Rove Offline Maps_ South Goa-1.png` (12-16 20:35) | Same three, wave-topped bar | Small coral pill behind the icon |
| `Offline_Maps/01`–`05` (12-16 15:43) | Explore (compass), Quiet Nearby (pin, leaf or pin-with-signal), **Group** (people), Offline (download or cloud download) | Coral blob or pill |

Build: three tabs Explore / Quiet Nearby / Offline with the house, compass and download icons and the large selected pill (newest). Group is removed (KIRO_LOCAL; B-22). The bottom bar shows only on the three tab roots (NAVIGATION_ROUTES). No inner-screen reference draws it except the older Offline flow boards, which are superseded on this point.

### Header actions

| Surface | Drawn header | Build |
|---|---|---|
| Explore, Quiet Nearby (Beach and Mountain) | Mark + wordmark at the left, bell in a rounded square, avatar | `RovaMainHeader`: canonical lockup, bell (unread dot from `unread_count`), avatar |
| Offline Maps tab (main board) | Dot-matrix wordmark only | Shared main header with bell and avatar (A-INV-14) |
| Offline flow boards | Back blob + wordmark + location blob (search); back + wordmark (select); wordmark + person blob (progress); wordmark + overflow (empty) | Standard back toolbar without logo on inner screens; person and overflow buttons not built (A-INV-14, A-INV-17) |
| Community Footprints (all five boards) | Full main header (mark, "Simulated", bell, avatar) on inner screens, back arrow on a second row (except the feed) | Kept as drawn, back added to the feed (A-INV-14) |
| Local Awareness feed, Creator screens | Back arrow + lockup, no title | Back + canonical lockup |
| Destination details, Crowd map | Lockup row above a back + title toolbar | As drawn with canonical lockup (A-INV-14) |
| Saved Places (superseded), Route preview | Centred mark + wordmark | Not built / blocked |
| Hidden Gems | Back chevron + heart, no logo | As drawn (bookmark icon) |
| Profile board, Settings board, trio Wishlist, setup state boards | Back arrow + uppercase monospace title, no logo | `RovaToolbar` |
| Plus dialogs | Text heading and close only | As drawn; `RovaPlusLockup` only in the composed plans sheet |

### How Profile and Notifications are reached

- **Profile:** the avatar in the main header on Explore and Quiet Nearby (and on the Community Footprints boards). The older download-progress board draws a person button instead (not built). Profile has a back arrow, so it is an inner screen pushed over the current tab, not a tab. From Profile: Edit profile (button), My Footprints, Wishlist, Notifications, Settings & Privacy, Help & Support, Sign out (menu rows), Explore Plus (banner), and, interim, the two stat cards.
- **Notifications:** the bell in the main header (unread dot) and the Profile menu row "Notifications". Settings "Notifications" leads to notification **preferences**, not the inbox. The inbox has no preferences entry drawn.
- **Wishlist:** Profile menu row and Profile "Saved places" stat card. NAVIGATION_ROUTES also lists Quiet Nearby; no Quiet Nearby control opens it in the references (the bookmarks toggle items).
- **Points wallet:** Community Footprints FP chip only.
- **Creator Programme:** Explore "Refer a Friend" card only.
- **Plus:** locked feature entries (Explore hero, crowd-insights forecast, 3D Plus toggle), Profile banner, Settings "Manage subscription".

## Global discrepancies

| # | Topic | References | Resolution |
|---|---|---|---|
| G-01 | Mockup logos and marks (angular "M", two triangles, dot-matrix wordmark, spaced "R O V A", two-peak mountain, swash wordmark, mountain-wave mark, "ROVA PLUS⁺") | nearly all | Canonical `core/brand` components only; masters missing (A-BRAND-01) |
| G-02 | Spelling "Rove", "ROVE", "Rova" | main screens, Local Awareness, Community Footprints, Creator, Offline | "ROVA" / "ROVA Plus" in all copy (rule 5, B-23) |
| G-03 | "Simulated", "Demo map", "Demo download", "example result" labels | Quiet Nearby, Community Footprints, Offline | Removed (rule 6, B-24). The real demo mode has its own permanent ribbon (DEMO_MODE.md). |
| G-04 | Group tab | Offline flow boards, Offline README | Removed (KIRO_LOCAL, B-22) |
| G-05 | Typography: geometric sans (main, Quiet Nearby, Local Awareness, Footprints, Hidden Gems, Creator) vs technical monospace (onboarding, setup, states, profile, settings, Plus) | — | A-INV-07, A-BRAND-03 |
| G-06 | Inner-screen header patterns differ (see "Header actions") | — | Each screen follows its reference; one pattern needs owner approval (A-INV-14) |
| G-07 | Toolbar title style: uppercase monospace vs sentence case vs two-colour large titles | Profile/Settings vs Quiet Nearby state vs Explore family | A-INV-14 |
| G-08 | Save icon: bookmark (most, and all newer screens) vs heart (Hidden Gems, older Profile, superseded crowd-insights background) | — | Bookmark everywhere |
| G-09 | Points naming: "ROVA Point(s)" (Explore) vs "FP" / "Footprint points" (Footprints, Wallet, Rewards) | — | Owner to choose (A-COPY-12) |
| G-10 | Points values: +1 / +10 (Explore, KIRO_LOCAL) vs +50 / +5 / +1 (Wallet) | — | Spec values (B-19) |
| G-11 | Who earns footprint points | Wallet implies everyone; KIRO_LOCAL places points under creators | B-14 (default creators only) |
| G-12 | Plus scope: trip planning, organise trips, offline access (modal board); Unlimited Local Awareness (Amalfi); KIRO_LOCAL three features | — | KIRO_LOCAL wins (B-21, A-LA-01, A-COPY-15) |
| G-13 | Yearly plan "₹4,999/year", "Save 16%" | Modal board | Removed (B-21) |
| G-14 | Full-screen Plus pages vs compact popups | Both Plus boards | Compact sheet from approved parts (A-INV-16) |
| G-15 | Local Awareness free limit (onboarding rules §7) vs Local Awareness free (KIRO_LOCAL) vs no quota (contract) | — | Not applied (A-LA-01, CC-03) |
| G-16 | Contributor identity: photos and names on Local Awareness and Hidden Gems vs anonymous footprints and no avatar field in the contract | — | Initials or person icon; names removed where anonymous (A-INV-05) |
| G-17 | Photo-led layouts for user content vs `photo_url` always null (B-18) | Local Awareness, Footprints, My Footprints | `PhotoUnavailable` or the destination's licensed photo where the subject is a destination (A-INV-05) |
| G-18 | Photo attribution never drawn | all photo screens | Required; pattern missing (A-INV-04) |
| G-19 | Decorative photography and illustrations with no asset (settings banners, creator and rewards heroes, snowy peaks on Beach boards, setup art, paper texture) | many | Omitted or flat until assets exist (A-INV-04) |
| G-20 | Fields assumed by earlier drafts that the contract lacks (occupancy %, travel time, free best time, relative reduction, reference place summary, profile photo, totals, ledger subjects, gem votes) | Quiet Nearby, Profile, Wallet, Hidden Gems | Hidden or replaced by server text (CC-11, CC-16, CC-17, CC-19) |
| G-21 | Deep-link format mismatch Android vs backend | — | A-INV-10 |
| G-22 | No fetch-by-id for Local Awareness tips and community footprints, while deep links exist | — | CC-03, CC-15 |
| G-23 | Wishlist layout list (15:21) vs grid (16:51); Profile layout (15:50) vs board (16:51) | — | Newer wins (INV-PRF-04, INV-PRF-01) |
| G-24 | Crowd label casing, "View on Map" vs "View on map" | Quiet Nearby family | A-COPY-07 |
| G-25 | Mockup data that names excluded concepts ("Cabo de Rama Trail", "Scenic coastal trail with cliff views.") | Footprints, Wallet | Server data; the catalogue must not create trail listings (CC-09) |
| G-26 | First-run order: Mountain rules §5 sign-in first vs onboarding rules intro first | — | Intro first (A-INV-02) |
| G-27 | Distances shown without location permission | Offline search ("~3,702 km"), Hidden Gems, Wishlist (old) | Only with a permitted device location (README, KIRO_LOCAL) |
| G-28 | Mockup status bars ("10:24", "9:41", "12:30", battery %) | most boards | OS content, ignored |
| G-29 | Android domain models differ from the contract (Local Awareness, heat cell radius, crowd UNKNOWN vs null, `PlusFeature.LOCAL_AWARENESS_UNLIMITED`, notification types, footprint status, creator follower counts vs `audience_range`) | `android/core/model` | Lane C reconciliation; listed in each spec and the research doc |
| G-30 | Bottom bar drawn on Offline inner flow screens | Offline 02–04 | Hidden on inner screens (NAVIGATION_ROUTES) (A-INV-14) |

## Coverage check

Every file under `ROVA_UI/` (read-only) with its modification time and inventory IDs. 41 PNGs, all inventoried.

| File | Modified | Inventory IDs |
|---|---|---|
| `auth/exec-8f490569-6e9b-410c-939a-29d2832e97ff.png` | 2026-12-17 16:26 | INV-AUTH-01 |
| `community footprints/ROVA_01_Community_Footprints.png` | 2026-12-17 01:01 | INV-FP-01 |
| `community footprints/ROVA_02_Leave_a_Footprint.png` | 2026-12-17 01:01 | INV-FP-02 |
| `community footprints/ROVA_03_Footprint_Details.png` | 2026-12-17 01:01 | INV-FP-03 |
| `community footprints/ROVA_04_FP_Wallet.png` | 2026-12-17 01:01 | INV-FP-04 |
| `community footprints/ROVA_05_Rewards.png` | 2026-12-17 01:01 | INV-FP-05 |
| `hidden gems/Hidden Nearby Gem_ Cola Beach.png` | 2026-12-17 15:11 | INV-HG-01 |
| `local awareness/ROVA_Local_Awareness_01_Feed.png` | 2026-12-17 14:30 | INV-LA-01 |
| `local awareness/ROVA_Local_Awareness_02_Filter.png` | 2026-12-17 14:30 | INV-LA-02 |
| `local awareness/ROVA_Local_Awareness_03_Polaroid.png` | 2026-12-17 14:30 | INV-LA-03 |
| `main_screen/Explore Rova_ Tirthan Valley hidden gems-2.png` | 2026-12-16 20:35 | INV-EXP-01, INV-NAV-01 |
| `main_screen/Quiet Nearby at Cola Beach-3.png` | 2026-12-16 20:36 | INV-QN-01, INV-NAV-01 |
| `main_screen/Rove Offline Maps_ South Goa-1.png` | 2026-12-16 20:35 | INV-OFF-01, INV-NAV-01 |
| `Mountain Theme/Mountain theme.png` | 2026-12-17 16:31 | INV-QN-01M, INV-NAV-01 |
| `Offline_Maps/01-empty-library.png` | 2026-12-16 15:43 | INV-OFF-06 |
| `Offline_Maps/02-search-destination.png` | 2026-12-16 15:43 | INV-OFF-02 |
| `Offline_Maps/03-select-region.png` | 2026-12-16 15:43 | INV-OFF-03 |
| `Offline_Maps/04-download-progress.png` | 2026-12-16 15:43 | INV-OFF-04 |
| `Offline_Maps/05-downloaded-library.png` | 2026-12-16 15:43 | INV-OFF-05 |
| `Onboarding/ROVA_Onboarding_01_Quiet_Nearby.png` | 2026-12-17 16:13 | INV-ONB-01 |
| `Onboarding/ROVA_Onboarding_02_Discovery.png` | 2026-12-17 16:13 | INV-ONB-02 |
| `Onboarding/ROVA_Onboarding_03_Offline_Maps.png` | 2026-12-17 16:13 | INV-ONB-03 |
| `profile boarding/ROVA beach travel app screens-2.png` (4 panels) | 2026-12-17 16:51 | INV-PRF-01, INV-PRF-02, INV-PRF-03, INV-PRF-04 |
| `Quiet Nearby UI/Cola Beach destination details-2.png` | 2026-12-17 15:17 | INV-QN-02 |
| `Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png` | 2026-12-17 15:21 | INV-QN-03 |
| `Quiet Nearby UI/ROVA route to Cola Beach-1.png` | 2026-12-17 15:21 | INV-QN-05 |
| `Quiet Nearby UI/ROVA saved beaches in South Goa-3.png` | 2026-12-17 15:21 | INV-QN-04 |
| `Quiet Nearby UI/ROVA South Goa crowd map-1.png` | 2026-12-17 15:17 | INV-QN-06 |
| `Referral pagess/ROVA_Creator_Application.png` | 2026-12-16 20:48 | INV-CR-02 |
| `Referral pagess/ROVA_Creator_Dashboard.png` | 2026-12-16 20:48 | INV-CR-03 |
| `Referral pagess/ROVA_Creator_Program.png` | 2026-12-16 20:48 | INV-CR-01 |
| `ROVA Logo/ROVA Brand Preview.png` | 2026-12-17 17:03 | INV-BRAND-01 |
| `ROVA PLUS/Four ROVA Plus modal concepts (1).png` (page + 4 panels) | 2026-12-17 16:56 | INV-PLUS-01, INV-PLUS-02, INV-PLUS-03, INV-PLUS-04, INV-PLUS-05 |
| `ROVA PLUS/ROVA Plus Amalfi travel app mockup.png` | 2026-12-17 15:51 | INV-PLUS-06 |
| `ROVA PROFILE/ROVA Plus Traveler Profile.png` | 2026-12-17 15:50 | INV-PRF-08 |
| `Settings boarding/ROVA Beach travel app UI board-1.png` (3 panels) | 2026-12-17 16:51 | INV-PRF-05, INV-PRF-06, INV-PRF-07 |
| `Setup Screen/ROVA Beach Name Setup Screen-1.png` | 2026-12-17 16:39 | INV-SET-01 |
| `Setup Screen/ROVA beach permissions onboarding screen.png` | 2026-12-17 16:43 | INV-SET-03 |
| `Setup Screen/ROVA Beach travel app trio-2.png` (3 panels) | 2026-12-17 16:59 | INV-SYS-01, INV-SYS-02, INV-SYS-03 |
| `Setup Screen/ROVA Offline, Location, and Error Screens-1.png` (3 panels) | 2026-12-17 16:59 | INV-SYS-04, INV-SYS-05, INV-SYS-06 |
| `Setup Screen/ROVA theme setup_ beach or mountain-2.png` | 2026-12-17 16:39 | INV-SET-02 |

Non-PNG files in `ROVA_UI/`:

| File | Modified | Use |
|---|---|---|
| `KIRO_LOCAL.md` | 2026-12-17 17:22 | Binding brief (rule 1) |
| `ROVA Logo/ROVA_LOGO_AND_BRAND_ASSET_RULES.md` | 2026-12-17 17:03 | Brand rules |
| `Mountain Theme/ROVA_MOUNTAIN_THEME_RULES.md` | 2026-12-17 16:34 | Mountain rules (palette proposed) |
| `Onboarding/ROVA_ONBOARDING_DESIGN_RULES.md` | 2026-12-17 16:12 | Onboarding rules (§7 Local Awareness limit, see A-LA-01) |
| `Offline_Maps/README.md` | 2026-12-16 15:43 | Offline flow rules (Group reference overridden) |
| `boundaries.ps1` | 2026-12-17 19:23 | **Not a reference.** The file has a `.ps1` name but contains Kotlin test source (`DataStoreUserPreferencesRepositoryTest`, package `com.rova.core.data.preferences`). It appears to be misplaced in the read-only folder. Left untouched; flagged for the coordinator. |
