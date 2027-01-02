"""Agent G: writes INTEGRATION_FINDINGS.json, CROWD_FINDINGS.json, TMP/tests/G.json and TMP/G/NEW_IDS.json.

Run with the system python3 from anywhere. Every value here was taken from TMP/G/live_run.json, TMP/G/demo_run.json,
TMP/G/kotlin_out/*.json or from source lines read at snapshot 21b66d1.
"""

from __future__ import annotations

import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration"
TMP = WT / ".agents/tasks/rova-full-stack-audit"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
H = "bash .agents/tasks/rova-full-stack-audit/tools/audit_run.sh G -- bash -c"
ENV = ("Kiro cloud sandbox; Python 3.12.13; PostgreSQL 16.10 + PostGIS 3.4 (conda-forge) in /tmp; disposable rova_audit_g on "
       "127.0.0.1:55436 created by the harness and dropped at the end of the run; audited FastAPI app served by uvicorn 0.58.0 "
       "on 127.0.0.1:18436; BestTime disabled (empty keys, dead base URL), no FCM/Play/S3/Redis; Google sign-in verified "
       "against a per-run synthetic JWKS through the backend's own set_jwks test hook; Kotlin harness on Corretto 21 + "
       "Gradle 9.6.0 + Kotlin 2.4.21 compiling android/core/{model,common,network} without the Android SDK")


def rev(reason: str) -> list:
    return [{"round": 0, "by": "G", "change": "created", "reason": reason}]


def finding(**kw) -> dict:
    base = {
        "affectedJourney": [], "layer": [], "paths": [], "lineNumbers": [], "symbol": [], "dependencies": [],
        "alternativeResolution": "NONE", "regressionTests": [], "acceptanceCriteria": [],
        "dataIntegrityImpact": "NONE", "performanceImpact": "NONE", "infraCostImpact": "NONE",
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    }
    base.update(kw)
    order = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence", "verificationStatus",
             "paths", "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour", "rootCause", "userImpact",
             "technicalImpact", "dataIntegrityImpact", "performanceImpact", "infraCostImpact", "dependencies",
             "recommendedResolution", "alternativeResolution", "recommendedOwner", "regressionTests", "acceptanceCriteria",
             "complexity", "blocksSeeding", "blocksIntegration", "blocksLaunch", "tags", "revisionHistory"]
    return {k: base[k] for k in order}


def L(path: str, start: int, end: int) -> dict:
    return {"path": path, "start": start, "end": end}


QN_SCREEN = "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt"
QN_VM = "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt"
CROWD_MAP = "android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt"
CROWD_MODEL = "android/core/model/src/main/kotlin/com/rova/core/model/Crowd.kt"
CROWD_REPO = "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt"
COMMON_MAP = "android/core/network/src/main/kotlin/com/rova/core/network/mapper/CommonMappers.kt"
QUIET_PY = "backend/app/domains/crowds/quiet.py"
CROWD_ROUTER = "backend/app/domains/crowds/router.py"
DISC_ROUTER = "backend/app/domains/discovery/router.py"
DISC_SERVICE = "backend/app/domains/discovery/service.py"
LA_PY = "backend/app/domains/discovery/local_awareness.py"
ENG_ROUTER = "backend/app/domains/engagement/router.py"
QN_STRINGS = "android/feature/quietnearby/src/main/res/values/strings.xml"
ONB_STRINGS = "android/feature/onboarding/src/main/res/values/strings.xml"

