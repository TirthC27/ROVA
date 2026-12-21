# Android UI fidelity

## Current private review

[Updated private APK](../../android/build/outputs/ROVA-private-updated.apk) · [41 comparison boards](ui-verification/pass2/gallery/README.md) · [Download review ZIP](../../android/build/outputs/ROVA-screen-review.zip) · [Measurements and gaps](ui-verification/pass2/gallery/MEASUREMENTS.md)

The installed APK and the delivery file have identical SHA-256 hashes. The targeted suite passed 138 tests across 11 modules. The emulator ran at 720 × 1600 and 300 dpi, with an extra Explore check at 720 × 1280. The comparison sheets preserve the original aspect ratios at a common display height. See the gallery for previous captures, partial coverage and isolated states. Pixel accuracy remains open.

The traveller, creator and Plus accounts have six, five and two saved destinations respectively. Sign-out now clears cached account data. Sign out once after upgrading a device that used the previous build. The Quiet Nearby layout remains unchanged. Rewards redemption and in-app routing are deferred pending integrations. Keep this build private.

## Previous private review

[Open side-by-side comparisons](ui-verification/review/index.html) · [Offline gallery](../../android/build/outputs/ROVA-review-gallery.zip) · [Private APK](../../android/build/outputs/ROVA-private-review.apk)

The gallery covers 41 boards with 51 distinct emulator captures across incremental builds. Isolated native views cover states that would otherwise require onboarding, account edits or payment outcomes. Some boards have only partial coverage. No screen has been certified as a pixel match. The source images retain their original frames, proportions and multiple panels. Each board has notes on remaining differences.

The installed demo debug APK and the local artifact have SHA-256 `540efcf4c8b667c32574644e3cac8599a577a6b124757b6f1bf8327b4b182cf4`. The build and the opt-in DesignCaptureTest passed. Explore and Quiet Nearby fit without vertical scrolling on the final build at 720 × 1600 and 720 × 1280 at 300 dpi. The test captures establish coverage only. They do not assert visual equality.

Rewards lacks an offer catalogue and redemption integration. Route preview lacks an in-app route data provider. External navigation remains available. The brand board is an asset review. Follow [owner corrections](OWNER_UI.md) for conflicts with older specifications.

## Earlier review

**36 compared · 2 partial · 2 blocked · 1 asset board.** The 38 comparison images include both partial boards. Only changed screens and new evidence were captured again. **Compared** means the app was checked visually, with remaining differences noted. **Partial** covers an incomplete board or state. **Blocked** identifies a missing product capability. Brand preview is an asset check. The Needs column classifies UI work, missing source assets, functional changes or configuration. No screenshot is a pixel-match certification.

[Demo APK](../../android/build/outputs/ROVA-demo-debug.apk) · API 36 emulator · 720 × 1600 at 280 dpi · 720 × 1280 at 130% text for compact checks. Kiro Cloud demo ran through adb reverse on port 8000. Original mockup frames and differing aspect ratios are retained. Older unchanged comparisons remain from the preceding builds. No backend or contract changes.

## Remaining dependencies

- **Function** — Rewards needs a catalogue, eligibility and redemption service (B-20). The current points balance does not provide those. Route preview needs routing modes, duration, distance, line geometry and attribution (CC-13). Navigate continues to hand off to the existing external app. No fabricated offers or journeys.
- **Config** — For general coverage, supply a licensed online style, tile access and credits for the intended environment. Demo deliberately has no online style. Installed packages supply tiles within bounds. The demo labels overlays without a base map. For Agonda the Goa package covered the point while the South Goa package did not. A covering package is needed to preview tiles during a first download. The extra Goa and North Goa downloads used for these checks were removed afterwards. The original South Goa package remains.
- **Verification** — Live data varies. Empty account collections, missing tip photos and unsimulated payment outcomes are evidence gaps. No payment or account reset was performed. Long collections remain scrollable. Original keyboard and dark-theme checks are retained. Extreme font scales, all transitions and other screen sizes are unverified.
### Targeted checks

- 34 tests passed across destination details, offline regions, Quiet Nearby and crowd insights. The signed APK installed over the preceding build. Selecting a crowd pin changed the card and opened its destination.
- Both viewport checks showed Explore’s three action cards, Quiet Nearby’s hero, alternative and favourites row, and the single-package map library without a vertical swipe. Compact Quiet Nearby uses a location chip beside the title, short credits and horizontal favourites. A vertical swipe at 130% did not move the content. Alerts are available from the bell beside Quiet Nearby. Multiple downloads and extra destination collections remain scrollable.
- SHA-256 of the local APK is `c5424428cf3ad4edd44620b255058550bec988bd36d0ec59c66be2d93d2fde5e`.

