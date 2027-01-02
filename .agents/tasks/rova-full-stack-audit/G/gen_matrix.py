"""Agent G: writes docs/audit/full-stack-integration/07-integration/INTEGRATION_TRACE_MATRIX.json.

One record per spec section 17 journey (S17-01 .. S17-24, D's JOURNEY-2001 .. 2024) plus a compact record per additional
journey D found in code (JOURNEY-2025 .. 2045). Layer statuses use the section 17 vocabulary.
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
OUT = WT / "docs/audit/full-stack-integration/07-integration/INTEGRATION_TRACE_MATRIX.json"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

A = "android"
F = f"{A}/feature"
CORE = f"{A}/core"
EXPLORE_VM = f"{F}/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt"
QN_VM = f"{F}/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt"
QN_SCREEN = f"{F}/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt"
DEST_VM = f"{F}/destination/src/main/kotlin/com/rova/feature/destination/DestinationViewModel.kt"
DEST_SCREEN = f"{F}/destination/src/main/kotlin/com/rova/feature/destination/DestinationScreen.kt"
SEARCH_VM = f"{F}/search/src/main/kotlin/com/rova/feature/search/SearchViewModel.kt"
WISH_VM = f"{F}/wishlist/src/main/kotlin/com/rova/feature/wishlist/WishlistViewModel.kt"
EDIT_VM = f"{F}/profile/src/main/kotlin/com/rova/feature/profile/EditProfileViewModel.kt"
SIGNIN_VM = f"{F}/auth/src/main/kotlin/com/rova/feature/auth/SignInViewModel.kt"
SHELL_VM = f"{A}/app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt"
SHELL = f"{A}/app/src/main/kotlin/com/rova/app/ui/RovaAppShell.kt"
DISC_REPO = f"{CORE}/data/src/main/kotlin/com/rova/core/data/discovery/DiscoveryRepositories.kt"
CACHED = f"{CORE}/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt"
CROWD_REPO = f"{CORE}/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt"
WISH_REPO = f"{CORE}/data/src/main/kotlin/com/rova/core/data/wishlist/OfflineFirstWishlistRepository.kt"
COMM_REPO = f"{CORE}/data/src/main/kotlin/com/rova/core/data/community/CommunityRepositories.kt"
ACCT_REPO = f"{CORE}/data/src/main/kotlin/com/rova/core/data/account/AccountRepositories.kt"
SESSION = f"{CORE}/session/src/main/kotlin/com/rova/core/session/DefaultSessionRepository.kt"
SERVICES = f"{CORE}/network/src/main/kotlin/com/rova/core/network/service/Services.kt"
SAFE = f"{CORE}/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt"
AUTHN = f"{CORE}/network/src/main/kotlin/com/rova/core/network/auth/TokenRefreshAuthenticator.kt"
COMMON_MAP = f"{CORE}/network/src/main/kotlin/com/rova/core/network/mapper/CommonMappers.kt"
CROWD_MAP = f"{CORE}/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt"
CROWD_MODEL = f"{CORE}/model/src/main/kotlin/com/rova/core/model/Crowd.kt"
B = "backend/app"
DISC_ROUTER = f"{B}/domains/discovery/router.py"
DISC_SERVICE = f"{B}/domains/discovery/service.py"
LA = f"{B}/domains/discovery/local_awareness.py"
CROWD_ROUTER = f"{B}/domains/crowds/router.py"
QUIET = f"{B}/domains/crowds/quiet.py"
ENGINE = f"{B}/domains/crowds/engine.py"
BT_READ = f"{B}/domains/crowds/besttime/read.py"
ENG_ROUTER = f"{B}/domains/engagement/router.py"
AUTH_ROUTER = f"{B}/domains/auth/router.py"
USERS_ROUTER = f"{B}/domains/users/router.py"
CREATORS = f"{B}/domains/creators/router.py"

LAYERS = ["ui", "viewModel", "repositoryCache", "networkClient", "httpRequest", "routeAuth", "serviceDb",
          "externalProvider", "serialization", "androidDeserializationMapping", "uiStateRendered", "persistenceRetrieval"]


def chain(**kw) -> list:
    out = []
    for layer in LAYERS:
        v = kw.get(layer, ("NOT APPLICABLE", "", ""))
        status, ref, note = (list(v) + ["", ""])[:3]
        out.append({"layer": layer, "status": status, "ref": ref, "note": note})
    return out


def j(jid, s17, name, feats, scope, outcome, ver, brk, ch, happy, failures, findings, tests, evidence, persistence="n/a"):
    return {"journey": jid, "s17": s17, "name": name, "features": feats, "launchScope": scope, "outcome": outcome,
            "verification": ver, "breakPoint": brk, "chain": ch, "happyPath": happy, "failurePaths": failures,
            "persistenceAndRetrieval": persistence, "findings": findings, "tests": tests, "evidence": evidence}


def V(server, android_net, ui="STATICALLY VERIFIED", device="BLOCKED"):
    if ui == "NOT APPLICABLE" and android_net == "NOT APPLICABLE":
        return {"overall": "ABSENCE CONFIRMED AT RUNTIME (404)", "server": server, "androidNetworkAndMapping": android_net,
                "androidUiViewModelRoom": "STATICALLY VERIFIED (no screen)", "device": device}
    if server.startswith("RUNTIME") and android_net.startswith("RUNTIME"):
        overall = "PARTIAL RUNTIME: SERVER + ANDROID NETWORK/MAPPING"
    elif server.startswith("RUNTIME"):
        overall = "PARTIAL RUNTIME: SERVER ONLY"
    elif server == "NOT APPLICABLE" and android_net == "NOT APPLICABLE":
        overall = "STATIC ONLY"
    else:
        overall = "STATIC ONLY"
    return {"overall": overall, "server": server, "androidNetworkAndMapping": android_net, "androidUiViewModelRoom": ui,
            "device": device}


RT = "RUNTIME VERIFIED"
RTJ = "RUNTIME VERIFIED (JVM client stack over HTTP)"
ST = "STATICALLY VERIFIED"
W, WD, ST_, INC, INCOR, DUD, DUI, MOCK, SIL, NP = ("WORKS", "WORKS WITH DEFECT", "STOPS", "INCOMPLETE", "RETURNS INCORRECT INFORMATION",
                                                    "DEPENDS ON UNAVAILABLE DATA", "DEPENDS ON UNAVAILABLE INFRASTRUCTURE",
                                                    "FALLS BACK TO MOCK", "SILENTLY FAILS", "NOT PRESENT")

J = []

J.append(j("JOURNEY-2001", "S17-01", "First launch, location granted",
           ["FEAT-001", "FEAT-002", "FEAT-003", "FEAT-004", "FEAT-2000", "FEAT-005"], "LAUNCH", "WORKS WITH DEFECTS",
           V(RT, ST),
           {"layer": "externalProvider/auth configuration", "location": f"{AUTH_ROUTER}:17-34; {B}/core/config.py:46",
            "what": "A live build and backend cannot sign anyone in until Google OAuth client IDs exist on both sides "
                    "(FINDING-2017, FINDING-509, FINDING-1018). With them, the chain works but the first Explore is empty "
                    "on a launch database (FINDING-3000, FINDING-3001)."},
           chain(ui=(WD, f"{SHELL_VM}:127-133", "StartGate: SignIn -> Intro -> Name -> Theme -> Permissions -> Explore. Terms/Privacy not openable (FINDING-502/2005)"),
                 viewModel=(W, f"{SIGNIN_VM}; {SESSION}:119-120", "signInWithGoogle(idToken)"),
                 networkClient=(W, f"{SERVICES}:115", "AuthService on the auth client (no bearer)"),
                 httpRequest=(W, "POST /api/v1/auth/google", "then PATCH /me, PATCH /me/preferences, GET /explore?lat&lon (3 decimals)"),
                 routeAuth=(DUI, f"{AUTH_ROUTER}:17-34", "Needs ROVA_GOOGLE_OAUTH_CLIENT_IDS; 503 google_sign_in_not_configured otherwise"),
                 serviceDb=(W, f"{USERS_ROUTER}:39-56", "user, identity, session rows; is_new_user=true (TEST-3501)"),
                 externalProvider=(DUI, "Google JWKS", "Runtime used a synthetic JWKS through the backend test hook"),
                 serialization=(W, "", "SignInResponse with tokens and MeDto"),
                 androidDeserializationMapping=(ST, f"{CORE}/network/src/main/kotlin/com/rova/core/network/mapper/AccountMappers.kt:50", "decoded in E's TEST-2503"),
                 uiStateRendered=(DUD, f"{EXPLORE_VM}:104-147", "Explore content empty on a launch DB; destination sections not rendered (FINDING-510)"),
                 persistenceRetrieval=(W, "", "Session tokens stored on device (static); name persists server-side (TEST-3505)")),
           "Synthetic Google token -> 200 is_new_user -> PATCH name/theme 200 -> explore 200 (empty sections with reasons on an empty DB)",
           ["Live OAuth client IDs unset -> sign-in impossible (static)", "Placeholder disclosure version -> PUT location-authorization 503 location_disclosure_not_configured (not on the UI path)",
            "No permission prompt after setup on later screens (FINDING-2012)"],
           ["FINDING-2017", "FINDING-509", "FINDING-1018", "FINDING-502", "FINDING-2005", "FINDING-537", "FINDING-510", "FINDING-3000", "FINDING-3001", "FINDING-3503"],
           ["TEST-3500", "TEST-3501"], ["TMP/G/live_run.json journey S17-01, S17-23"],
           "Profile name and theme stored server-side; onboarding flags on device"))

J.append(j("JOURNEY-2002", "S17-02", "First launch, location denied", ["FEAT-004", "FEAT-2000", "FEAT-2001", "FEAT-005", "FEAT-006"],
           "LAUNCH", "WORKS WITH DEFECTS", V(RT, ST),
           {"layer": "serviceDb (area scoping)", "location": f"{DISC_ROUTER}:57-66,110; {DISC_SERVICE}:472-478",
            "what": "After the user picks an area, explore and community footprints search 25 km around the area's point, "
                    "not the area (FINDING-3502). The choice can never be cleared (FINDING-500/2004)."},
           chain(ui=(WD, f"{EXPLORE_VM}:104-121", "areaRequired -> 'Choose area' -> SearchRoute(area); Explore hides search and cards meanwhile (FINDING-2010)"),
                 viewModel=(W, f"{EXPLORE_VM}:143-147", "deviceArea() null -> no request is sent (AreaQuery.withPlace(None) == null)"),
                 repositoryCache=(W, f"{DISC_REPO}:54-70", "cache key explore/place/<id>"),
                 httpRequest=(W, "GET /api/v1/explore?place_id=", "Quiet Nearby sends the area's point as lat/lon instead (CommonMappers.kt:202-206)"),
                 routeAuth=(W, f"{DISC_ROUTER}:77-110", "optional auth"),
                 serviceDb=(INCOR, f"{DISC_SERVICE}:472-478", "place point + radius; TEST-3513: 'South Goa' -> 2 North Goa items, 0 favourites"),
                 serialization=(W, "", ""),
                 androidDeserializationMapping=(ST, f"{CORE}/network/src/main/kotlin/com/rova/core/network/mapper/DiscoveryMappers.kt:148", ""),
                 uiStateRendered=(WD, "", "Area name shown; hero and favourites may be empty for a district"),
                 persistenceRetrieval=(WD, "", "Manual area persisted in DataStore, survives sign-out (FINDING-500)")),
           "No location -> explicit location_not_provided -> user picks 'South Goa' -> content for a 25 km circle around Margao",
           ["Quiet Nearby with no origin -> 422 location_required -> areaRequired state", "Explore failure without cache hides all entry points (FINDING-2010)"],
           ["FINDING-3502", "FINDING-500", "FINDING-2004", "FINDING-2010", "FINDING-2012", "FINDING-501"],
           ["TEST-3500", "TEST-3510", "TEST-3513"], ["TMP/G/live_run.json S17-02", "TMP/G/demo_run.json S17-12"],
           "Manual area on device only"))

J.append(j("JOURNEY-2003", "S17-03", "Explore, scroll all sections", ["FEAT-005"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "uiStateRendered", "location": f"{EXPLORE_VM}:184-189 (toHome keeps sections); ExploreScreen renders hero + 3 cards only",
            "what": "The server returns Nearby Favourites and Discover sections and Android maps them, but no composable renders "
                    "them (FINDING-510; owner rule per D). There is nothing to scroll."},
           chain(ui=(INC, "SCREEN-007", "Hidden Gems hero, Local Awareness, Community Footprints, Refer a Friend cards"),
                 viewModel=(W, f"{EXPLORE_VM}:104-147", "load(); Plus users also loadFeatured() with limit 50 (FINDING-536)"),
                 repositoryCache=(WD, f"{DISC_REPO}:54-70; {CACHED}:55-73", "network first, cache only on failure (FINDING-522)"),
                 networkClient=(W, f"{SERVICES}:187-193", ""),
                 httpRequest=(W, "GET /api/v1/explore?lat&lon", ""),
                 routeAuth=(W, f"{DISC_ROUTER}:77-157", "optional bearer"),
                 serviceDb=(W, f"{DISC_SERVICE}:416-460", "200 nearest, favourites need 3 distinct users (community_min_cohort)"),
                 serialization=(W, "", "freshness max_age_seconds 300; no Cache-Control/ETag"),
                 androidDeserializationMapping=(RTJ, f"{CORE}/network/src/main/kotlin/com/rova/core/network/mapper/DiscoveryMappers.kt:148-170", "TEST-3508/3515"),
                 uiStateRendered=(INC, "", "sections never drawn"),
                 persistenceRetrieval=("NOT APPLICABLE", "", "")),
           "Demo: 6 favourites, 20 discover items returned and mapped; screen shows hero and cards only",
           ["No area -> areaRequired", "Offline without cache -> entry points hidden (FINDING-2010)"],
           ["FINDING-510", "FINDING-2016", "FINDING-536", "FINDING-522", "FINDING-1506"], ["TEST-3510", "TEST-3508", "TEST-3515"],
           ["TMP/G/demo_run.json result.journeys.explore"]))

J.append(j("JOURNEY-2004", "S17-04", "Hidden Gems, select destination", ["FEAT-011"], "DEFERRED",
           "DEFERRED (UNDER DEVELOPMENT - INTENTIONALLY DEFERRED)", V(RT, ST),
           {"layer": "n/a", "location": "TMP/hidden-gems/G.md", "what": "Deferred by product decision; not a defect. Observed behaviour recorded in the Hidden Gems note."},
           chain(ui=(ST, "SCREEN-017", "hero tap -> HiddenGemsRoute (Plus) or Plus popup"),
                 httpRequest=(W, "GET /api/v1/explore/hidden-gems?lat&lon&limit=50", ""),
                 routeAuth=(W, f"{DISC_ROUTER}:160-181", "free 403 plus_required (runtime); Plus 200 (5 items, demo)"),
                 serviceDb=(W, f"{DISC_SERVICE}:440-441", "hidden_gems_only filter"),
                 androidDeserializationMapping=(ST, "", "E decoded the page (TEST-2503)")),
           "Plus demo account: 5 gems near the simulated Palolem fix; first gem detail 200",
           ["Free user: 403 plus_required -> Plus popup"], ["FINDING-536"], ["TEST-3500", "TEST-3510"], ["TMP/hidden-gems/G.md"]))

J.append(j("JOURNEY-2005", "S17-05", "Local Experiences", ["FEAT-2011"], "EXCLUDED (product decision pending)", "NOT PRESENT",
           V(RT, "NOT APPLICABLE", ui="NOT APPLICABLE", device="NOT APPLICABLE"),
           {"layer": "all", "location": "ROVA_UI/KIRO_LOCAL.md:31 (per D)", "what": "No UI, endpoint or table; GET /api/v1/local-experiences -> 404. Local Awareness is the replacement."},
           chain(), "n/a", ["n/a"], ["FINDING-1025", "FINDING-2009"], ["TEST-3500"], ["TMP/G/live_run.json S17-05"]))

QN_CHAIN = chain(
    ui=(WD, f"{QN_SCREEN}:300-350,509-533", "hero pager, alternatives, favourites; alternative distance unlabelled (FINDING-3500)"),
    viewModel=(WD, f"{QN_VM}:188-259,262-292,413-441,451-480", "hero = first Nearby Favourite with credited photo; first load fetch=demand; photo fan-out"),
    repositoryCache=(W, f"{CROWD_REPO}:91-103", "crowd reads are never cached; explore cached per area"),
    networkClient=(W, f"{SERVICES}:324-332", "destination_id + fetch only (no lat/lon, no limit)"),
    httpRequest=(W, "GET /explore, GET /quiet-nearby?destination_id&fetch, GET /destinations/{id} x n", "9 requests (synthetic), 11 (demo)"),
    routeAuth=(W, f"{CROWD_ROUTER}:433-539", "optional auth; demand path only if BestTime configured"),
    serviceDb=(INCOR, f"{QUIET}:53-168; {ENGINE}:311-348", "duplicates not merged (FINDING-3501); relative levels compared across venues (FINDING-1004)"),
    externalProvider=(DUI, f"{BT_READ}:96-147", "BestTime off by default; no other current source (FINDING-1002)"),
    serialization=(WD, "", "QuietAlternative has no photo attribution (FINDING-2500)"),
    androidDeserializationMapping=(RTJ, f"{CROWD_MAP}:159-210", "distance_m mapped as user distance (FINDING-3500)"),
    uiStateRendered=(WD, "", "estimated values unqualified on hero/cards (FINDING-513); expiry only on recomposition (FINDING-514)"),
    persistenceRetrieval=("NOT APPLICABLE", "", "save toggle uses the wishlist chain (S17-13)"))

J.append(j("JOURNEY-2006", "S17-06", "Quiet Nearby", ["FEAT-006"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "serviceDb + externalProvider (data)", "location": f"{DISC_SERVICE}:447-470; {QN_VM}:213-216",
            "what": "The hero needs a Nearby Favourite (3 distinct users saving one place), which a launch database does not have "
                    "(FINDING-511, FINDING-3001); without a current crowd source every alternative is unverified (FINDING-1002). "
                    "When data exists: distances from the hero shown as user distances (FINDING-3500), duplicates (FINDING-3501)."},
           QN_CHAIN,
           "Synthetic: hero Obs Beach (observed moderate) -> 10 alternatives, verified_quieter/verified_low/unverified; closed places excluded",
           ["Empty DB: availability no_candidates -> UiState.Empty dead end (FINDING-2011)", "Explore fails -> failure state, no alternatives request",
            "quiet-nearby fails -> alternativesStatus UNAVAILABLE"],
           ["FINDING-3500", "FINDING-3501", "FINDING-1004", "FINDING-2500", "FINDING-511", "FINDING-3001", "FINDING-1002", "FINDING-513",
            "FINDING-514", "FINDING-524", "FINDING-1010", "FINDING-2011", "FINDING-523", "FINDING-1506"],
           ["TEST-3502", "TEST-3508", "TEST-3510", "TEST-3512", "TEST-3515"], ["TMP/G/live_run.json result.phases.L1.quiet", "TMP/G/demo_run.json result.journeys.quiet"]))

DEST_CHAIN = lambda brk_service, ext: chain(  # noqa: E731
    ui=(W, f"{DEST_SCREEN}:341-356", "CrowdStatus: Live / Estimated / Predicted label + BestTime credit"),
    viewModel=(W, f"{DEST_VM}:42-52,102-115", "crowdDisplay: level only from displayState().currentLevel"),
    repositoryCache=(WD, f"{DISC_REPO}:122-142", "cached copy first, then network; crowd keeps its own valid_until"),
    networkClient=(W, f"{SERVICES}:232", ""),
    httpRequest=(W, "GET /api/v1/destinations/{id}; Crowd insights: GET /crowds/conditions?destination_id&fetch=demand", ""),
    routeAuth=(W, f"{DISC_ROUTER}:333-344; {CROWD_ROUTER}:145-208", "optional auth; demand allowed anonymously (FINDING-1010)"),
    serviceDb=brk_service,
    externalProvider=ext,
    serialization=(W, "", "status/basis/source/valid_until/retrieved_at kept; never a default level"),
    androidDeserializationMapping=(RTJ, f"{COMMON_MAP}:143-178; {CROWD_MODEL}:122-140", "TEST-3508/3515"),
    uiStateRendered=(WD, "", "expiry re-evaluated only on recomposition (FINDING-514)"),
    persistenceRetrieval=("NOT APPLICABLE", "", ""))

J.append(j("JOURNEY-2007", "S17-07", "Destination with live crowd", ["FEAT-012", "FEAT-006"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "externalProvider", "location": f"{B}/core/config.py:107; {BT_READ}:96-147",
            "what": "Live values exist only if BestTime is enabled with keys and budget (off by default, FINDING-1002). With a cached "
                    "live row the chain is correct: estimated/provider_live -> Live(LOW) + BestTime credit (synthetic, TEST-3503/3508)."},
           DEST_CHAIN((W, f"{ENGINE}:311-348", "precedence: operator/demo row, then BestTime live, then contributor sample"),
                      (DUI, f"{BT_READ}:96-147", "provider disabled in all runs; synthetic cache rows only")),
           "btlive: estimated/low/provider_live/besttime, relative_busyness 30, confidence null -> Live(LOW); after valid_until -> Unavailable",
           ["Demand with provider disabled -> unavailable/provider_disabled", "Predictions for free users -> 403 plus_required"],
           ["FINDING-1002", "FINDING-1010", "FINDING-524", "FINDING-514", "FINDING-1005", "FINDING-1003"], ["TEST-3503", "TEST-3508"],
           ["TMP/G/live_run.json result.phases.L1.detail.btlive", "TMP/G/kotlin_out/g_live_stack_live.json"]))

J.append(j("JOURNEY-2008", "S17-08", "Destination with estimated crowd", ["FEAT-012", "FEAT-006"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "externalProvider/data + uiStateRendered", "location": f"{B}/core/config.py:79 (legacy_coordinate_observations_enabled=false)",
            "what": "No producer of contributor estimates is enabled by default (FINDING-1002). Where an estimate exists the destination "
                    "page labels it 'Estimated', but the Quiet Nearby hero and cards do not (FINDING-513); demo 'simulated' is never labelled (FINDING-525)."},
           DEST_CHAIN((W, f"{ENGINE}:311-348", ""), (DUD, "", "contributor pipeline off; demo uses basis=simulated")),
           "est: estimated/low/rova_contributor_sample -> Rova(LOW) + 'Estimated'; demo: estimated/simulated -> Rova(level) without a simulated label",
           ["Expired -> Unavailable"], ["FINDING-1002", "FINDING-513", "FINDING-525", "FINDING-537"], ["TEST-3503", "TEST-3508", "TEST-3515"],
           ["TMP/G/live_run.json result.phases.L1.detail.est"]))

J.append(j("JOURNEY-2009", "S17-09", "Destination without crowd", ["FEAT-012"], "LAUNCH", "WORKS", V(RT, RTJ),
           {"layer": "none", "location": "", "what": "Unknown, expired, closed and typical-only states all reach the UI as non-current states; nothing becomes low."},
           DEST_CHAIN((W, f"{ENGINE}:313-319", "no row -> no_recent_data; expired -> stale"), ("NOT APPLICABLE", "", "")),
           "none -> Unavailable(no_recent_data); stale -> Unavailable(stale); typ -> Typical(MODERATE); btclosed -> Closed",
           ["valid_until null would stay current forever on Android (FINDING-514); backend never emits it (FINDING-2503)"],
           ["FINDING-514", "FINDING-2503"], ["TEST-3503", "TEST-3508"], ["TMP/G/kotlin_out/g_live_stack_live.json S17-07-09"]))

J.append(j("JOURNEY-2010", "S17-10", "Quieter alternative", ["FEAT-006", "FEAT-012"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "serviceDb + androidDeserializationMapping", "location": f"{QUIET}:66-168; {CROWD_MAP}:181; {QN_SCREEN}:518-520",
            "what": "Selection is honest about evidence and excludes known-closed places, but compares venue-relative levels across "
                    "venues (FINDING-1004), returns duplicate places (FINDING-3501) and the card distance is from the hero (FINDING-3500)."},
           QN_CHAIN,
           "Tap alternative -> DestinationRoute -> GET /destinations/{id} (same chain as S17-07..09)",
           ["Alternative evidence expires -> label downgraded to UNVERIFIED only when the item is re-mapped (QuietNearbyViewModel.kt:75-79)",
            "No timezone on a destination -> 'verified' hours cannot exclude it when closed (TEST-3502; depends on FINDING-1518 load order)"],
           ["FINDING-3500", "FINDING-3501", "FINDING-1004", "FINDING-1006", "FINDING-1512", "FINDING-2500", "FINDING-513"],
           ["TEST-3502", "TEST-3512", "TEST-3508"], ["TMP/G/demo_run.json result.journeys.sweep"]))

J.append(j("JOURNEY-2011", "S17-11", "Search", ["FEAT-008"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "serviceDb (pagination)", "location": f"{DISC_ROUTER}:347-398",
            "what": "Load-more repeats results (4 of 20, FINDING-1012); 81-100 character queries are refused (FINDING-528); errors have no retry (FINDING-529)."},
           chain(ui=(WD, "SCREEN-010", "no suggestions, filters or sorting (FEAT-2012 not present)"),
                 viewModel=(W, SEARCH_VM, ""), repositoryCache=(W, f"{DISC_REPO}:84-105", "first page cached by hash"),
                 networkClient=(W, f"{SERVICES}:236-243", ""), httpRequest=(W, "GET /api/v1/search?q&lat&lon&type&cursor", ""),
                 routeAuth=(W, f"{DISC_ROUTER}:347-398", ""), serviceDb=(WD, f"{DISC_SERVICE}:481", "trigram over names; no alt names (FINDING-1517)"),
                 serialization=(W, "", ""), androidDeserializationMapping=(RTJ, "", "8 raw / 8 mapped (TEST-3508)"),
                 uiStateRendered=(ST, "", ""), persistenceRetrieval=("NOT APPLICABLE", "", "")),
           "q=beach -> 20 results -> load more -> 20 with 4 repeats", ["81 chars -> 422 validation_failed"],
           ["FINDING-1012", "FINDING-528", "FINDING-529", "FINDING-1517", "FINDING-1026"], ["TEST-3514", "TEST-3508"], ["TMP/G/demo_run.json S17-11"]))

J.append(j("JOURNEY-2012", "S17-12", "Filters and changing locations", ["FEAT-2001", "FEAT-2012", "FEAT-009", "FEAT-010"], "LAUNCH",
           "WORKS WITH DEFECTS", V(RT, ST),
           {"layer": "serviceDb (area scoping)", "location": f"{DISC_ROUTER}:57-66; {ENG_ROUTER}:393-397; {LA}:160-173",
            "what": "Changing to a chosen area gives different scopes per endpoint and includes places outside the area (FINDING-3502); "
                    "no destination filters exist; the manual area cannot be cleared (FINDING-2004)."},
           chain(ui=(INC, "SCREEN-010 (area purpose)", "area picker only; no destination filters"),
                 viewModel=(W, f"{EXPLORE_VM}:87-89", "areaSelection flow re-loads every tab"),
                 httpRequest=(W, "GET /search?type=place, /explore?place_id, /local-awareness?place_id, /footprints/community?place_id, /quiet-nearby?lat&lon", ""),
                 serviceDb=(INCOR, f"{DISC_SERVICE}:472-478", "point + radius vs boundary"),
                 androidDeserializationMapping=(ST, "", ""), uiStateRendered=(WD, "", ""),
                 persistenceRetrieval=(WD, "", "manual area persists across sign-out (FINDING-500)")),
           "Pick 'South Goa' -> explore 20 discover items (2 in North Goa), 0 favourites; Local Awareness 2 tips inside the boundary",
           ["Unknown category on /destinations -> 422", "bbox wider than 180 degrees accepted (FINDING-1516)"],
           ["FINDING-3502", "FINDING-2004", "FINDING-500", "FINDING-1023", "FINDING-1516"], ["TEST-3513", "TEST-3510"], ["TMP/G/demo_run.json S17-12"]))

J.append(j("JOURNEY-2013", "S17-13", "Save and reopen destination", ["FEAT-015", "FEAT-012"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "serviceDb (pagination) -> repositoryCache (sync)", "location": f"{ENG_ROUTER}:72-110; {WISH_REPO}:176-228",
            "what": "With more than 100 saves, page 2 of GET /wishlist returns 500 (FINDING-1000), fetchAll returns the failure and "
                    "pullChanges applies nothing: a new device never receives the user's saves."},
           chain(ui=(W, "SCREEN-018 bookmark; SCREEN-029", "optimistic toggle with rollback"),
                 viewModel=(W, f"{DEST_VM}:117-139; {WISH_VM}", "saved rows show no crowd or distance (FINDING-516)"),
                 repositoryCache=(WD, f"{WISH_REPO}:79-89,176-228", "Room + pending_mutations; sync on trigger; not synced after sign-in until a list opens (FINDING-517)"),
                 networkClient=(W, f"{SERVICES}:381-389", ""),
                 httpRequest=(W, "PUT /wishlist/{id}; GET /wishlist?since&limit=100&cursor; DELETE", ""),
                 routeAuth=(W, f"{ENG_ROUTER}:72-160", "bearer required"),
                 serviceDb=(ST_, "", "page 2 -> 500 for >100 saves (TEST-3511)"),
                 serialization=(W, "", "items carry crowd objects that Android discards"),
                 androidDeserializationMapping=(RTJ, "", "WishlistPageDto.toDomain (TEST-3508/3515)"),
                 uiStateRendered=(WD, "", ""),
                 persistenceRetrieval=(W, "", "save survives API restart; delta tombstone after delete (TEST-3504)")),
           "PUT 200 -> detail in_wishlist=true -> restart -> GET since contains the save -> DELETE 204 -> tombstone",
           ["101 saves -> page 2 HTTP 500 -> whole sync fails (TEST-3511)", "Destination deactivated -> entry with destination=null (FINDING-1028)",
            "Signed out -> SessionExpired, nothing recorded"],
           ["FINDING-1000", "FINDING-516", "FINDING-517", "FINDING-1028", "FINDING-1508"], ["TEST-3504", "TEST-3511", "TEST-3508"],
           ["TMP/G/live_run.json S17-13", "TMP/G/demo_run.json S17-13"], "Server rows persist across API restart; Room is the device source of truth"))

J.append(j("JOURNEY-2014", "S17-14", "Community Footprints", ["FEAT-010"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "uiStateRendered + content", "location": "SCREEN-014 (no report control); FINDING-3001",
            "what": "The chain works end to end on the server (create, share, read anonymously, react, persist), but the feed is empty "
                    "at launch and cannot be seeded truthfully (FINDING-3001), shared items cannot be reported from the app (FINDING-539), "
                    "and My Footprints breaks on page 2 and after a destination is deactivated (FINDING-1000, FINDING-1001)."},
           chain(ui=(WD, "SCREEN-013/014/015", ""), viewModel=(W, "CommunityFootprintsViewModel", ""),
                 repositoryCache=(W, f"{COMM_REPO}:195-215", ""), networkClient=(W, f"{SERVICES}:399-450", ""),
                 httpRequest=(W, "GET /footprints/community?lat&lon|place_id&sort&limit=100; PUT reactions; POST /footprints", "consent sent with 'pending-b13' (FINDING-503)"),
                 routeAuth=(W, f"{ENG_ROUTER}:226-279,361-453", ""),
                 serviceDb=(W, "", "verified within radius + accuracy, 30 min; anonymous feed"),
                 serialization=(WD, "", "photo URLs built from ROVA_API_BASE_URL (FINDING-2502)"),
                 androidDeserializationMapping=(RTJ, "", "community page decoded (TEST-3508/3515)"),
                 uiStateRendered=(WD, "", "owner's pending photos fail to load (FINDING-512)"),
                 persistenceRetrieval=(W, "", "footprint and reaction count persist across restart (TEST-3506)")),
           "Create verified shared footprint -> visible to another user -> reaction counted once -> persists after restart",
           ["Unverified fix + share -> 422 location_not_verified", "No consent -> 403 consent_required", "My footprints page 2 -> 500 (FINDING-1000)"],
           ["FINDING-539", "FINDING-2006", "FINDING-3001", "FINDING-1000", "FINDING-1001", "FINDING-1500", "FINDING-512", "FINDING-503", "FINDING-2502", "FINDING-1008"],
           ["TEST-3506", "TEST-3508", "TEST-3510"], ["TMP/G/live_run.json S17-14"], "footprints, footprint_reactions rows; verified after restart"))

J.append(j("JOURNEY-2015", "S17-15", "Community profile and post", ["FEAT-2010"], "UNKNOWN", "NOT PRESENT",
           V(RT, "NOT APPLICABLE", ui="NOT APPLICABLE", device="NOT APPLICABLE"),
           {"layer": "all", "location": "no route, screen or table", "what": "GET /api/v1/users/{id} and /api/v1/posts -> 404; footprints are anonymous. Blocks the planned ~100 profiles (Workflow 2 decision PD-1)."},
           chain(), "n/a", ["n/a"], ["FINDING-508", "FINDING-1015", "FINDING-1502", "FINDING-2008"], ["TEST-3500"], ["TMP/G/live_run.json S17-15"]))

J.append(j("JOURNEY-2016", "S17-16", "Refer a Friend", ["FEAT-021", "FEAT-2009"], "LAUNCH", "BROKEN", V(RT, ST),
           {"layer": "ui", "location": "SCREEN-040..042; applyReferralCode declared at Services.kt:542 with no caller",
            "what": "Only approved creators get a code and no screen lets the friend enter it. The backend accepts a creator's code "
                    "from a newcomer (201, demo), so the break is on Android and in programme gating (terms unpublished in live: 503)."},
           chain(ui=(ST_, "SCREEN-040", "'Refer a Friend' opens the Creator Programme application (FINDING-2003)"),
                 httpRequest=(W, "GET /creators/me; POST /creators/applications; POST /creators/referrals", ""),
                 routeAuth=(W, f"{CREATORS}:166-279", "live: application 503 creator_terms_not_published"),
                 serviceDb=(W, "", "demo: code applied 201"),
                 persistenceRetrieval=(WD, "", "creator referrals page 2 -> 500 (FINDING-1000)")),
           "Demo creator shares code -> newcomer applies it through the API -> 201 (no Android path)",
           ["Live: application refused until terms are published", "Normal user: no code"],
           ["FINDING-504", "FINDING-2002", "FINDING-2003", "FINDING-1024", "FINDING-1000", "FINDING-2504"], ["TEST-3500", "TEST-3510"],
           ["TMP/G/demo_run.json S17-16"]))

J.append(j("JOURNEY-2017", "S17-17", "Edit profile", ["FEAT-014"], "LAUNCH", "WORKS", V(RT, ST),
           {"layer": "none", "location": "", "what": "Display name only, by design of the current schema; persisted across API restart."},
           chain(ui=(W, "SCREEN-027", ""), viewModel=(W, EDIT_VM, ""), repositoryCache=(W, f"{ACCT_REPO}:87,169", ""),
                 networkClient=(W, f"{SERVICES}:166", ""), httpRequest=(W, "PATCH /api/v1/me", ""), routeAuth=(W, f"{USERS_ROUTER}:39-56", ""),
                 serviceDb=(W, "", "users.display_name"), serialization=(W, "", ""), androidDeserializationMapping=(ST, "", ""),
                 uiStateRendered=(ST, "", ""), persistenceRetrieval=(W, "", "after restart GET /me returns the new name (TEST-3505)")),
           "PATCH name -> 200 -> restart -> GET /me shows it", ["Empty name -> 422 string_too_short", "avatar/bio fields ignored (do not exist)"],
           ["FINDING-1015", "FINDING-1502"], ["TEST-3505"], ["TMP/G/live_run.json S17-17"], "users row"))

J.append(j("JOURNEY-2018", "S17-18", "Pull-to-refresh with valid cache", ["FEAT-2008", "FEAT-005", "FEAT-006"], "LAUNCH", "WORKS WITH DEFECTS",
           V(RT, ST),
           {"layer": "viewModel/repositoryCache", "location": f"{QN_VM}:183-185; {CACHED}:55-73",
            "what": "Refresh always goes to the network (no conditional request; server sends no Cache-Control or ETag) and Quiet "
                    "Nearby refresh re-sends fetch=demand, which can spend provider credits once enabled (FINDING-524)."},
           chain(ui=(WD, "Explore and Quiet Nearby only", "other lists have no pull-to-refresh (FINDING-521)"),
                 viewModel=(W, f"{EXPLORE_VM}:97-99; {QN_VM}:183-185", ""),
                 repositoryCache=(WD, f"{CACHED}:55-73", "network first; content kept on failure"),
                 httpRequest=(W, "GET /explore; GET /quiet-nearby?fetch=demand", "two identical explores both 200, new generated_at"),
                 serialization=(W, "", "freshness.max_age_seconds 300, stale_after = generated_at + 300 s")),
           "Second identical GET /explore -> 200 full body", ["Refresh offline -> cached copy served as stale"],
           ["FINDING-524", "FINDING-521", "FINDING-522"], ["TEST-3500", "TEST-3510"], ["TMP/G/live_run.json S17-18"]))

J.append(j("JOURNEY-2019", "S17-19", "Switching bottom tabs repeatedly", ["FEAT-001", "FEAT-005", "FEAT-006", "FEAT-007"], "LAUNCH",
           "NOT DETERMINED (needs a device)", V("NOT APPLICABLE", "NOT APPLICABLE"),
           {"layer": "device", "location": f"{SHELL}:239-246", "what": "saveState/restoreState keeps ViewModels; later Quiet Nearby reloads use fetch=cache (QuietNearbyViewModel.kt:155). Smoothness and request counts need a device (Agent H)."},
           chain(ui=("BLOCKED", "", "no device"), viewModel=(ST, f"{QN_VM}:153-157", "")), "static only", ["n/a"],
           ["FINDING-522", "FINDING-523"], ["TEST-3516"], ["RUNTIME_TEST_RESULTS.md section 6"]))

J.append(j("JOURNEY-2020", "S17-20", "Returning after backgrounding", ["FEAT-2008", "FEAT-006", "FEAT-012"], "LAUNCH", "WORKS WITH DEFECTS",
           V("NOT APPLICABLE", "NOT APPLICABLE"),
           {"layer": "uiStateRendered", "location": f"{CROWD_MODEL}:122-140; FINDING-514",
            "what": "Crowd expiry is checked only on recomposition and no screen except map discovery refreshes on resume, so a value "
                    "can stay 'current' after it expires (FINDING-514). Device behaviour not run."},
           chain(ui=("BLOCKED", "", "no device"), uiStateRendered=(WD, "", "")), "static only", ["Process death loses drafts (FINDING-532)"],
           ["FINDING-514", "FINDING-521", "FINDING-532", "FINDING-526", "FINDING-519"], ["TEST-3516"], []))

J.append(j("JOURNEY-2021", "S17-21", "Unreliable connectivity", ["FEAT-2008"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "uiStateRendered", "location": "FINDING-2010",
            "what": "IOException -> RovaError.Offline and cached copies served as stale work (runtime on JVM); Explore without a cache hides "
                    "its entry points; crowd data is never cached, so it is unavailable offline (by design)."},
           chain(networkClient=(RTJ, f"{SAFE}:72-73", "closed port -> Failure(Offline)"),
                 repositoryCache=(ST, f"{CACHED}:193-197", "Offline, 5xx, 429 -> cached copy as stale"),
                 httpRequest=(RT, "", "API stopped -> ConnectError"),
                 uiStateRendered=(WD, "", "offline banner; Explore entry points hidden without cache")),
           "Server down -> Offline -> cached Explore/destination shown with 'as of'", ["No cache -> Offline state without content"],
           ["FINDING-2010", "FINDING-534", "FINDING-535", "FINDING-529", "FINDING-515"], ["TEST-3509", "TEST-3508", "TEST-3516"],
           ["TMP/G/kotlin_out/g_live_stack_live.json S17-21"]))

J.append(j("JOURNEY-2022", "S17-22", "Continuing after auth expires", ["FEAT-2003"], "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "routeAuth (refresh rotation)", "location": f"{B}/domains/auth/service.py:108",
            "what": "Expired access token -> one refresh -> retry works across the stack. A refresh retried after a lost response "
                    "is treated as reuse and revokes the session, signing the user out (FINDING-1019)."},
           chain(networkClient=(RTJ, f"{AUTHN}:44-131", "single-flight refresh, 1 refresh call, retry 200"),
                 httpRequest=(RT, "POST /api/v1/auth/refresh", ""),
                 routeAuth=(WD, f"{B}/core/security.py:61; {B}/core/deps.py:65", "token_expired vs session_revoked"),
                 androidDeserializationMapping=(RTJ, f"{SAFE}:120-125", "other 401 -> SessionExpired (1 revocation)"),
                 uiStateRendered=(ST, f"{SHELL}:127-133", "snackbar -> SignInRoute, back stack cleared")),
           "Expired token -> 401 token_expired -> refresh 200 -> retry 200 (Kotlin client against the real server)",
           ["Reused refresh token -> refresh_token_reused -> new token session_revoked", "After logout -> session_revoked"],
           ["FINDING-1019", "FINDING-2504"], ["TEST-3507", "TEST-3508", "TEST-3515"], ["TMP/G/kotlin_out/g_live_stack_live.json S17-22"]))

J.append(j("JOURNEY-2023", "S17-23", "Fresh unpopulated database", ["FEAT-005", "FEAT-006", "FEAT-008", "FEAT-009", "FEAT-010", "FEAT-007"],
           "LAUNCH", "WORKS WITH DEFECTS (empty experience)", V(RT, ST),
           {"layer": "content", "location": "FINDING-1518, FINDING-3000, FINDING-3001",
            "what": "Every surface answers with an explicit empty or unavailable reason; nothing is invented and nothing errors. The app is "
                    "empty, and Quiet Nearby's empty state is a dead end (FINDING-2011)."},
           chain(serviceDb=(DUD, "", "0 destinations, 0 places"), serialization=(W, "", "availability reasons present"),
                 uiStateRendered=(DUD, "", "empty states")),
           "25 requests, 0 unexpected statuses (TEST-3500)", ["n/a"],
           ["FINDING-1518", "FINDING-3000", "FINDING-3001", "FINDING-3003", "FINDING-2011", "FINDING-2010"], ["TEST-3500"], ["TMP/G/live_run.json S17-23"]))

J.append(j("JOURNEY-2024", "S17-24", "Representative populated fixtures", ["FEAT-005", "FEAT-006", "FEAT-008", "FEAT-009", "FEAT-010", "FEAT-015", "FEAT-016", "FEAT-021"],
           "LAUNCH", "WORKS WITH DEFECTS", V(RT, RTJ),
           {"layer": "content + uiStateRendered", "location": "FINDING-525, FINDING-3000",
            "what": "With the repository's demo fixture every launch surface returns content. Android draws no demo or simulated label "
                    "(FINDING-525). Production has no equivalent content yet (75 of 301 demo destinations have a credited photo)."},
           chain(serviceDb=(W, "", "303 destinations, 137 seeded with simulated crowd history (55 with a current level when queried), 52 footprints, 13 tips"),
                 androidDeserializationMapping=(RTJ, "", "TEST-3515"), uiStateRendered=(WD, "", "simulated data unlabelled")),
           "All tabs populated in demo mode", ["Offline Maps empty without --with-maps packages (FINDING-3003)"],
           ["FINDING-525", "FINDING-3000", "FINDING-3003", "FINDING-3501", "FINDING-3502"], ["TEST-3510", "TEST-3512", "TEST-3515"],
           ["TMP/G/demo_run.json"]))


def extra(jid, name, status, g, refs, tests):
    return {"journey": jid, "s17": None, "name": name, "outcome": status, "tracedByG": g, "findings": refs, "tests": tests}


EXTRA = [
    extra("JOURNEY-2025", "Sign in with Google", "WORKS WITH DEFECTS", "server runtime (synthetic JWKS)", ["FINDING-2017", "FINDING-2005"], ["TEST-3501"]),
    extra("JOURNEY-2026", "Intro and setup", "WORKS", "server PATCHes runtime; UI static (D)", ["FINDING-537"], ["TEST-3501"]),
    extra("JOURNEY-2027", "Session restore on relaunch", "NOT TRACED BY G (static in D)", "no", [], []),
    extra("JOURNEY-2028", "Sign out and switch account", "WORKS WITH DEFECTS", "server logout runtime", ["FINDING-500"], ["TEST-3507"]),
    extra("JOURNEY-2029", "Export data and delete account", "NOT TRACED BY G (Agent I scope)", "no", ["FINDING-1009", "FINDING-1509"], []),
    extra("JOURNEY-2030", "Local Awareness tip", "WORKS WITH DEFECTS", "reads runtime (empty and demo); posting not run", ["FINDING-1023", "FINDING-503"], ["TEST-3500", "TEST-3510"]),
    extra("JOURNEY-2031", "Leave, edit and delete a footprint", "WORKS WITH DEFECTS", "create runtime; edit/delete not run", ["FINDING-1001", "FINDING-1500", "FINDING-1511"], ["TEST-3506"]),
    extra("JOURNEY-2032", "Points wallet and redemption", "NOT TRACED BY G", "no", [], []),
    extra("JOURNEY-2033", "Offline region download and view", "DEPENDS ON UNAVAILABLE DATA", "regions list runtime: 0 regions without operator-built packages", ["FINDING-3003", "FINDING-506"], ["TEST-3500", "TEST-3510"]),
    extra("JOURNEY-2034", "Buy, restore, manage Plus", "DEPENDS ON UNAVAILABLE INFRASTRUCTURE", "plans runtime: purchasable=false in live", ["FINDING-507", "FINDING-2000", "FINDING-2001"], ["TEST-3500"]),
    extra("JOURNEY-2035", "Creator Programme", "BROKEN in live (terms unpublished)", "application runtime: 503 creator_terms_not_published", ["FINDING-1024", "FINDING-2003"], ["TEST-3500"]),
    extra("JOURNEY-2036", "Notifications and crowd alerts", "WORKS WITH DEFECTS", "inbox read runtime (demo)", ["FINDING-505", "FINDING-2007", "FINDING-1005"], ["TEST-3510"]),
    extra("JOURNEY-2037", "rova:// deep link", "WORKS WITH DEFECTS (static)", "no", ["FINDING-526", "FINDING-2014"], []),
    extra("JOURNEY-2038", "Theme, appearance, replay intro", "NOT TRACED BY G", "no", ["FINDING-518"], []),
    extra("JOURNEY-2039", "Support and licences", "WORKS WITH DEFECTS", "contact runtime: null addresses in live", ["FINDING-2013", "FINDING-1521"], ["TEST-3500"]),
    extra("JOURNEY-2040", "Change area and return to device location", "BROKEN", "area scope runtime", ["FINDING-2004", "FINDING-3502"], ["TEST-3513"]),
    extra("JOURNEY-2041", "Opt in to venue crowd contribution", "DEPENDS ON UNAVAILABLE INFRASTRUCTURE", "PUT location-authorization runtime: 503 without a disclosure version", ["FINDING-1018", "FINDING-537"], ["TEST-3500"]),
    extra("JOURNEY-2042", "Navigate to a destination", "WORKS (static)", "no", [], []),
    extra("JOURNEY-2043", "View destination on the crowd map", "DEPENDS ON UNAVAILABLE INFRASTRUCTURE (map style URL)", "viewport list runtime", ["FINDING-534"], ["TEST-3500"]),
    extra("JOURNEY-2044", "Enter a referral code", "BROKEN", "backend accepts code (201, demo)", ["FINDING-2002"], ["TEST-3510"]),
    extra("JOURNEY-2045", "Report community content", "BROKEN for footprints", "footprint flag endpoint runtime 204; no Android control", ["FINDING-539", "FINDING-2006"], ["TEST-3506"]),
]


def main() -> None:
    outcomes = Counter(x["outcome"].split(" (")[0] for x in J)
    ver = Counter(x["verification"]["overall"] for x in J)
    doc = {
        "agent": "G", "snapshotSha": SHA,
        "legend": {
            "layers": LAYERS,
            "layerStatus": [W, WD, ST_, INC, INCOR, DUD, DUI, MOCK, SIL, NP, "NOT APPLICABLE", RT, RTJ, ST, "BLOCKED"],
            "verificationOverall": {
                "PARTIAL RUNTIME: SERVER + ANDROID NETWORK/MAPPING": "Real HTTP against the audited server (journey sequence, "
                "not a single endpoint) and the production Android network stack and mappers on a JVM against that server. "
                "Compose, ViewModels, Room and the device were not run.",
                "PARTIAL RUNTIME: SERVER ONLY": "Real HTTP journey sequence against the server; Android side read in source only.",
                "STATIC ONLY": "Source reading only; device steps BLOCKED.",
                "ABSENCE CONFIRMED AT RUNTIME (404)": "Feature not present: no screen in source and the server has no route.",
            },
            "note": "No journey is runtime verified end to end: there is no Android SDK, emulator or device (TEST-3516 BLOCKED).",
        },
        "counts": {"s17Journeys": len(J), "byOutcome": dict(outcomes), "byVerification": dict(ver),
                   "fullyRuntimeVerifiedEndToEnd": 0, "additionalJourneys": len(EXTRA)},
        "journeys": J,
        "additionalJourneys": EXTRA,
    }
    OUT.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(doc["counts"], indent=1))


if __name__ == "__main__":
    main()