F3500 = finding(
    id="FINDING-3500",
    title="Quiet Nearby shows each alternative's distance from the hero place as if it were the user's distance",
    affectedFeature=["FEAT-006"],
    affectedJourney=["S17-06", "S17-10", "JOURNEY-2006", "JOURNEY-2010"],
    layer=["android-ui", "android-logic", "contract", "backend-api"],
    severity="P2",
    confidence="CONFIRMED",
    verificationStatus="RUNTIME VERIFIED",
    paths=[QN_SCREEN, CROWD_MAP, CROWD_MODEL, CROWD_REPO, QUIET_PY, CROWD_ROUTER, QN_STRINGS],
    lineNumbers=[L(QN_SCREEN, 518, 520), L(CROWD_MAP, 159, 190), L(CROWD_MODEL, 174, 177), L(CROWD_REPO, 91, 103),
                 L(QUIET_PY, 53, 57), L(QUIET_PY, 150, 160), L(CROWD_ROUTER, 452, 467), L(QN_STRINGS, 31, 32),
                 L(QN_VM, 66, 69)],
    symbol=["AlternativeCard", "QuietAlternativeDto.toDomainOrNull", "AlternativeItem.distanceMeters",
            "NetworkCrowdRepository.quietNearby", "quiet.rank", "quiet_nearby"],
    expectedBehaviour="A distance on an alternative card either is the distance from the user, or says what it is measured "
                      "from ('2.3 km from Agonda Beach'). The model comment on AlternativeItem.distanceMeters says 'from the "
                      "user's permitted location, when the request carried one'.",
    observedBehaviour="When Quiet Nearby has a hero, Android requests GET /quiet-nearby?destination_id=<hero>&fetch=... with no "
                      "lat/lon (CrowdRepositories.kt:91-103). The server then uses the hero's point as the search origin, so "
                      "distance_m equals distance_from_origin_m for every alternative. TEST-3502 (synthetic live fixtures): "
                      "10 of 10 alternatives had distance_m == distance_from_origin_m. TEST-3512 (55 demo origins, 542 "
                      "alternatives): 0 exceptions. The Android mapper copies distance_m into DestinationSummary.distanceMeters "
                      "(CrowdMappers.kt:181; TEST-3508/3515 decoded the same values on the JVM client stack), and AlternativeCard "
                      "prints distanceMeters as a bare '%1$s km' before it ever reaches the existing 'km from <hero>' string "
                      "(QuietNearbyScreen.kt:518-520). Demo run (TEST-3510, simulated Palolem fix 15.009,74.023; hero Agonda Beach "
                      "5.6 km away): Cola Beach shown '2.3 km' is 7.9 km from the user; Honeymoon Beach '2.7 km' is 3.2 km; Firefly "
                      "beach '3.6 km' is 2.0 km. The hero line on the same screen shows the user's distance (5.6 km), so two "
                      "different references appear with the same unlabelled format.",
    rootCause="The contract field distance_m means 'distance from the request origin'. The Android client sends the hero as "
              "the origin but treats distance_m as the distance from the user, and the 'from <reference>' path only runs when "
              "distance_m is null, which never happens for this request.",
    userImpact="Quieter alternatives can look closer (or further) than they are. A user deciding whether to switch places "
               "on the strength of '2.3 km' may face a trip three times longer.",
    technicalImpact="Contract field semantics differ between server and client; the qn_distance_from string is dead for the "
                    "hero path.",
    dependencies=["TEST-3502", "TEST-3508", "TEST-3510", "TEST-3512", "TEST-3515", "FINDING-1029"],
    recommendedResolution="Android only, no contract change: when the request used destination_id, render "
                          "distance_from_origin_m with the existing qn_distance_from string ('2.3 km from Agonda Beach') and do "
                          "not map distance_m to distanceMeters; keep 'X km' for point (lat/lon) requests.",
    alternativeResolution="Additive contract change: let GET /quiet-nearby accept the rounded user lat/lon together with "
                          "destination_id and return distance_m from the user and distance_from_origin_m from the hero.",
    recommendedOwner="android",
    regressionTests=["Unit test on QuietAlternative.toItem / AlternativeCard text for a destination_id response: label says "
                     "'from <hero>'", "Contract test: destination_id request returns distance_m == distance_from_origin_m "
                     "(documents the meaning)"],
    acceptanceCriteria=["No alternative card shows a bare distance that is not measured from the user",
                        "Demo run: Cola Beach card reads '2.3 km from Agonda Beach' (or 7.9 km if the user point is sent)"],
    complexity="S",
    tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    revisionHistory=rev("Phase 3 end-to-end trace of S17-06/S17-10 (runtime)"),
)

