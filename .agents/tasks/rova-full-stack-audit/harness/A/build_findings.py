#!/usr/bin/env python3
"""Agent A (audit only): writes FRONTEND_FINDINGS.json. Line numbers are resolved from source by regex."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[5]
OUT = ROOT / "docs/audit/full-stack-integration/01-frontend/FRONTEND_FINDINGS.json"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

APP = "android/app/src/main/kotlin/com/rova/app"
DATA = "android/core/data/src/main/kotlin/com/rova/core/data"
NET = "android/core/network/src/main/kotlin/com/rova/core/network"
MODEL = "android/core/model/src/main/kotlin/com/rova/core/model"
UI = "android/core/ui/src/main/kotlin/com/rova/core/ui"


def F(module, name):
    return f"android/feature/{module}/src/main/kotlin/com/rova/feature/{module}/{name}"


def ref(path, pattern, span=1):
    lines = (ROOT / path).read_text().splitlines()
    for i, line in enumerate(lines, 1):
        if re.search(pattern, line):
            return {"path": path, "start": i, "end": min(i + span - 1, len(lines))}
    raise SystemExit(f"pattern not found in {path}: {pattern}")


findings = []


def add(n, *, title, feat, journey, layer, sev, conf, refs, symbol, expected, observed, cause, user, tech,
        data="NONE", perf="NONE", cost="NONE", deps=(), fix, alt="NONE", owner, tests, accept, cx,
        seed=False, integ=False, launch=False, crowd=False, gems=False, scope="LAUNCH", ver="STATICALLY VERIFIED"):
    paths = []
    for r in refs:
        if r["path"] not in paths:
            paths.append(r["path"])
    findings.append({
        "id": f"FINDING-{n}", "title": title, "affectedFeature": list(feat), "affectedJourney": list(journey),
        "layer": list(layer), "severity": sev, "confidence": conf, "verificationStatus": ver, "paths": paths,
        "lineNumbers": refs, "symbol": list(symbol), "expectedBehaviour": expected, "observedBehaviour": observed,
        "rootCause": cause, "userImpact": user, "technicalImpact": tech, "dataIntegrityImpact": data,
        "performanceImpact": perf, "infraCostImpact": cost, "dependencies": list(deps),
        "recommendedResolution": fix, "alternativeResolution": alt, "recommendedOwner": owner,
        "regressionTests": list(tests), "acceptanceCriteria": list(accept), "complexity": cx,
        "blocksSeeding": seed, "blocksIntegration": integ, "blocksLaunch": launch,
        "tags": {"crowd": crowd, "hiddenGems": gems, "launchScope": scope},
        "revisionHistory": [{"round": 0, "by": "A", "change": "created", "reason": "Phase 1 Android consumer audit"}],
    })


SEARCH_VM = F("search", "SearchViewModel.kt")
QN_VM = F("quietnearby", "QuietNearbyViewModel.kt")
QN_UI = F("quietnearby", "QuietNearbyScreen.kt")
QN_VIEWS = F("quietnearby", "CrowdViews.kt")
CI_VM = F("quietnearby", "CrowdInsightsViewModel.kt")
EXPLORE_UI = F("explore", "ExploreScreen.kt")
EXPLORE_VM = F("explore", "ExploreViewModel.kt")
DEST_UI = F("destination", "DestinationScreen.kt")
SHELL = f"{APP}/ui/RovaAppShell.kt"
SHELLVM = f"{APP}/ui/AppShellViewModel.kt"

# ---------------------------------------------------------------- P1
add(500, title="A manually chosen area can never be cleared, so device location is never used again",
    feat=["FEAT-005", "FEAT-006", "FEAT-008", "FEAT-009", "FEAT-010"], journey=["S17-02", "S17-12"],
    layer=["android-ui", "android-data"], sev="P1", conf="CONFIRMED",
    refs=[ref(SEARCH_VM, r"preferences\.setManualArea\(area\)"),
          ref(f"{DATA}/preferences/DataStoreUserPreferencesRepository.kt", r"override suspend fun setManualArea"),
          ref(EXPLORE_VM, r"AreaSelection\.None -> deviceArea\(\)"),
          ref(f"{DATA}/cleanup/DataCleanup.kt", r"^    suspend fun onSignedOut", 8)],
    symbol=["SearchViewModel.onResultSelected", "UserPreferencesRepository.setManualArea", "DataCleanup.onSignedOut"],
    expected="The user can switch from a chosen area back to their current location.",
    observed="The only writer of the saved area is the area search, which always writes a non-null area. No UI calls setManualArea(null). Explore, Quiet Nearby, Local Awareness, Community Footprints and Hidden Gems use device location only when the saved area is None. Sign-out keeps preferences, so the area also carries over to the next account on the device.",
    cause="No 'use my current location' action exists on the area picker or any discovery header.",
    user="After one manual pick, 'nearby' content stays pinned to that area forever. Only account deletion or clearing app data restores location-aware results.",
    tech="AreaSelection.DeviceLocation becomes unreachable after the first manual selection.",
    fix="Add a 'Use current location' row to the area search (SearchPurpose.AREA) that calls setManualArea(null) and requests location permission if missing. Decide whether sign-out clears the saved area.",
    alt="Clear the saved area from a control next to the area label on Explore and Quiet Nearby.",
    owner="android",
    tests=["ViewModel test: choose area, then 'current location', next load sends lat/lon", "Sign out and in as another account: saved area handled as decided"],
    accept=["A user can return to device-location results in at most two taps"], cx="S", launch=True)

add(502, title="Terms of Service and Privacy Policy cannot be opened anywhere in the app",
    feat=["FEAT-003", "FEAT-017"], journey=["S17-01"], layer=["android-ui"], sev="P1", conf="CONFIRMED",
    refs=[ref(F("auth", "SignInScreen.kt"), r"R\.string\.auth_terms, R\.string\.auth_legal_separator", 2),
          ref(F("settings", "SettingsScreen.kt"), r"SectionLabel\(stringResource\(R\.string\.settings_about\)\)", 10)],
    symbol=["SignInContent", "SettingsScreen"],
    expected="Terms and Privacy labels open the documents, before sign-in and from Settings.",
    observed="The sign-in screen renders 'Terms' and 'Privacy' as plain Text with no click handler. Settings has no legal entries; the About section holds only Open data licences.",
    cause="Legal links are not implemented in this snapshot. [not in snapshot: origin/android/initial] adds LegalLinks.kt (commit cab2a85).",
    user="Users consent and share location without being able to read the policy.",
    tech="Store review requirement for a reachable privacy policy is unmet.",
    deps=["Published policy URLs (product owner)", "origin/android/initial"],
    fix="Publish the policy documents and link them from sign-in, Settings and every consent prompt. Review the unmerged android/initial commit instead of re-implementing it.",
    owner="product-owner",
    tests=["Compose UI test: tapping Terms and Privacy starts an ACTION_VIEW intent"],
    accept=["Both documents open from sign-in and Settings"], cx="S", launch=True)

add(503, title="Consents are recorded against a placeholder policy version 'pending-b13'",
    feat=["FEAT-004", "FEAT-009", "FEAT-010", "FEAT-017"], journey=["S17-01", "S17-14"],
    layer=["android-logic", "contract", "content"], sev="P1", conf="CONFIRMED",
    refs=[ref(F("settings", "PrivacyViewModel.kt"), r"const val PENDING_POLICY_VERSION"),
          ref(F("settings", "PrivacyViewModel.kt"), r"val version = profile\.consent", 1),
          ref(F("setup", "SetupPermissionsViewModel.kt"), r"const val PENDING_POLICY_VERSION"),
          ref(F("localawareness", "PostTipViewModel.kt"), r"const val PENDING_POLICY_VERSION"),
          ref(F("footprints", "FootprintViewModels.kt"), r"const val PENDING_POLICY_VERSION")],
    symbol=["PENDING_POLICY_VERSION", "ProfileRepository.setConsent"],
    expected="A consent record names the version of the text the user was shown.",
    observed="Community sharing, crowd alerts and push grants send policy_version='pending-b13'. No policy text or approved version exists in the app (BLOCKERS B-13).",
    cause="Policy text and versioning were never supplied.",
    user="Users cannot know what they agreed to.",
    tech="Stored consent cannot be tied to a disclosure and would need re-collection.",
    data="Consent records written now are not evidence of informed consent.",
    deps=["FINDING-502", "B-13 policy text"],
    fix="Publish versioned consent text, have the server supply the required version (as location-authorization already does), and block grants until then.",
    owner="product-owner", tests=["Consent grant sends the server-supplied version"],
    accept=["No 'pending-b13' value is sent by any build intended for users"], cx="M", launch=True)

add(504, title="Refer a Friend cannot be completed: no code for normal users and no way to enter a code",
    feat=["FEAT-021", "FEAT-005", "FEAT-010"], journey=["S17-16"], layer=["android-ui", "android-logic"], sev="P1",
    conf="CONFIRMED",
    refs=[ref(F("explore", "ExploreFeatureEntry.kt"), r"onReferral = "),
          ref(F("creator", "CreatorViewModels.kt"), r"class CreatorProgramViewModel", 30),
          ref(F("creator", "CreatorScreens.kt"), r"d\.referralCode\?\.let", 20),
          ref(f"{DATA}/plus/PlusRepositories.kt", r"override suspend fun applyReferralCode", 6)],
    symbol=["ExploreRouteScreen.onReferral", "CreatorProgramScreen", "CreatorRepository.applyReferralCode"],
    expected="Any user can share a referral code or link, a new user can redeem it, and the advertised points are credited.",
    observed="The Explore card 'Refer a Friend, 10 ROVA Points per verified referral' opens the Creator Program application, which requires a social handle. A referral code is shown only on the dashboard of approved creators. applyReferralCode has no caller, so no screen accepts a code.",
    cause="The referral entry point was wired to the creator programme; the redemption UI was never built.",
    user="The advertised reward is unobtainable.",
    tech="POST /api/v1/creators/referrals is unused; the points catalogue's referral rule cannot be met from this app.",
    fix="Product decision: build a user referral flow (share code, enter code at sign-up) or remove the card and the '10 per referral' copy until it exists.",
    alt="Rename the card to Creator Program and drop the points promise.",
    owner="product-owner", tests=["End to end: share code, redeem with a second synthetic account, points appear"],
    accept=["Every advertised reward has a reachable path, or the advertisement is removed"], cx="L", launch=True)

add(505, title="Push notifications are not implemented, but the app requests permission and offers push and crowd alerts",
    feat=["FEAT-016", "FEAT-006", "FEAT-004"], journey=["S17-10", "S17-20"], layer=["android-logic", "android-data"],
    sev="P1", conf="CONFIRMED",
    refs=[ref(f"{DATA}/notifications/CachedNotificationRepository.kt", r"override suspend fun registerPushToken", 6),
          ref(F("setup", "SetupPermissionsScreen.kt"), r"notificationLauncher\.launch\(Manifest\.permission\.POST_NOTIFICATIONS\)"),
          ref(QN_VM, r"fun toggleQuietAlert", 8),
          ref("android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt", r"abstract class LiveBindingsModule", 14)],
    symbol=["NotificationRepository.registerPushToken", "QuietNearbyViewModel.toggleQuietAlert"],
    expected="A user who enables 'tell me when it becomes quiet' or push is notified on the device.",
    observed="No FCM or other push SDK is in the Gradle version catalogue, and registerPushToken has no caller. Alerts and the push toggle are saved on the server; items appear only when the user opens the in-app inbox.",
    cause="Push delivery was deferred; the UI that depends on it shipped.",
    user="Quiet-place alerts never arrive.",
    tech="PUT/DELETE /api/v1/devices/push-token are unused.",
    fix="Product decision: integrate FCM (token registration, channel, deep link handling) or hide alert and push controls for launch.",
    alt="Keep alerts and label them as in-app inbox only.",
    owner="product-owner", tests=["Token registered after sign-in and removed on logout", "Alert notification opens the destination"],
    accept=["No control promises delivery that cannot happen"], cx="L", launch="UNKNOWN", scope="UNKNOWN")

add(506, title="ROVA Plus advertises 'Advanced 3D terrain' but Plus users are told it is unavailable",
    feat=["FEAT-013", "FEAT-019", "FEAT-007"], journey=["S17-12"], layer=["android-ui", "android-logic"], sev="P1",
    conf="CONFIRMED",
    refs=[ref(F("offlinemaps", "OfflineViewer.kt"), r"3D terrain is unavailable in this map renderer"),
          ref("android/feature/plus/src/main/res/values/strings.xml", r"plus_feature_terrain_3d")],
    symbol=["OfflineViewerScreen", "PlusFeature.TERRAIN_3D"],
    expected="A paid benefit works for entitled users.",
    observed="For FeatureAccess.Granted the 3D button shows '3D terrain is unavailable in this map renderer.' feature/terrain has a build file and no sources; TerrainRoute is never registered; the terrain manifest call has no caller.",
    cause="3D terrain rendering was not built.",
    user="A customer would pay for a feature that does not exist.",
    tech="Entitlement TERRAIN_3D has no implementation.",
    fix="Remove 3D terrain from Plus copy and the 3D control until implemented.",
    alt="Implement terrain rendering (large, out of audit scope).",
    owner="product-owner", tests=["Plus dialog lists only implemented features"],
    accept=["No paid benefit shown that the build cannot deliver"], cx="S", launch="UNKNOWN", scope="UNKNOWN")

add(507, title="Live builds have no billing implementation, so ROVA Plus cannot be bought",
    feat=["FEAT-019", "FEAT-020"], journey=["S17-10"], layer=["android-logic"], sev="P1", conf="CONFIRMED",
    refs=[ref("android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt", r"class LiveUnconfiguredBillingChannel", 14)],
    symbol=["LiveUnconfiguredBillingChannel"],
    expected="If Plus is sold at launch, a live build completes a Play purchase and verifies it.",
    observed="The live flavour always binds a channel that returns NotConfigured, regardless of rova.billing.channel. Only the demo flavour has a (simulated) channel.",
    cause="Google Play Billing integration is pending (B-02).",
    user="Crowd forecasts and other Plus features are unreachable for every real user.",
    tech="POST /api/v1/billing/verify is unreachable in live builds.",
    fix="Product decision: ship Play Billing for launch, or hide Plus purchase entry points and decide which gated features become free.",
    owner="product-owner", tests=["Play Billing test-track purchase updates entitlements"],
    accept=["Every visible purchase button can complete, or is hidden"], cx="L", launch="UNKNOWN", scope="UNKNOWN")

add(508, title="Android cannot show community profiles or travel posts that the seeding plan assumes",
    feat=["FEAT-010", "FEAT-014"], journey=["S17-14", "S17-15", "S17-23", "S17-24"],
    layer=["android-ui", "contract", "content"], sev="P1", conf="CONFIRMED",
    refs=[ref(f"{NET}/dto/EngagementDtos.kt", r"data class CommunityFootprintDto", 14),
          ref("android/core/navigation/src/main/kotlin/com/rova/core/navigation/Routes.kt", r"object ProfileRoute"),
          ref(F("footprints", "FootprintViewModels.kt"), r"accuracy > MAX_ACCURACY_M", 3)],
    symbol=["CommunityFootprintDto", "RovaRoute", "LeaveFootprintViewModel.submit"],
    expected="About 100 profiles with posts and images (spec section 4) have screens that display them.",
    observed="Community footprints are anonymous (no author fields, a fixed anonymous label). No route shows another user's profile. There are no posts with captions beyond a 100-character review, no multiple images, comments, likes or follows; reactions are 'same experience' and 'helpful'. Local Awareness tips show only an author display name. The app requires the author's current device fix to create either (footprints: accuracy 200 m or better).",
    cause="The implemented product is anonymous footprints plus local tips; a profile/post model was never built.",
    user="Seeded profiles would be invisible; community surfaces can only show anonymous footprints and tips.",
    tech="The seeding workflow cannot use profiles as displayable content, and the public create APIs require a location fix.",
    data="Seeding footprints through the public API would require fabricating device locations, which the spec forbids.",
    deps=["Agent F seeding readiness"],
    fix="Product owner to choose what 'profiles and travel posts' means for launch: seed clearly labelled editorial footprints/tips within today's model, or approve a profile and post feature before seeding.",
    owner="product-owner", tests=["Seeded sample content renders on the intended screens"],
    accept=["Every content type planned for seeding has a screen that renders it"], cx="XL", seed=True, integ="UNKNOWN", launch="UNKNOWN", scope="UNKNOWN")

add(509, title="Live build configuration is empty; without it no user can get past sign-in",
    feat=["FEAT-001", "FEAT-003", "FEAT-007", "FEAT-018"], journey=["S17-01"], layer=["infrastructure", "android-logic"],
    sev="P1", conf="CONFIRMED",
    refs=[ref("android/app/build.gradle.kts", r'buildConfigField\("String", "GOOGLE_WEB_CLIENT_ID"', 7),
          ref(SHELLVM, r"object StartGate", 6),
          ref(F("auth", "CredentialManagerGoogleIdTokenProvider.kt"), r"return GoogleIdTokenResult\.NotConfigured")],
    symbol=["AppConfigModule", "StartGate.decide"],
    expected="A release build reaches a configured HTTPS API, Google sign-in, a map style and contact addresses.",
    observed="API base URL, Google web client ID, map style URL, billing, push and contact values default to empty. StartGate sends every signed-out user to sign-in and there is no guest mode, so a missing client ID makes the whole app unusable. The application ID 'com.rova.app' is marked interim (A-RELEASE-01).",
    cause="Owner-supplied values are not yet provided.",
    user="The app cannot be used.",
    tech="Each missing value yields an honest NotConfigured state.",
    deps=["Google OAuth client", "Production API host", "Map tile provider decision", "Final application ID"],
    fix="Supply the values through the documented configuration keys and add a release-build check that fails when required keys are empty. Product owner to confirm that sign-in is mandatory.",
    owner="product-owner", tests=["Release build check fails on empty required keys"],
    accept=["A release build signs in and loads Explore against the production API"], cx="S", integ=True, launch=True)

add(539, title="Community footprints cannot be reported from the app",
    feat=["FEAT-010"], journey=["S17-14", "S17-15"], layer=["android-ui"], sev="P1", conf="CONFIRMED",
    refs=[ref(f"{NET}/service/Services.kt", r"suspend fun flagFootprint", 4),
          ref(F("footprints", "FootprintViewModels.kt"), r"class CommunityFootprintDetailViewModel", 30),
          ref(f"{DATA}/repository/Repositories.kt", r"interface FootprintRepository", 30)],
    symbol=["FootprintsService.flagFootprint", "FootprintRepository"],
    expected="Users can report inappropriate community photos and reviews, as they can for Local Awareness tips.",
    observed="POST /api/v1/footprints/{footprint_id}/flags is declared in Retrofit but FootprintRepository has no flag method and no screen offers a report action.",
    cause="Reporting was built for Local Awareness only.",
    user="Offensive or private photos stay visible with no in-app recourse.",
    tech="Server moderation receives no reports; app stores require in-app reporting for user-generated content.",
    fix="Add a report action to the community footprint detail using the existing endpoint.",
    owner="android", tests=["ViewModel test: flag sends reason; success and failure notices"],
    accept=["Every user-generated item shown to others can be reported"], cx="S", launch=True)

# ---------------------------------------------------------------- P2
add(501, title="Discovery screens never ask for location permission; returning users on a new install are never asked",
    feat=["FEAT-004", "FEAT-005", "FEAT-006", "FEAT-002"], journey=["S17-01", "S17-02"], layer=["android-ui", "android-logic"],
    sev="P2", conf="CONFIRMED",
    refs=[ref(F("onboarding", "IntroViewModel.kt"), r"val setupDone = ", 3),
          ref(EXPLORE_UI, r"private fun NoAreaState", 12),
          ref(F("setup", "SetupPermissionsScreen.kt"), r"onRequestLocation = \{ locationLauncher")],
    symbol=["IntroViewModel.complete", "NoAreaState"],
    expected="A screen that needs location offers to grant it in context.",
    observed="Runtime location requests exist only on the setup permissions step, the offline viewer and venue detection. A returning user (onboarding_completed_at set) skips setup on a new device. Explore, Quiet Nearby and Footprints then show only 'Choose area'.",
    cause="Setup completion is read from the account, permission state from the device.",
    user="Location-aware discovery silently degrades to manual search; choosing an area then triggers FINDING-500.",
    tech="LocationFix.PermissionMissing is collapsed into 'area required'.",
    deps=["FINDING-500"], fix="Offer 'Allow location' beside 'Choose area' in the area-required states.", owner="android",
    tests=["ViewModel test: permission missing exposes a request action"],
    accept=["A user without permission can grant it from Explore"], cx="S", launch="UNKNOWN")

add(510, title="Explore shows no destinations; the server's 'discover' section is rendered nowhere",
    feat=["FEAT-005"], journey=["S17-03", "S17-23"], layer=["android-ui"], sev="P2", conf="CONFIRMED",
    refs=[ref(EXPLORE_UI, r"private fun ExploreContent", 17), ref(EXPLORE_VM, r"sections = sections\.filter"),
          ref(QN_VM, r"internal fun ExploreFeed\.nearbyFavouriteItems", 2),
          ref("docs/android/OWNER_UI.md", r"Explore contains only search")],
    symbol=["ExploreContent", "ExploreFeed.nearbyFavouriteItems"],
    expected="Destination discovery reaches the user from the discovery tab, or the unused data is not produced.",
    observed="Explore renders a Hidden Gems hero and three entry cards. ExploreHome.sections and ExploreActions.onDestination are never used by the UI. Only Quiet Nearby renders nearby_favourites; the 'discover' section has no consumer. OWNER_UI.md records this as the owner's decision; A-INV-08 is still open.",
    cause="No approved layout for the discover section.",
    user="A free user finds destinations only through search, Quiet Nearby and related items; the first tab shows none.",
    tech="The server computes and sends a section that Android discards.",
    perf="Unused payload on every Explore request.",
    fix="Product owner to confirm Explore stays without destination cards, or approve a layout for 'discover'.",
    owner="product-owner", tests=["If approved: Explore renders discover items and opens details"],
    accept=["A recorded decision on where 'discover' destinations appear"], cx="M", launch="UNKNOWN")

add(511, title="Quiet Nearby's hero depends only on nearby_favourites",
    feat=["FEAT-006"], journey=["S17-06", "S17-23"], layer=["android-logic", "content"], sev="P2", conf="MEDIUM CONFIDENCE",
    refs=[ref(QN_VM, r"val hero = nearby\.firstOrNull"), ref(QN_VM, r"content = if \(content\.hero == null", 2),
          ref(QN_UI, r"if \(hero != null\) \{")],
    symbol=["QuietNearbyViewModel.load"],
    expected="The tab has a reference place on first use.",
    observed="hero is the first nearby_favourites item. When that section is empty the hero card, navigate, save and crowd insights controls are absent, even if other destinations exist in the area. Whether the section is empty without user activity is a server behaviour not verified here.",
    cause="Interim hero source (A-INV-12).",
    user="A new market or fresh database can show an empty-looking tab.",
    tech="Cold-start dependency on engagement data.", deps=["Agent B/F: nearby_favourites ranking with no activity"],
    fix="Fall back to the discover section or the nearest destination when favourites are empty.",
    owner="android", tests=["ViewModel test: empty favourites with non-empty discover still yields a hero"],
    accept=["Quiet Nearby shows a place wherever the catalogue has one"], cx="S", launch="UNKNOWN", seed=False, crowd=True)

add(512, title="Uploaded photos fail to load for their owner while pending: images are fetched without a token",
    feat=["FEAT-010", "FEAT-009"], journey=["S17-14", "S17-05"], layer=["android-network", "backend-api", "contract"],
    sev="P2", conf="HIGH CONFIDENCE",
    refs=[ref(f"{APP}/RovaApplication.kt", r"override fun newImageLoader", 5),
          ref("backend/app/domains/media/service.py", r"def photo_url", 7),
          ref("backend/app/domains/media/router.py", r"async def get_photo", 8),
          ref("backend/app/core/config.py", r"media_auto_approve: bool = False")],
    symbol=["RovaApplication.newImageLoader", "media.service.photo_url"],
    expected="The uploader sees their photo after posting.",
    observed="New uploads are pending_review by default. The server returns photo_url to the owner only and serves pending bytes only to an authenticated owner. Coil uses the token-free base client, so the request arrives anonymous and gets 404.",
    cause="Image loading never authenticates; pending media requires authentication.",
    user="The user's own footprint or tip shows a broken or fallback image until a moderator approves it.",
    tech="Every pending-photo render is a failed request.",
    fix="Load media URLs of the API host through a Coil fetcher that uses the authenticated API client.",
    alt="Server issues short-lived signed URLs for pending media.",
    owner="android", tests=["Instrumented or MockWebServer test: media request carries the bearer for the API host only"],
    accept=["Owner sees a pending photo; the token is never sent to other hosts"], cx="M", launch="UNKNOWN", integ=True)

add(513, title="Estimated and predicted crowd values appear unqualified on the Quiet Nearby hero and cards",
    feat=["FEAT-006", "FEAT-015", "FEAT-012"], journey=["S17-06", "S17-08"], layer=["android-ui"], sev="P2", conf="CONFIRMED",
    refs=[ref(QN_VIEWS, r"internal fun HeroCrowdBadge", 16), ref(QN_VIEWS, r"internal fun CompactCrowd", 24),
          ref(f"{MODEL}/Crowd.kt", r"fun CrowdCondition\?\.displayState", 5)],
    symbol=["HeroCrowdBadge", "CompactCrowd", "CrowdCondition.displayState"],
    expected="An estimate or prediction is labelled as such wherever a level is shown, with its age.",
    observed="status=estimated and status=predicted map to the same 'Rova' display state. HeroCrowdBadge and CompactCrowd show only the level ('High'), with no estimate label or as-of time. CrowdBadge and the destination page do add the qualifier.",
    cause="Qualifier logic is implemented per surface and missing on two.",
    user="An estimate reads like a current observation.",
    tech="Inconsistent trust labelling between screens.",
    fix="Render the classification qualifier (and as-of on the hero) from one shared composable.", owner="android",
    tests=["Compose test: estimated condition shows the estimate label on hero and compact card"],
    accept=["No surface shows a non-observed level without saying so"], cx="S", launch="UNKNOWN", crowd=True)

add(514, title="Crowd values can stay 'current' on screen after they expire or after backgrounding",
    feat=["FEAT-006", "FEAT-012", "FEAT-015"], journey=["S17-07", "S17-20"], layer=["android-ui", "android-logic"],
    sev="P2", conf="MEDIUM CONFIDENCE",
    refs=[ref(f"{MODEL}/Crowd.kt", r"val expired = validUntil != null"),
          ref(QN_VM, r"preferences\.areaSelection\.distinctUntilChanged\(\)\.collect", 3),
          ref(F("destination", "MapDiscoveryScreen.kt"), r"lifecycle\.repeatOnLifecycle\(", 6)],
    symbol=["CrowdCondition.displayState", "QuietNearbyViewModel"],
    expected="Expired values stop reading as current, and returning to the app revalidates them.",
    observed="Expiry is evaluated only when the composable recomposes. Quiet Nearby and destination detail have no timer or resume-driven refresh; only Map discovery polls (every 300 s). Also a condition with valid_until=null is treated as current indefinitely, including from the 7-day cache.",
    cause="No lifecycle-aware revalidation.",
    user="A 'Live' or level label can persist past its validity.",
    tech="Freshness relies on incidental recomposition.",
    deps=["Server must always send valid_until for usable values (Agent E)"],
    fix="On ON_RESUME, revalidate visible crowd data with fetch=cache and schedule recomposition at the earliest valid_until.",
    owner="android", tests=["Compose test with a controllable clock: label changes at valid_until"],
    accept=["No current label is visible after valid_until"], cx="M", launch="UNKNOWN", crowd=True)

add(515, title="Opening status can be shown from a days-old cached copy",
    feat=["FEAT-012"], journey=["S17-21"], layer=["android-ui", "android-data"], sev="P2", conf="CONFIRMED",
    refs=[ref(DEST_UI, r"hours\.openNow\?\.let", 3),
          ref(f"{DATA}/discovery/DiscoveryRepositories.kt", r"override fun observeDestination", 12),
          ref("android/core/database/src/main/kotlin/com/rova/core/database/cache/CacheStore.kt", r"val Default = FreshnessPolicy")],
    symbol=["HoursCard", "NetworkDestinationRepository.observeDestination"],
    expected="'Open now' is shown only while the server computation is current.",
    observed="openNow is a server-computed boolean stored with the detail DTO. The cached copy is emitted first and kept for up to 7 days; HoursCard prints 'Open now' or 'Closed now' in the place information dialog without checking freshness.",
    cause="A time-dependent field is cached like static data.",
    user="A user can travel to a closed place.", tech="Stale derived value.",
    fix="Compute open state on device from weekly hours and timezone, or hide openNow when the copy is stale.",
    owner="android", tests=["Stale cached detail does not render an open/closed claim"],
    accept=["Open/closed text is never older than its validity"], cx="S", launch="UNKNOWN")

add(516, title="Saved places never show crowd level or distance",
    feat=["FEAT-015", "FEAT-006"], journey=["S17-13"], layer=["android-data", "android-ui"], sev="P2", conf="CONFIRMED",
    refs=[ref(f"{DATA}/wishlist/OfflineFirstWishlistRepository.kt", r"internal fun WishlistItemEntity\.toWishlistItem", 25),
          ref(F("wishlist", "WishlistViewModel.kt"), r"class WishlistViewModel @Inject", 4),
          ref(F("wishlist", "WishlistScreen.kt"), r"private fun SavedCrowdChip", 3)],
    symbol=["toWishlistItem", "WishlistViewModel"],
    expected="Saved places show current crowd so the user can decide where to go.",
    observed="Rows are mapped with CrowdCondition.unavailable and distanceMeters=null. The repository comment says the screen loads conditions separately, but WishlistViewModel has no crowd repository, so the crowd chip and distance line never render.",
    cause="The separate conditions load was never wired.",
    user="The core crowd proposition is absent from the saved list.", tech="Dead UI branches.",
    fix="Load GET /crowds/conditions (cache) for saved ids when the list is shown.", owner="android",
    tests=["ViewModel test: conditions are requested for saved ids and rendered"],
    accept=["Saved places show crowd or an explicit unavailable state"], cx="S", launch="UNKNOWN", crowd=True)

add(517, title="Saved places are not synced after sign-in until a list screen is opened",
    feat=["FEAT-015", "FEAT-012"], journey=["S17-13", "S17-22"], layer=["android-data"], sev="P2", conf="HIGH CONFIDENCE",
    refs=[ref(f"{DATA}/sync/DataSync.kt", r"fun start\(\) = triggers\.start\(\)", 2),
          ref(f"{DATA}/wishlist/OfflineFirstWishlistRepository.kt", r"override fun observeWishlist", 5),
          ref(f"{DATA}/sync/SyncScheduling.kt", r"fun start\(\) \{", 4)],
    symbol=["DataSync.start", "DataSync.onSignedIn", "SyncTriggers.start"],
    expected="Sign-in restores saved places and every bookmark icon reflects them.",
    observed="DataSync.start() and onSignedIn() have no caller. The trigger starts lazily when a list observes the wishlist and runs once per process, so a later sign-in in the same process does not request a sync. The destination page observes only observeIsWishlisted.",
    cause="Integration hooks documented in DataSync were not connected.",
    user="A saved place can show as unsaved after reinstall or account switch.",
    tech="Room state diverges from the server until Profile or Wishlist calls sync().",
    fix="Call DataSync.start() from RovaApplication and onSignedIn() from the session hook.", owner="android",
    tests=["After sign-in a sync is enqueued"], accept=["Bookmarks are correct on the first destination opened"], cx="S", launch="UNKNOWN")

add(518, title="Account theme and appearance are uploaded but never read back",
    feat=["FEAT-017", "FEAT-004"], journey=["S17-22"], layer=["android-data"], sev="P2", conf="CONFIRMED",
    refs=[ref(f"{DATA}/account/AccountRepositories.kt", r"override suspend fun accountPreferences", 6),
          ref(F("settings", "SettingsViewModel.kt"), r"private suspend fun syncBestEffort", 4)],
    symbol=["ProfileRepository.accountPreferences"],
    expected="Preferences follow the account to a new install or second device.",
    observed="accountPreferences() (GET /me/preferences) has no caller, and Me.preferences is not applied to the local store.",
    cause="Download direction not wired.", user="Theme resets to the default after reinstall.", tech="One-way sync.",
    fix="Apply Me.preferences to the local store after sign-in.", owner="android",
    tests=["Sign-in applies the server theme"], accept=["Theme restored on a new install"], cx="S")

add(519, title="OS location-permission changes are never reported to the server",
    feat=["FEAT-017", "FEAT-004"], journey=["S17-02", "S17-20"], layer=["android-logic"], sev="P2", conf="HIGH CONFIDENCE",
    refs=[ref(f"{DATA}/account/AccountRepositories.kt", r"val update = LocationAuthorizationUpdateDto", 2),
          ref(f"{DATA}/presence/VenuePresence.kt", r"override fun onPermissionsChanged", 8),
          ref("contracts/openapi.yaml", r"Call after the permission screen", 4)],
    symbol=["VenuePresenceController", "ProfileRepository.setConsent"],
    expected="The contract asks for PUT /me/location-authorization after the permission screen and whenever the OS permission changes; granted=false deletes retained presence records.",
    observed="The call is made only from consent toggles, venue authorization and pending withdrawals. Revoking permission in system settings stops device monitoring but sends nothing.",
    cause="No permission-change reporter.",
    user="Data the user believes is withdrawn stays retained until server retention ends.",
    tech="Server authorization state diverges from the device.",
    data="Retained observations are not deleted on OS revocation.",
    fix="On app resume compare OS permission with the server authorization and send granted=false when revoked.",
    owner="android", tests=["Revoked permission triggers one granted=false call"],
    accept=["Server state matches the OS permission after the next app start"], cx="M", launch="UNKNOWN")

add(521, title="Community, Local Awareness and inbox lists cannot be refreshed while they stay open",
    feat=["FEAT-009", "FEAT-010", "FEAT-016"], journey=["S17-18", "S17-20"], layer=["android-ui", "android-logic"],
    sev="P2", conf="CONFIRMED",
    refs=[ref(F("footprints", "FootprintViewModels.kt"), r"fun syncFromRepository", 12),
          ref(F("localawareness", "LocalAwarenessViewModel.kt"), r"fun syncFromRepository", 12),
          ref(F("notifications", "NotificationsViewModel.kt"), r"fun refresh\(\)", 4)],
    symbol=["CommunityFootprintsViewModel.syncFromRepository", "LocalAwarenessViewModel.syncFromRepository"],
    expected="Pull to refresh or resume fetches new items.",
    observed="Only Explore and Quiet Nearby have pull to refresh. Resume handlers on the community feeds re-read in-memory items without a request. Lists reload only when the screen is recreated, or the filter, sort or area changes.",
    cause="No refresh path on these screens.", user="New posts do not appear.", tech="Stale lists for the life of the ViewModel.",
    fix="Add pull to refresh, and revalidate on resume when the freshness window has passed.", owner="android",
    tests=["Refresh triggers one request and keeps content visible"], accept=["Each feed can be refreshed by the user"], cx="M")

add(522, title="Most screens wait for the network even when a valid cached copy exists, and identical requests are not shared",
    feat=["FEAT-005", "FEAT-006", "FEAT-009", "FEAT-010"], journey=["S17-18", "S17-19", "S17-21"],
    layer=["android-data", "android-network"], sev="P2", conf="CONFIRMED",
    refs=[ref(f"{DATA}/cache/CachedReads.kt", r"suspend fun <D, T> read\(", 20),
          ref(f"{NET}/http/RovaHttpClients.kt", r"\): OkHttpClient = OkHttpClient\.Builder\(\)", 8),
          ref(EXPLORE_VM, r"when \(val result = explore\.explore\(area\)\)"),
          ref(QN_VM, r"val feedResult = explore\.explore\(area\)")],
    symbol=["CachedReads.read", "ExploreViewModel.load", "QuietNearbyViewModel.load"],
    expected="Valid saved data renders immediately and is revalidated in the background.",
    observed="CachedReads returns the cache only after Offline, 429 or 5xx. There is no freshness check before calling, no in-flight de-duplication and no OkHttp cache. Explore and Quiet Nearby each call GET /explore for the same area. Destination detail, saved places and notifications are exceptions.",
    cause="Read-through cache designed as an offline fallback.",
    user="Skeletons on every cold start and long waits on slow networks (15 s connect, 30 s read timeouts).",
    tech="Repeated identical reads.", perf="Not measured. Time to content is bounded by the network on each new screen instance.",
    cost="Extra API and database load.",
    fix="Emit the cached copy first when within stale_after (as observeDestination does) and share in-flight explore requests.",
    owner="android", tests=["Cached explore renders before the network result", "One /explore call per area within the freshness window"],
    accept=["No skeleton when unexpired data is stored"], cx="M", launch="UNKNOWN")

add(523, title="One Quiet Nearby load can issue about 13 requests",
    feat=["FEAT-006"], journey=["S17-06", "S17-19"], layer=["android-logic", "contract"], sev="P2", conf="HIGH CONFIDENCE",
    refs=[ref(QN_VM, r"first\.carousel\(\)\.drop\(1\)\.map", 14), ref(QN_VM, r"private suspend fun withPhotos", 18),
          ref(QN_VM, r"const val MAX_ALTERNATIVES = 3")],
    symbol=["QuietNearbyViewModel.load", "QuietNearbyViewModel.withPhotos"],
    expected="One or two requests deliver the tab.",
    observed="Worst case: 1 explore, 3 quiet-nearby (hero plus 2 carousel pages) and up to 9 destination detail reads (3 alternatives per page without a cached credited photo). Count derived from code, not measured.",
    cause="quiet-nearby returns primary_photo_url without attribution (CC-20), so Android fetches each detail for a credit.",
    user="Photos pop in late on slow networks.", tech="Request amplification.",
    perf="Extra round trips on the main tab; not measured.", cost="Extra server and database work per user.",
    fix="Return the credited photo object on quiet alternatives (PR #14 adds primary_photo) and prefetch carousel pages only when swiped.",
    owner="contract", deps=["[not in snapshot: origin/backend/perf-batch2] contract 0.13.0"],
    tests=["Loading Quiet Nearby makes no destination-detail calls"], accept=["At most one request per visible page"], cx="M")

add(524, title="Android asks for on-demand crowd lookups on routine screen opens",
    feat=["FEAT-006"], journey=["S17-06", "S17-07", "S17-19"], layer=["android-logic"], sev="P2", conf="CONFIRMED",
    refs=[ref(QN_VM, r"fetch = if \(hasLoaded\) CrowdFetch\.CACHE else CrowdFetch\.DEMAND"),
          ref(QN_VM, r"fun refresh\(\)", 3),
          ref(CI_VM, r"crowd\.requestCondition\(destinationId\)")],
    symbol=["QuietNearbyViewModel", "CrowdInsightsViewModel.loadCrowd"],
    expected="Client triggers of paid provider lookups are deliberate and bounded.",
    observed="fetch=demand is sent on the first Quiet Nearby load of each ViewModel (again after process death), on every pull-to-refresh and retry, and on every opening of Crowd insights. The client has no cooldown or check of the value's age. Whether a demand request spends provider credits is decided by the server.",
    cause="Cost control is left entirely to the backend.",
    user="NONE directly.", tech="Demand traffic scales with screen opens.",
    cost="Potential BestTime credit consumption; amount UNVERIFIED (Agents B and H).",
    deps=["Server-side budget, dedup and freshness checks"],
    fix="Send demand only when the held value is expired or missing, and verify server guards.", owner="android",
    tests=["Reopening insights within valid_until sends fetch=cache"], accept=["No demand call while a valid value is held"], cx="S", crowd=True, launch="UNKNOWN")

add(525, title="Demo data is not labelled: the demo ribbon is never drawn and demo wording is stripped",
    feat=["FEAT-001", "FEAT-006"], journey=["S17-24"], layer=["android-ui"], sev="P2", conf="CONFIRMED",
    refs=[ref(SHELLVM, r"val showDemoRibbon", 3), ref(SHELL, r"fun RovaAppShell", 5),
          ref("android/core/designsystem/src/main/kotlin/com/rova/core/designsystem/DisplayCopy.kt", r"internal fun privateDisplayCopy", 7)],
    symbol=["AppShellViewModel.showDemoRibbon", "RovaAppShell", "privateDisplayCopy"],
    expected="Synthetic content is identifiable whenever the server reports simulated_data.",
    observed="showDemoRibbon is computed but no composable collects it; RovaDemoRibbon is used only by the component catalogue. Demo builds also remove ' (demo)' and 'simulated' wording, and basis=simulated crowd values carry no label.",
    cause="Labels removed to match mock-ups.",
    user="Testers or viewers can take synthetic places, footprints and crowd levels as real.",
    tech="A live build pointed at a demo backend would also show no label.",
    data="Risk of synthetic content being presented as genuine (spec section 4).",
    fix="Render the ribbon whenever simulated_data is true.", alt="Product owner records that unlabelled demo builds are acceptable and never shared.",
    owner="product-owner", tests=["Shell test: ribbon visible when simulated_data=true"],
    accept=["Live builds show a label for simulated data"], cx="S", seed=False, launch="UNKNOWN")

add(526, title="Deep links and notifications to a tip or community footprint fail unless it is already loaded",
    feat=["FEAT-009", "FEAT-010", "FEAT-016"], journey=["S17-05", "S17-15", "S17-20"], layer=["android-data", "contract", "backend-api"],
    sev="P2", conf="CONFIRMED",
    refs=[ref(f"{DATA}/community/CommunityRepositories.kt", r"override suspend fun tip\(id", 9),
          ref(f"{DATA}/community/CommunityRepositories.kt", r"override suspend fun communityFootprint\(id", 7),
          ref("android/core/navigation/src/main/kotlin/com/rova/core/navigation/DeepLinks.kt", r'"local-awareness" ->', 2)],
    symbol=["LocalAwarenessRepository.tip", "FootprintRepository.communityFootprint", "DeepLinks.parse"],
    expected="A valid link opens the item.",
    observed="The contract has no GET by id for tips or community footprints (CC-21, CC-22). The repositories search the in-memory index and cached first pages, then return NotFound.",
    cause="Missing read endpoints.", user="'Not found' for content that exists.", tech="Client workaround cannot cover cold starts.",
    fix="Add GET by id for both resources in a new contract version.", alt="Do not emit these deep links.",
    owner="contract", tests=["Cold-start deep link renders the item"], accept=["Every allowed deep link resolves or explains removal"], cx="M", integ=True)

add(537, title="Crowd contribution opt-in is hidden in Settings; setup shows consent wording without a control",
    feat=["FEAT-004", "FEAT-017", "FEAT-006"], journey=["S17-01", "S17-08"], layer=["android-ui"], sev="P2", conf="CONFIRMED",
    refs=[ref(F("setup", "SetupPermissionsScreen.kt"), r"R\.string\.setup_permissions_consent_note"),
          ref(F("setup", "SetupPermissionsViewModel.kt"), r"fun setCrowdContribution", 3),
          ref(F("settings", "PrivacyScreen.kt"), r"Preserve revocation for accounts with an existing grant", 6)],
    symbol=["SetupPermissionsContent", "SetupPermissionsViewModel.setCrowdContribution", "PrivacyScreen"],
    expected="If launch crowd data relies on contributors, the user can find and make the choice.",
    observed="Setup says 'With your consent, location data helps estimate crowds' but offers no consent control (setCrowdContribution is uncalled). The only opt-in is Settings > Privacy > Venue visit detection, shown only when the server has a disclosure version.",
    cause="Consent control removed from setup.", user="Unclear whether consent was given.",
    tech="Contributor-based crowd data will be sparse.",
    fix="Product owner to choose: offer the opt-in (with full disclosure) in setup, or remove the sentence.",
    owner="product-owner", tests=["Setup state matches server authorization"], accept=["Consent wording always comes with a choice"], cx="S", crowd=True, launch="UNKNOWN")

# ---------------------------------------------------------------- P3
def p3(n, title, feat, journey, layer, refs, symbol, expected, observed, cause, user, fix, owner, test, cx="S", conf="CONFIRMED", **kw):
    kw.setdefault("tech", "Minor; no contract break.")
    add(n, title=title, feat=feat, journey=journey, layer=layer, sev=kw.pop("sev", "P3"), conf=conf, refs=refs, symbol=symbol,
        expected=expected, observed=observed, cause=cause, user=user, fix=fix, owner=owner, tests=[test],
        accept=[expected], cx=cx, **kw)


p3(527, "Destination hero downloads original-size photos", ["FEAT-012"], ["S17-07"], ["android-ui", "android-network"],
   [ref(F("destination", "DestinationVisuals.kt"), r"model = if \(highQuality", 1)], ["PlacePhoto"],
   "A screen-sized image is downloaded.",
   "With highQuality=true the hero pager loads photo.url and uses thumbnail_url only on error. Original file sizes are not measured here.",
   "Sharpness preference.", "Slow, data-heavy hero images on mobile networks.",
   "Request a width-bounded rendition from the server or provider.", "backend", "Hero request size stays within an agreed budget",
   conf="HIGH CONFIDENCE", perf="Unmeasured; depends on source image size.", cost="Bandwidth if ROVA serves the originals.")
p3(528, "Search accepts 100 characters but the server limit is 80", ["FEAT-008"], ["S17-11"], ["android-logic", "contract"],
   [ref(SEARCH_VM, r"const val MAX_QUERY = 100"), ref("contracts/openapi.yaml", r"- name: q$", 8)], ["SearchViewModel.MAX_QUERY"],
   "Client limit matches the contract (2 to 80).", "Queries of 81 to 100 characters are sent and receive 422.",
   "Constant differs from contract.", "Error state for long input.", "Set MAX_QUERY to 80.", "android", "81st character is not accepted")
p3(529, "Search errors have no retry action", ["FEAT-008"], ["S17-11", "S17-21"], ["android-ui"],
   [ref(F("search", "SearchScreen.kt"), r"UiStateContent\(", 4)], ["SearchScreen"],
   "A failed or offline search can be retried.",
   "UiStateContent is called without onRetry, and the query flow ignores an unchanged query, so the user must edit the text.",
   "Handler not passed.", "Dead-end error state.", "Add retry to SearchViewModel and pass it.", "android", "Retry re-sends the same query")
p3(530, "Several screens hard-code English strings", ["FEAT-007", "FEAT-009", "FEAT-010"], ["S17-14"], ["android-ui"],
   [ref(f"{UI}/ContributionMedia.kt", r'Text\("Upload failed'), ref(F("footprints", "RewardViewModel.kt"), r'error = "Retry the interrupted order'),
    ref(F("offlinemaps", "OfflineViewer.kt"), r"3D terrain is unavailable")], ["ContributionMedia", "RewardViewModel", "OfflineViewer"],
   "User-facing text comes from resources.", "Upload, rewards and offline viewer text is written in code.", "Shortcut.",
   "Cannot be localised or reviewed centrally.", "Move to string resources.", "android", "Lint hard-coded text check passes")
p3(531, "Inbox is reachable only from Profile and no unread indicator is shown", ["FEAT-016"], ["S17-20"], ["android-ui"],
   [ref(f"{UI}/MainTabHeader.kt", r"^fun MainTabHeader\(", 14), ref(F("explore", "ExploreScreen.kt"), r"val onNotifications"),
    ref(f"{DATA}/notifications/CachedNotificationRepository.kt", r"override fun observeUnreadCount", 3)],
   ["MainTabHeader", "NotificationRepository.observeUnreadCount"],
   "Unread notifications are discoverable.",
   "Tab headers have no bell; onNotifications callbacks are unused; observeUnreadCount has no UI caller. A notification without a valid deep link shows 'link unavailable'.",
   "Header design dropped the bell.", "Alerts go unnoticed, more so without push (FINDING-505).",
   "Product decision on a header bell or profile badge.", "product-owner", "Badge reflects unread count")
p3(532, "Footprint and tip drafts are lost on process death", ["FEAT-009", "FEAT-010"], ["S17-20"], ["android-logic"],
   [ref(F("footprints", "FootprintViewModels.kt"), r"class LeaveFootprintViewModel", 14),
    ref(F("localawareness", "PostTipViewModel.kt"), r"class PostTipViewModel", 10)],
   ["LeaveFootprintViewModel", "PostTipViewModel"],
   "Typed text and an uploaded photo survive process recreation.",
   "Draft state, idempotency key and photo_upload_id live only in memory; other forms use SavedStateHandle.",
   "SavedStateHandle not used.", "Retyping and re-uploading; orphaned uploads.", "Persist the draft in SavedStateHandle.", "android",
   "Recreation test keeps the draft")
p3(533, "Photo upload rejects common phone photos and reports every failure the same way", ["FEAT-009", "FEAT-010"], ["S17-14"],
   ["android-logic", "android-network"], [ref(f"{UI}/ContributionMedia.kt", r"suspend fun upload", 24)], ["ContributionUpload.upload"],
   "Large or HEIC photos are converted on device, and errors state the reason.",
   "HEIC and files over 10 MB are rejected; raw bytes are uploaded without resize; 401, 413, 415 and 429 all show the same message. The server re-encodes to JPEG and writes no EXIF.",
   "Upload bypasses safeApiCall.", "Uploads fail without a usable explanation.",
   "Downscale and re-encode on device and map error codes.", "android", "A 20 MB HEIC photo uploads", cx="M")
p3(534, "Map discovery hides a failed nearby request", ["FEAT-012"], ["S17-21"], ["android-logic"],
   [ref(F("destination", "MapDiscoveryScreen.kt"), r"val nearby = \(destinations\.nearby", 1)], ["MapDiscoveryViewModel.load"],
   "A failed load is shown and can be retried.",
   "A failure becomes an empty list; only the focused place is pinned, with no message.",
   "Result collapsed with orEmpty().", "Looks like there is nothing nearby.", "Keep the error in state and offer retry.", "android",
   "Offline map discovery shows an offline notice")
p3(535, "Destination retry sends the same request twice", ["FEAT-012"], ["S17-21"], ["android-logic"],
   [ref(F("destination", "DestinationViewModel.kt"), r"fun retry\(\)", 5)], ["DestinationViewModel.retry"],
   "One request per retry.", "retry() restarts observeDestination, which refreshes, and also calls refresh().",
   "Redundant call.", "NONE visible.", "Remove the extra refresh.", "android", "Retry issues one GET")
p3(536, "The Explore hero requests a 50-item Hidden Gems page to show one card", ["FEAT-005", "FEAT-011"], ["S17-03"],
   ["android-data"], [ref(EXPLORE_VM, r"private fun loadFeatured", 14),
                      ref(f"{DATA}/discovery/DiscoveryRepositories.kt", r"service\.getHiddenGems\(", 1)],
   ["ExploreViewModel.loadFeatured"],
   "The hero asks only for what it shows.",
   "For Plus users each Explore load also calls /explore/hidden-gems with limit=50 and shows the first item.",
   "Shared repository method fixes the page size.", "NONE visible.", "Pass a small limit for the hero.", "android",
   "Hero request uses a small limit", gems=True, perf="Larger payload than needed; not measured.")
p3(538, "Photo-book pages ignore EXIF orientation", ["FEAT-010"], ["S17-14"], ["android-logic"],
   [ref(F("footprints", "RewardViewModel.kt"), r"private fun jpeg\(uri", 22)], ["RewardViewModel.jpeg"],
   "Printed pages keep the photo's orientation.",
   "BitmapFactory decode followed by JPEG compress drops the orientation tag without rotating the pixels.",
   "Orientation not applied.", "Sideways pages in a physical reward.", "Decode with ImageDecoder, which applies orientation.", "android",
   "A rotated source photo is uploaded upright", conf="HIGH CONFIDENCE")

findings.sort(key=lambda f: int(f["id"].split("-")[1]))
OUT.write_text(json.dumps({"agent": "A", "snapshotSha": SHA, "findings": findings}, indent=1) + "\n")
from collections import Counter
print(len(findings), sorted(Counter(f["severity"] for f in findings).items()))