## Original asset handoff

The repository does not specify production filenames or master raster sizes. These are proposed delivery names and minimum export targets, not claims about the originals. For vectors keep the approved viewBox and aspect ratio. Font files have no pixel dimensions. Pixel targets allow high-density rendering. No new branding was drawn.

| Delivery filename | Format | Dimensions or sizing target | Affected screens |
|---|---|---|---|
| rova_symbol.svg | SVG | Original viewBox, 30 dp display height | Headers, splash, brand preview |
| rova_wordmark_10.svg | SVG | Original viewBox, 22 dp display height | Sign-in, intro, setup, main tabs |
| rova_horizontal.svg | SVG | Original viewBox, 30 dp display height | Main headers, brand preview |
| rova_stacked.svg | SVG | Original viewBox, fit 144 × 144 dp | Splash if stacked treatment is approved |
| rova_plus_lockup.svg | SVG or approved spacing spec | Original viewBox, 26 dp display height | Plus, subscription, profile banner. Canonical mark plus text only |
| rova_launcher_foreground.svg, rova_launcher_monochrome.svg | SVG | 108 × 108 dp each, center artwork inside 66 dp safe circle | Launcher, system splash |
| rova_display_semibold.ttf, rova_body_regular.ttf, rova_body_medium.ttf, rova_technical_regular.ttf | TTF or OTF | Scalable, weights 600, 400, 500 and 400 respectively | All screens, especially onboarding, profile and Plus |
| signin_sunset.webp | WebP | 1440 × 3200 px full bleed | Sign-in |
| google_signin_g.svg | Official Google SVG | Original square viewBox, 20 × 20 dp | Sign-in |
| intro_quiet.svg, intro_discovery.svg, intro_offline.svg | Layered SVG | 320 × 440 design units each, separate paths and pins | Intro pages 1–3 |
| setup_tag.svg, setup_permissions.svg | Layered SVG | 320 × 144 units each | Name and permission setup |
| theme_beach.webp, theme_mountain.webp | WebP | 1470 × 600 px each | Theme setup and settings |
| header_beach.webp, header_mountain.webp | Transparent WebP | 960 × 600 px each | Settings, help, notifications, Quiet Nearby, community |
| explore_local_awareness.webp | WebP | 720 × 1120 px | Explore editorial card |
| creator_coast.webp, creator_dashboard.webp | WebP | 1440 × 900 px each | Creator program and dashboard |
| creator_plane.webp | Transparent WebP | 1440 × 400 px | Creator application |
| plus_amalfi.webp | WebP | 1440 × 1900 px | Plus paywall and modal backdrop |
| profile_plus.webp | WebP | 1336 × 504 px | Profile Plus banner |
| state_offline.svg, state_location.svg, state_error.svg | SVG | 240 × 160 design units each | Offline, location unavailable and loading error |
| rewards_stay.webp | WebP | 1440 × 840 px | Rewards catalogue, pending product support |

Account portraits, community posts, place photographs and map tiles are runtime content. They require authorized sources and attribution. No static filenames are assigned to those records.

## Reference results