F3501 = finding(
    id="FINDING-3501",
    title="Duplicate destination records are offered as separate quieter alternatives, sometimes twice in the three cards shown",
    affectedFeature=["FEAT-006", "FEAT-012"],
    affectedJourney=["S17-06", "S17-10", "S17-24"],
    layer=["backend-service", "database", "content"],
    severity="P2",
    confidence="CONFIRMED",
    verificationStatus="RUNTIME VERIFIED",
    paths=[QUIET_PY, DISC_SERVICE, QN_VM],
    lineNumbers=[L(QUIET_PY, 53, 63), L(QUIET_PY, 66, 168), L(DISC_SERVICE, 416, 444), L(QN_VM, 431, 434)],
    symbol=["quiet.candidates", "quiet.rank", "discovery.nearby", "buildContent"],
    expectedBehaviour="One real place appears once in a list of quieter alternatives (spec section 20: 'duplicate places "
                      "appear as separate alternatives?').",
    observedBehaviour="quiet.rank ranks every active destination row inside the radius; nothing merges rows that describe the "
                      "same place. Demo fixture sweep (TEST-3512, the repository's committed Goa open-data snapshot, 55 origins "
                      "with a current level): 23 responses contained two alternatives with the same normalised name; in 2 of "
                      "them both copies were in the top three that Android shows (QuietNearbyViewModel.kt:431-434 takes the first "
                      "3), for example two 'Aguada Beach' rows 136 m apart for origin Candolim Beach. Synthetic live fixture "
                      "(TEST-3502): two 'Twin Beach' rows 25 m apart were returned as alternatives 2 and 3, both "
                      "'verified_quieter'. The same pairs also appear in Explore 'discover' (Colva Beach x2, Varca Beach x2 in "
                      "TEST-3510) but that section is not rendered on Android (FINDING-510).",
    rootCause="Catalogue duplicates (same place imported twice, see FINDING-1507 and Agent C's 4 same-name pairs within 500 m "
              "in the demo seed) combined with no de-duplication in the Quiet Nearby candidate set.",
    userImpact="Two of the three suggested 'quieter' places can be the same beach, so the user gets fewer real options and "
               "the feature looks careless.",
    technicalImpact="Crowd evidence and saves split across duplicate rows; each copy can carry a different crowd level.",
    dataIntegrityImpact="Duplicate destination rows split wishlist saves, footprints and crowd history for one real place.",
    dependencies=["TEST-3502", "TEST-3512", "FINDING-1507", "FINDING-3000"],
    recommendedResolution="Fix at the source during catalogue preparation (merge duplicates before seeding, Workflow 2 B0-2); "
                          "then add a defensive rule in quiet.rank that skips a candidate whose normalised name matches an "
                          "already ranked candidate within about 300 m.",
    alternativeResolution="Android-side de-duplication of the three shown cards by name and distance (hides the symptom only).",
    recommendedOwner="backend",
    regressionTests=["quiet.rank unit test with two same-name rows 50 m apart returns one",
                     "Catalogue validation: no two active destinations share a normalised name within 300 m"],
    acceptanceCriteria=["TEST-3512 sweep on the restored catalogue reports 0 same-name pairs in one response"],
    complexity="M",
    blocksSeeding=False,
    tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    revisionHistory=rev("Phase 3 crowd invariant sweep (runtime)"),
)