| Reference | Android route | Reference and demo | Status | Needs | Remaining differences |
|---|---|---|---|---|---|
| exec-8f490569-6e9b-410c-939a-29d2832e97ff.png | SignInRoute | [Compare](ui-verification/comparisons/ui-01.jpg) | Compared | Asset | Sunset and Google icon absent. Demo accounts use a bounded list. |
| ROVA_01_Community_Footprints.png | CommunityFootprintsRoute | [Compare](ui-verification/comparisons/ui-02.jpg) | Compared | UI, Function, Asset | Feed includes server credits and filters. Header and verified badge differ. |
| ROVA_02_Leave_a_Footprint.png | LeaveFootprintRoute | [Compare](ui-verification/comparisons/ui-03.jpg) | Compared | UI, Function | Live place choices and consent disclosure use space reserved for photo upload. Submit stays pinned. |
| ROVA_03_Footprint_Details.png | CommunityFootprintDetailRoute | [Compare](ui-verification/comparisons/ui-04.jpg) | Compared | UI, Function, Asset | Photo available from destination. Map strip and decorative divider absent. |
| ROVA_04_FP_Wallet.png | PointsWalletRoute | [Compare](ui-verification/comparisons/ui-05.jpg) | Compared | Function | Server balance is zero. No breakdown or rewards action. |
| ROVA_05_Rewards.png | No rewards route | — | Blocked | Function | No catalogue or redemption route (screen spec B-20). |
| Hidden Nearby Gem_ Cola Beach.png | HiddenGemsRoute | [Compare](ui-verification/comparisons/ui-07.jpg) | Compared | UI, Function | Different credited location. No community vote counts or author supplied to the stack. |
| ROVA_Local_Awareness_01_Feed.png | LocalAwarenessRoute | [Compare](ui-verification/comparisons/ui-08.jpg) | Compared | Function, Asset | Demo tips have no photos. Extra disclosure and post control. |
| ROVA_Local_Awareness_02_Filter.png | LocalAwarenessRoute | [Compare](ui-verification/comparisons/ui-09.jpg) | Compared | UI, Function, Asset | Category icons and menu spacing differ. No tip photos. |
| ROVA_Local_Awareness_03_Polaroid.png | LocalAwarenessDetailRoute | [Compare](ui-verification/comparisons/ui-10.jpg) | Compared | UI, Function, Asset | No photo or author portrait. Report and expiry information increase card height. |
| Explore Rova_ Tirthan Valley hidden gems-2.png | ExploreRoute | [Compare](ui-verification/comparisons/ui-11.jpg) | Compared | UI, Function, Asset | Live area controls, attribution and different images. Local Awareness lacks editorial artwork. |
| Quiet Nearby at Cola Beach-3.png | QuietNearbyRoute | [Compare](ui-verification/comparisons/ui-12.jpg) | Compared | UI, Function | Hero stays pinned at normal height. Compact cards reduce secondary copy. Quiet alerts open from the bell. Longer feeds can still scroll. |
| Rove Offline Maps_ South Goa-1.png | OfflineMapsRoute | [Compare](ui-verification/comparisons/ui-13.jpg) | Compared | UI | Lead package uses installed tiles. Size and attribution are real. Other packages use icons. |
| Mountain theme.png | QuietNearbyRoute | [Compare](ui-verification/comparisons/ui-14.jpg) | Compared | UI, Asset | Live Goa places in Mountain colors. All three rows visible. Mountain backdrop missing. |
| 01-empty-library.png | OfflineMapsRoute | [Compare](ui-verification/comparisons/ui-15.jpg) | Compared | UI, Function | Empty state has a fixed action and downloaded heading. Add region opens search. Freehand selection is unavailable. |
| 02-search-destination.png | OfflineSearchRoute | [Compare](ui-verification/comparisons/ui-16.jpg) | Compared | UI | Uses package sizes and the app toolbar. No demo map artwork. |
| 03-select-region.png | OfflineRegionRoute | [Compare](ui-verification/comparisons/ui-17.jpg) | Compared | UI, Config | North Goa outline over installed Goa tiles. Search and selection remain separate. Online style is unset. |
| 04-download-progress.png | OfflineRegionRoute | [Compare](ui-verification/comparisons/ui-18.jpg) | Compared | UI, Config | 44% download on real tiles. Control panel and map edge differ. Without covering tiles the demo renders a labelled outline. |
| 05-downloaded-library.png | OfflineMapsRoute | [Compare](ui-verification/comparisons/ui-19.jpg) | Compared | UI | Real South Goa tiles and attribution on lead package. Card radius, controls and header differ. |
| ROVA_Onboarding_01_Quiet_Nearby.png | IntroRoute | [Compare](ui-verification/comparisons/ui-20.jpg) | Compared | Asset | Native vector beaches and path approximate the originals. Fewer details. |
| ROVA_Onboarding_02_Discovery.png | IntroRoute | [Compare](ui-verification/comparisons/ui-21.jpg) | Compared | UI, Asset | Circular cutouts, shorter copy and simplified market scene. |
| ROVA_Onboarding_03_Offline_Maps.png | IntroRoute | [Compare](ui-verification/comparisons/ui-22.jpg) | Compared | UI, Asset | Simplified folded map, route and signal animation. |
| ROVA beach travel app screens-2.png | ProfileRoute, EditProfileRoute, MyFootprintsRoute, WishlistRoute | [Compare](ui-verification/comparisons/ui-23.jpg) | Compared | UI, Function, Asset | Empty wishlist links to Explore. My Footprints checked using traveller demo. Portraits, banner photo and grid styling differ. |
| Cola Beach destination details-2.png | DestinationRoute | [Compare](ui-verification/comparisons/ui-24.jpg) | Compared | UI, Function, Asset | Different credited photo and live data. No embedded map. Extra opening hours. |
| ROVA crowd insights for Cola Beach-2.png | CrowdInsightsRoute | [Compare](ui-verification/comparisons/ui-25.jpg) | Compared | UI | Live forecast labels and confidence text. Graph colors and vertical spacing differ. |
| ROVA route to Cola Beach-1.png | External navigation intent | — | Blocked | Function, Config | Navigation delegates to an external geo intent. No in-app route preview. |
| ROVA saved beaches in South Goa-3.png | WishlistRoute | [Compare](ui-verification/comparisons/ui-27.jpg) | Compared | UI, Function | Single saved place. No crowd or distance data shown. Multiple results use profile grid. |
| ROVA South Goa crowd map-1.png | MapDiscoveryRoute | [Compare](ui-verification/comparisons/ui-28.jpg) | Compared | UI, Function, Config | MapDiscoveryRoute now opens, shows real tiles, heat data when available, and selectable pins with linked destination cards. No GPS recenter or layer menu. |
| ROVA_Creator_Application.png | CreatorApplicationRoute | [Compare](ui-verification/comparisons/ui-29.jpg) | Compared | UI, Asset | Centered dialog with pinned action. No plane illustration. Field labels and spacing differ. |
| ROVA_Creator_Dashboard.png | CreatorDashboardRoute | [Compare](ui-verification/comparisons/ui-30.jpg) | Compared | UI, Asset | Live referral counts and actions. Coastal hero and iconography absent. |
| ROVA_Creator_Program.png | CreatorProgramRoute | [Compare](ui-verification/comparisons/ui-31.jpg) | Compared | UI, Asset | No approved photo. Benefits use a text card. Main action anchored near the bottom. |
| ROVA Brand Preview.png | Brand assets | — | Asset only | Asset | Brand board has no route. Approved vector originals unavailable. |
| Four ROVA Plus modal concepts (1).png | PlusPlansRoute, TripPassRoute, SubscriptionRoute | [Compare](ui-verification/comparisons/ui-33.jpg) | Partial | UI, Function | Trip pass, active subscription and upgrade captured. Payment success and failure were not triggered. |
| ROVA Plus Amalfi travel app mockup.png | PlusPlansRoute | [Compare](ui-verification/comparisons/ui-34.jpg) | Compared | UI, Asset | Plans use a dialog. Missing Amalfi artwork and premium lockup. |
| ROVA Plus Traveler Profile.png | ProfileRoute | [Compare](ui-verification/comparisons/ui-35.jpg) | Compared | Function, Asset | Initials and plain Plus surface replace the portrait and scenic banner. |
| ROVA Beach travel app UI board-1.png | NotificationsRoute, SettingsRoute, HelpSupportRoute | [Compare](ui-verification/comparisons/ui-36.jpg) | Compared | UI, Function, Asset | Traveller inbox verified. System permission warning, backend help categories and missing header art differ. |
| ROVA Beach Name Setup Screen-1.png | SetupNameRoute | [Compare](ui-verification/comparisons/ui-37.jpg) | Compared | Asset | Native luggage tag approximation. Also checked keyboard and dark Mountain appearance. |
| ROVA beach permissions onboarding screen.png | SetupPermissionsRoute | [Compare](ui-verification/comparisons/ui-38.jpg) | Compared | Asset | Simplified illustration. Both permission controls and bottom actions visible. |
| ROVA Beach travel app trio-2.png | StartRoute, ExploreRoute, WishlistRoute | [Compare](ui-verification/comparisons/ui-39.jpg) | Compared | UI, Asset | Launch has no approved mark. Loading and empty wishlist captured. Explore places returns to Explore. |
| ROVA Offline, Location, and Error Screens-1.png | ExploreRoute, QuietNearbyRoute, OfflineSearchRoute | [Compare](ui-verification/comparisons/ui-40.jpg) | Partial | UI, Function, Asset | Stale Explore, missing location and failed offline search captured. Generic server failure not forced. Dedicated state illustrations absent. |
| ROVA theme setup_ beach or mountain-2.png | SetupThemeRoute | [Compare](ui-verification/comparisons/ui-41.jpg) | Compared | Asset | Illustrated choices approximate the original landscapes. Step indicator differs. |