F3502 = finding(
    id="FINDING-3502",
    title="A chosen area is searched as a circle around its reference point, not as the area: 'South Goa' returns North Goa places and none of its southern beaches",
    affectedFeature=["FEAT-2001", "FEAT-005", "FEAT-006", "FEAT-010", "FEAT-009"],
    affectedJourney=["S17-02", "S17-12", "JOURNEY-2002", "JOURNEY-2012", "JOURNEY-2040"],
    layer=["backend-api", "backend-service", "contract", "android-logic"],
    severity="P2",
    confidence="CONFIRMED",
    verificationStatus="RUNTIME VERIFIED",
    paths=[DISC_ROUTER, DISC_SERVICE, ENG_ROUTER, LA_PY, COMMON_MAP, CROWD_REPO],
    lineNumbers=[L(DISC_ROUTER, 57, 66), L(DISC_ROUTER, 77, 110), L(DISC_SERVICE, 472, 478), L(ENG_ROUTER, 393, 397),
                 L(LA_PY, 160, 173), L(COMMON_MAP, 195, 206), L(CROWD_REPO, 91, 103)],
    symbol=["_resolve_origin", "explore", "place_center", "community_footprints", "get_local_awareness",
            "AreaQuery.withPlace", "AreaQuery.pointOnly"],
    expectedBehaviour="After a user without location permission picks an area, every tab shows places inside that area.",
    observedBehaviour="GET /explore?place_id= resolves the place to its point (service.place_center) and applies the default "
                      "25 km radius (router.py:57-66, 110). TEST-3510 (demo fixture), area 'South Goa' picked through "
                      "GET /search?type=place exactly as the area picker does: origin 15.338,73.993; 20 'discover' items of "
                      "which 2 are tagged place 'North Goa' (CKF Beach, Agassaim Beach); 'nearby_favourites' empty "
                      "(insufficient_community_signal) although 6 favourites exist around Palolem, Agonda and Cola in South "
                      "Goa, about 35 km from that point. GET /footprints/community?place_id= uses the same point and radius "
                      "(engagement/router.py:393-397), GET /local-awareness?place_id= filters by the place boundary "
                      "(local_awareness.py:168-170), and Android's Quiet Nearby, when it has no hero, sends the area's point as "
                      "lat/lon with the server default 15 km (CommonMappers.kt:202-206). The same area therefore has three different scopes.",
    rootCause="Place selection is implemented as 'point plus radius' in explore and community footprints even though places "
              "carry boundaries and Local Awareness already uses them.",
    userImpact="Users who deny location depend entirely on a chosen area. For a district they see places from a neighbouring "
               "district, miss the best-known places in the one they chose, and get no hero card in Quiet Nearby.",
    technicalImpact="Inconsistent geographic scoping across endpoints; results depend on where the place's reference point "
                    "happens to sit.",
    dependencies=["TEST-3510", "TEST-3513", "FINDING-2004", "FINDING-500", "FINDING-3002"],
    recommendedResolution="Backend: when place_id has a boundary, filter explore and community footprints with ST_Covers on "
                          "the boundary (as Local Awareness does) and order by distance from the point; keep the radius "
                          "fallback for places without a boundary. Add an optional place_id to GET /quiet-nearby (additive) so "
                          "Android can send the area instead of its point.",
    alternativeResolution="Derive the radius from the boundary's extent (keeps the circle, still crosses borders).",
    recommendedOwner="backend",
    regressionTests=["explore?place_id=<district with boundary> returns only destinations inside the boundary",
                     "Same place_id gives the same destination set in explore, community footprints and quiet-nearby"],
    acceptanceCriteria=["Demo: 'South Goa' explore lists no North Goa destination and includes Palolem/Agonda/Cola"],
    complexity="M",
    tags={"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    revisionHistory=rev("Phase 3 trace of S17-02 / S17-12 (runtime)"),
)

F3503 = finding(
    id="FINDING-3503",
    title="Onboarding and Quiet Nearby promise live, real-time crowd insight that a default live deployment cannot supply",
    affectedFeature=["FEAT-002", "FEAT-006"],
    affectedJourney=["S17-01", "S17-06", "S17-07", "S17-23"],
    layer=["android-ui", "content"],
    severity="P3",
    confidence="HIGH CONFIDENCE",
    verificationStatus="RUNTIME VERIFIED",
    paths=[ONB_STRINGS, QN_STRINGS],
    lineNumbers=[L(ONB_STRINGS, 6, 6), L(QN_STRINGS, 6, 6)],
    symbol=["intro_1_body", "qn_subtitle"],
    expectedBehaviour="Launch copy matches what the configured crowd sources can deliver.",
    observedBehaviour="Copy: 'Find quieter places with live crowd insights.' (owner-approved onboarding) and 'Popular places "
                      "around you with real-time crowd insight.' (Quiet Nearby subtitle). With the documented live defaults "
                      "(no BestTime keys, no authorized source, contributor pipeline off) every crowd read in TEST-3500 and the "
                      "fixture runs without crowd rows returned status 'unavailable', and Quiet Nearby could only return "
                      "'unverified' or 'no_candidates'. The data itself is labelled honestly ('Crowd data unavailable', "
                      "'Nearby alternative - crowd information unavailable'); only the promise is unmet.",
    rootCause="Copy written for the full crowd pipeline; the launch crowd source is an open product decision (FINDING-1002).",
    userImpact="First-session expectation of live crowd data is not met; trust in the core proposition suffers.",
    technicalImpact="NONE",
    dependencies=["FINDING-1002", "TEST-3500", "TEST-3503"],
    recommendedResolution="Product owner decides the launch crowd source (FINDING-1002) and then either keeps the copy or "
                          "softens it until a source is live.",
    recommendedOwner="product-owner",
    regressionTests=["Copy review checklist item before release"],
    acceptanceCriteria=["Crowd claims in onboarding and Quiet Nearby match the enabled crowd source"],
    complexity="S",
    tags={"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    revisionHistory=rev("Answers Agent D's crowd question in TMP/crowd/D.md"),
)

INTEGRATION_REFERENCED = {
    "note": "Findings from other agents that the end-to-end traces reproduced or depend on. They are referenced, not "
            "duplicated. The journey where each one breaks the chain is in END_TO_END_JOURNEYS.md and "
            "INTEGRATION_TRACE_MATRIX.json.",
    "reproducedAtRuntimeByG": {
        "FINDING-1000": "TEST-3511: newcomer with 101 saves; GET /wishlist?limit=100 page 1 = 100 items, page 2 = HTTP 500. "
                        "OfflineFirstWishlistRepository.fetchAll (lines 210-228) returns the failure, so pullChanges applies "
                        "nothing: a full sync on a new device installs none of the user's saves.",
        "FINDING-1004": "TEST-3502: Est Beach (rova_contributor_sample, low) returned as verified_quieter against Obs Beach "
                        "(authorized_source, moderate).",
        "FINDING-1012": "TEST-3514: 'beach' search, 4 of 20 page-2 results repeat page 1 (demo fixture).",
        "FINDING-1019": "TEST-3507: reusing a spent refresh token returns refresh_token_reused and the new access token then "
                        "returns session_revoked.",
        "FINDING-2500": "TEST-3502/3510: alternatives carry no photo attribution; one Quiet Nearby load made 9 requests "
                        "(synthetic) and 11 requests (demo).",
        "FINDING-1006": "TEST-3502: OSM-style hours stored with hours_verified_at produce 'Open now (verified hours)'.",
        "FINDING-1015": "TEST-3500: GET /api/v1/users/{id} and /api/v1/posts return 404; PATCH /me has no photo or bio.",
        "FINDING-1025": "TEST-3500: GET /api/v1/local-experiences returns 404.",
        "FINDING-1024": "TEST-3510: a non-creator has no referral code; the backend accepts a creator code from a newcomer (201) "
                        "but Android has no screen to enter it (FINDING-2002).",
        "FINDING-516": "TEST-3504: GET /wishlist items carry a crowd object (2 of 2) that Android discards.",
    },
}


def write_findings() -> None:
    integ = {"agent": "G", "snapshotSha": SHA, "findings": [F3502],
             "crowdFindingsIn": "docs/audit/full-stack-integration/10-crowd-intelligence/CROWD_FINDINGS.json "
                                "(FINDING-3500, FINDING-3501, FINDING-3503)",
             "referencedFindings": INTEGRATION_REFERENCED}
    crowd = {"agent": "G", "snapshotSha": SHA, "findings": [F3500, F3501, F3503],
             "referencedCrowdFindings": {
                 "note": "Crowd findings owned by other agents. G's reports cite them; they are not re-filed here.",
                 "byAgent": {
                     "A": ["FINDING-511", "FINDING-513", "FINDING-514", "FINDING-516", "FINDING-524", "FINDING-525",
                           "FINDING-537"],
                     "B": ["FINDING-1002", "FINDING-1003", "FINDING-1004", "FINDING-1005", "FINDING-1006", "FINDING-1010",
                           "FINDING-1022"],
                     "C": ["FINDING-1506", "FINDING-1512", "FINDING-1513"],
                     "D": ["FINDING-2001", "FINDING-2007"],
                     "E": ["FINDING-2500", "FINDING-2501", "FINDING-2503"],
                     "F": ["FINDING-3001"]},
                 "creditToE": "Contract-level crowd evidence (TEST-2502, TEST-2503, TEST-2507; CONTRACT-2700, 2701, 2705) "
                              "comes from Agent E's TMP/crowd/E_CROWD_CONTRACT_NOTES.md."}}
    for path, doc in ((AUD / "07-integration/INTEGRATION_FINDINGS.json", integ),
                      (AUD / "10-crowd-intelligence/CROWD_FINDINGS.json", crowd)):
        path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n")


def test(tid, purpose, command, deps, data, expected, actual, status, evidence) -> dict:
    return {"testId": tid, "purpose": purpose, "command": command, "environment": ENV, "dependencies": deps,
            "testDataSource": data, "expected": expected, "actual": actual, "status": status, "evidence": evidence}


LIVE_CMD = f"{H} 'python $AUDIT_TMP/harness/G/run_live.py'"
DEMO_CMD = f"{H} 'python $AUDIT_TMP/harness/G/run_demo.py'"
LIVE_DATA = "Phase L0: freshly migrated empty database. Phase L1: synthetic TEST-prefixed fixtures from backend/tests/factories.py " \
            "(1 place, 15 destinations named 'TEST AuditG ...'), synthetic crowd_conditions rows and synthetic BestTime cache rows " \
            "inserted by TMP/harness/G/run_live.py; 6 synthetic Google identities 'audit-g-*' signed with a per-run key"
DEMO_DATA = "Repository demo fixture: python -m app.demo.seed --reset --allow-any-db (committed Goa open-data snapshot, " \
            "simulated users, crowds with basis=simulated, tips, footprints, notifications, referrals) loaded into rova_audit_g only; " \
            "seed summary: 303 destinations, 76 photos, 10 hidden gems, 137 simulated-crowd destinations, 52 footprints, 13 tips"

TESTS = [
    test("TEST-3500", "S17-23 fresh unpopulated database and S17-01/S17-02 first launch, server side over real HTTP "
         "(live mode): sign-in, setup PATCHes, every discovery and account read the app makes on first open",
         LIVE_CMD, ["tools/audit_run.sh", "harness/G/g_lib.py", "harness/G/serve.py"], LIVE_DATA + " (phase L0 only)",
         "No 5xx; every discovery surface returns an explicit empty or unavailable state, never invented content",
         "25 L0 requests (S17-01: 5, S17-02: 2, S17-23: 18), 0 unexpected statuses. explore: nearby_favourites unavailable/insufficient_community_signal, discover "
         "unavailable/no_destinations_in_area; quiet-nearby no_candidates; search, local-awareness, community footprints, map "
         "regions empty; free hidden gems 403 plus_required; explore without location -> location_not_provided; quiet-nearby "
         "without origin -> 422 location_required; PUT location-authorization -> 503 location_disclosure_not_configured; "
         "support contact 200 with null e-mail addresses; plans 200 with purchasable=false; creator application 503 "
         "creator_terms_not_published. Later in the same run: /users/{id}, /posts, /local-experiences -> 404",
         "PASS", "TMP/G/live_run.json (journeys S17-01, S17-02, S17-23, S17-05, S17-15)"),
    test("TEST-3501", "S17-01 sign-in and setup chain: Google ID token -> session -> PATCH /me name -> PATCH preferences",
         LIVE_CMD, ["TEST-3500"], LIVE_DATA, "200 with is_new_user=true, then profile and theme persist",
         "POST /auth/google 200 (is_new_user=true, display_name null), PATCH /me 200, PATCH /me/preferences 200",
         "PASS", "TMP/G/live_run.json journey S17-01"),
    test("TEST-3502", "S17-06/S17-10 Quiet Nearby, the exact Android request sequence (explore -> hero -> quiet-nearby by "
         "destination_id fetch=demand -> destination detail per uncredited alternative -> carousel page fetch=cache) on synthetic "
         "crowd states, with section 20 invariants",
         LIVE_CMD, ["TEST-3500"], LIVE_DATA,
         "Closed and out-of-radius places excluded; provider-live never 'quieter than'; no duplicate place; only comparable "
         "evidence called verified_quieter; distances measured from the user",
         "Held: provider-closed, 'verified'-hours-closed and 17 km-away places excluded; BestTime live only verified_low; "
         "unknown and expired never low. Failed: 'Twin Beach' returned twice (25 m apart, alternatives 2 and 3); Est Beach "
         "(contributor sample) verified_quieter against an authorized-source origin (FINDING-1004); 10/10 alternatives had "
         "distance_m == distance_from_origin_m (distance from the hero, FINDING-3500). Also observed: a destination with hours "
         "but no timezone is offered while its hours say closed (open_now null); a hidden gem is offered to a free user. "
         "Sequence = 9 requests",
         "FAIL", "TMP/G/live_run.json journeys S17-06, S17-10; result.phases.L1.quiet"),
    test("TEST-3503", "S17-07/08/09 destination detail with live (synthetic BestTime cache), observed, estimated, typical-only, "
         "expired, provider-closed and no-data crowd, plus Crowd insights fetch=demand with the provider disabled",
         LIVE_CMD, ["TEST-3500"], LIVE_DATA,
         "Each state keeps status/basis/source; nothing unknown or expired is low; demand with provider disabled spends nothing",
         "btlive estimated/low/provider_live/besttime confidence null; obs observed/moderate/authorized_source; est "
         "estimated/low/rova_contributor_sample; stale unavailable/stale; typ unavailable/no_recent_data + typical; btclosed "
         "unavailable/closed; none unavailable/no_recent_data; demand on 'none' -> unavailable/provider_disabled; predictions "
         "403 plus_required for a free user",
         "PASS", "TMP/G/live_run.json result.phases.L1.detail, .insights"),
    test("TEST-3504", "S17-13 save and reopen with an API restart between write and read; delta sync and tombstone",
         LIVE_CMD, ["TEST-3500"], LIVE_DATA,
         "Saved place persists across restart; detail shows in_wishlist; delete produces a tombstone in the delta",
         "PUT 200 (twice, idempotent), detail in_wishlist=true, after restart GET /wishlist?since= contains the save, DELETE 204, "
         "delta returns saved=false; wishlist items carry crowd objects (2 of 2) that Android discards (FINDING-516)",
         "PASS", "TMP/G/live_run.json journey S17-13"),
    test("TEST-3505", "S17-17 edit profile persisted across API restart (live and demo)", f"{LIVE_CMD}; {DEMO_CMD}",
         ["TEST-3500", "TEST-3510"], f"{LIVE_DATA}; {DEMO_DATA}", "Name persists; empty name refused; no photo/bio fields",
         "live: PATCH 200, empty name 422 string_too_short, after restart GET /me shows the new name; PATCH with avatar_url/bio "
         "accepted without effect (fields do not exist); demo: newcomer rename persisted after restart",
         "PASS", "TMP/G/live_run.json and demo_run.json journey S17-17"),
    test("TEST-3506", "S17-14 Community Footprints: consent (Android placeholder policy version), create a verified shared "
         "footprint, read it as another user, react, restart, read again",
         LIVE_CMD, ["TEST-3500"], LIVE_DATA,
         "Footprint verified and visible anonymously; one reaction counted once and persisted",
         "consent 200 with policy_version 'pending-b13' (FINDING-503); POST /footprints 201 location_verified=true "
         "visibility=community; visible to user 2 without author fields; reaction PUT twice -> count 1 after restart; listed "
         "in My footprints; POST flags 204 (server accepts reports; no Android UI, FINDING-539)",
         "PASS", "TMP/G/live_run.json journey S17-14"),
    test("TEST-3507", "S17-22 continuing after auth expires, server side: expired access token, refresh, retry, refresh "
         "reuse, logout", LIVE_CMD, ["TEST-3500"], LIVE_DATA,
         "token_expired -> refresh -> retry 200; logout revokes the session",
         "GET /me with expired token 401 token_expired; refresh 200; retry 200; reusing the spent refresh token 401 "
         "refresh_token_reused and the new access token then 401 session_revoked (FINDING-1019); after logout refresh and "
         "access both 401 session_revoked",
         "PASS", "TMP/G/live_run.json journey S17-22"),
    test("TEST-3508", "Production Android client stack (RovaHttpClients, AuthInterceptor + TokenRefreshAuthenticator, Retrofit "
         "services, RovaJson, safeApiCall, domain mappers, displayState) against the live-mode server over real HTTP",
         f"{LIVE_CMD}  (run_live.py calls harness/G/run_kotlin.sh: gradlew test, filter com.rova.audit.g.*)",
         ["TEST-3502", "harness/G/kotlin"], LIVE_DATA,
         "Expired token refreshed exactly once and retried; responses decode and map; offline maps to RovaError.Offline",
         "JUnit 1 test, 0 failures. getMe with expired token: Success, refreshCalls=1, revocations=0; follow-up call no new "
         "refresh. explore: NEARBY_FAVOURITES 2, DISCOVER 13. quiet-nearby: AVAILABLE, 10 alternatives, domain distanceMeters "
         "== distanceFromOriginMeters for all; displayState Rova/Live/Unavailable as expected; detail: btlive Live(LOW), typ "
         "Typical(MODERATE), btclosed Closed, stale/none Unavailable, notz hours verified but openNow null. search 8 raw/8 mapped; "
         "wishlist page decoded; community 1 item; closed port -> Failure(Offline); no base URL -> NotConfigured(api); invalid "
         "token -> SessionExpired with 1 revocation",
         "PASS", "TMP/G/kotlin_out/g_live_stack_live.json; TMP/G/kotlin_out/junit_live/; TMP/G/kotlin_gradle_live.log"),
    test("TEST-3509", "S17-21 API unreachable: plain HTTP client and Android client stack", LIVE_CMD, ["TEST-3508"],
         LIVE_DATA, "Transport error, mapped by Android to RovaError.Offline (which CachedReads may serve from cache)",
         "Python client after the API stopped: ConnectError (no status). Kotlin: Failure(Offline)",
         "PASS", "TMP/G/live_run.json journey S17-21; TMP/G/kotlin_out/g_live_stack_live.json"),
    test("TEST-3510", "S17-24 representative populated fixture and S17-03/04/06/07/08/09/12/16/18 over real HTTP in demo mode",
         DEMO_CMD, ["tools/audit_run.sh", "harness/G/run_demo.py"], DEMO_DATA,
         "Populated responses for every launch surface; honest labels; no 5xx outside known defects",
         "214 requests; statuses 200 x211, 201 x1, 403 x1 (free hidden gems), 500 x1 (wishlist page 2, TEST-3511). Explore at the "
         "simulated Palolem fix: nearby_favourites 6 (all with photo, all estimated/simulated), discover 20 (1 with photo; 11 "
         "unavailable crowd). Plus hidden gems 5. Quiet Nearby: hero Agonda Beach (5.6 km), 3 verified_quieter alternatives, "
         "11 requests for one load. Catalogue via viewport paging 301 active destinations, 75 with a credited photo. Area "
         "'South Goa': 20 discover incl. 2 North Goa, 0 favourites. Creator code applied by a newcomer -> 201. Map regions 0 "
         "(seed run without --with-maps). /explore has no Cache-Control or ETag; body freshness max_age 300 s",
         "PASS", "TMP/G/demo_run.json result.journeys"),
    test("TEST-3511", "S17-13 at scale: a user with 101 saved places, full sync paged exactly as "
         "OfflineFirstWishlistRepository.fetchAll does (limit=100, follow next_cursor)", DEMO_CMD, ["TEST-3510"], DEMO_DATA,
         "All 101 saves retrievable", "page 1: 100 items with next_cursor; page 2: HTTP 500 (FINDING-1000). After restart page 1 "
         "still 100", "FAIL", "TMP/G/demo_run.json journey S17-13"),
    test("TEST-3512", "Section 20 crowd invariant sweep: every demo destination with a current crowd level used as Quiet Nearby "
         "origin with Android's request shape (destination_id, fetch=cache, default limit 10)", DEMO_CMD, ["TEST-3510"],
         DEMO_DATA,
         "verified_quieter always lower than the origin; no closed, unverified-but-'less crowded', out-of-radius or duplicate "
         "alternatives",
         "55 origins, 542 alternatives, 34 verified_quieter (all strictly lower than the origin, same basis 'simulated'). "
         "Held: 0 closed, 0 unverified with less_crowded, 0 verified without current crowd, 0 beyond 15 km. "
         "Failed: 23 responses with a same-name pair; 2 with both copies in the 3 cards Android shows (FINDING-3501). "
         "distance_m == distance_from_origin_m in all 542 (FINDING-3500). Also: 10 alternatives were hidden gems offered to a "
         "free user (Hidden Gems note). Availability: 51 unverified_only, 4 available. Catalogue crowd distribution: 246 "
         "unavailable, 51 low, 2 moderate, 2 high (all basis simulated)",
         "FAIL", "TMP/G/demo_run.json result.journeys.sweep"),
    test("TEST-3513", "S17-12 change location to a chosen area (place_id) and compare scopes across endpoints", DEMO_CMD,
         ["TEST-3510"], DEMO_DATA, "Results inside the chosen area on every endpoint",
         "explore?place_id=<South Goa>: origin = place point 15.338,73.993; 2 of 20 discover items tagged North Goa; favourites "
         "0; local-awareness for the same place_id returned 2 tips filtered by boundary (Margao)",
         "FAIL", "TMP/G/demo_run.json journey S17-12 (FINDING-3502)"),
    test("TEST-3514", "S17-11 search journey with load-more, demo fixture", DEMO_CMD, ["TEST-3510"], DEMO_DATA,
         "Page 2 continues page 1", "q=beach: page 1 20, page 2 20, 4 repeated (FINDING-1012); 1 hidden gem in a free user's "
         "page 1; live: 81-character query 422 while Android allows 100 (FINDING-528)", "FAIL",
         "TMP/G/demo_run.json and live_run.json journey S17-11"),
    test("TEST-3515", "Production Android client stack against the demo-mode server (same test as TEST-3508)",
         f"{DEMO_CMD}  (run_demo.py calls harness/G/run_kotlin.sh with AUDIT_G_LABEL=demo)", ["TEST-3510"], DEMO_DATA,
         "Same as TEST-3508", "JUnit 1 test, 0 failures. Expired token refreshed once; explore NEARBY_FAVOURITES 6 / DISCOVER 20; "
         "quiet-nearby AVAILABLE with VERIFIED_QUIETER alternatives whose domain distanceMeters are measured from the hero; "
         "hero detail Rova(MODERATE) basis SIMULATED (no simulated label is rendered, FINDING-525); wishlist 6 changes; "
         "community 8; Offline and NotConfigured mapping as in TEST-3508. The search sub-call returned 0 items because the "
         "demo session reused the live query 'AuditG' (not a defect)",
         "PASS", "TMP/G/kotlin_out/g_live_stack_demo.json; TMP/G/kotlin_out/junit_demo/; TMP/G/kotlin_gradle_demo.log"),
    test("TEST-3516", "Device-level journey steps: Compose rendering, navigation, bottom-tab switching (S17-19), backgrounding "
         "and resume (S17-20), Room cache behaviour, offline banner (S17-21), process recreation",
         "not run: no Android SDK, adb, emulator or /dev/kvm (ENVIRONMENT_CAPABILITIES.md section 1)", ["TEST-500", "TEST-503"],
         "n/a", "Device or emulator evidence for the UI layers of all 24 journeys", "Not executed", "BLOCKED",
         "ENVIRONMENT_CAPABILITIES.md; handoff steps in 07-integration/RUNTIME_TEST_RESULTS.md section 6"),
]


def write_tests() -> None:
    (TMP / "tests/G.json").write_text(json.dumps({"agent": "G", "snapshotSha": SHA, "tests": TESTS}, indent=1,
                                                 ensure_ascii=False) + "\n")


def write_ids() -> None:
    issued = [{"id": f["id"], "type": "FINDING", "name": f["title"],
               "sourcePath": "docs/audit/full-stack-integration/" + ("07-integration/INTEGRATION_FINDINGS.json"
                                                                     if not f["tags"]["crowd"] else
                                                                     "10-crowd-intelligence/CROWD_FINDINGS.json")}
              for f in (F3500, F3501, F3502, F3503)]
    issued += [{"id": t["testId"], "type": "TEST", "name": t["purpose"][:120],
                "sourcePath": ".agents/tasks/rova-full-stack-audit/tests/G.json"} for t in TESTS]
    (TMP / "G/NEW_IDS.json").write_text(json.dumps({"agent": "G", "issued": issued}, indent=1, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    write_findings()
    write_tests()
    write_ids()
    print("ok")
