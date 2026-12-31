"""Agent R, Phase 5 round 1: apply the routed revisions to the owning findings files.

Run once from the worktree root: python3 .agents/tasks/rova-full-stack-audit/R/apply_round1.py
Every changed field's previous value is stored in the finding's revisionHistory entry ("previous"), together with
the reviewer's verdict and required correction. Nothing is deleted. Refuses to run twice.
"""

from __future__ import annotations

import copy
import json
from pathlib import Path

AUD = Path("docs/audit/full-stack-integration")
DISPUTED = json.loads((AUD / "12-review/DISPUTED_FINDINGS.json").read_text(encoding="utf-8"))
REVIEW = {r["id"]: r for r in DISPUTED["records"]}
REVIEW.update({m["id"]: m for m in DISPUTED["missedFindings"]})

FILES = {
    "01-frontend/FRONTEND_FINDINGS.json": (1, True),
    "02-backend/BACKEND_FINDINGS.json": (1, False),
    "03-database/DATABASE_FINDINGS.json": (1, True),
    "10-crowd-intelligence/CROWD_FINDINGS.json": (1, True),
    "09-reliability/RELIABILITY_FINDINGS.json": (2, True),
}
docs = {p: json.loads((AUD / p).read_text(encoding="utf-8")) for p in FILES}


def find(path: str, fid: str) -> dict:
    for x in docs[path]["findings"]:
        if x["id"] == fid:
            return x
    raise KeyError(fid)


def revise(path: str, fid: str, by: str, change: str, reason: str, updates: dict) -> None:
    f = find(path, fid)
    if any(h.get("round") == 1 and h.get("by", "").startswith("R") for h in f["revisionHistory"]):
        raise SystemExit(f"{fid} already revised in round 1")
    previous = {k: copy.deepcopy(f[k]) for k in updates}
    rv = REVIEW.get(fid, {})
    f.update(updates)
    f["revisionHistory"].append(
        {
            "round": 1,
            "by": f"R (acting for {by})",
            "change": change,
            "reason": reason,
            "reviewerVerdict": rv.get("verdict", "MISSED"),
            "reviewerRequired": rv.get("requiredCorrection") or rv.get("reviewRouting"),
            "previous": previous,
        }
    )


# --- FINDING-504 (A) -------------------------------------------------------------------------------------------------
f504 = find("01-frontend/FRONTEND_FINDINGS.json", "FINDING-504")
revise(
    "01-frontend/FRONTEND_FINDINGS.json",
    "FINDING-504",
    "A",
    "Retitled to the card-audience and code-entry gap; user-to-user referral flow moved to alternativeResolution as "
    "unapproved scope; dependencies FINDING-2002, 2003, 1024, 507, 5500 added; complexity L -> M.",
    "Phase 4 PARTIALLY ACCEPTED. Source re-checked: referral codes are a creator-only benefit by approved scope "
    "(ROVA_UI/KIRO_LOCAL.md:24, :50, :104; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22, :26-27), so 'no code for normal "
    "users' is not a defect. Still true: the Explore card is shown to every user (ExploreScreen.kt:296-304, "
    "strings.xml:13-14) and opens the creator application (ExploreFeatureEntry.kt:37); applyReferralCode has no "
    "caller outside tests (PlusRepositories.kt:174-178). Complexity follows the new resolution (FINDING-2002 S plus "
    "FINDING-2003 S). FINDING-2003 is added because it is D's record of the card-audience half.",
    {
        "title": "Refer a Friend cannot be completed: the Explore card promises creator-only referral points to every "
        "user, and no screen lets a referred user enter a creator's code",
        "paths": f504["paths"]
        + [
            "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt",
            "android/feature/explore/src/main/res/values/strings.xml",
            "ROVA_UI/KIRO_LOCAL.md",
            "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md",
        ],
        "lineNumbers": f504["lineNumbers"]
        + [
            {"path": "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt", "start": 296, "end": 304},
            {"path": "android/feature/explore/src/main/res/values/strings.xml", "start": 13, "end": 14},
            {"path": "ROVA_UI/KIRO_LOCAL.md", "start": 24, "end": 24},
            {"path": "ROVA_UI/KIRO_LOCAL.md", "start": 50, "end": 50},
            {"path": "ROVA_UI/KIRO_LOCAL.md", "start": 104, "end": 104},
            {"path": "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md", "start": 22, "end": 28},
        ],
        "expectedBehaviour": "Approved scope: referral codes and referral points belong to approved creators "
        "(ROVA_UI/KIRO_LOCAL.md:24, :50; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22, :26-27), and Explore shows the "
        "creator/referral entry 'where approved' (KIRO_LOCAL.md:104). So the Explore referral entry is shown to, or "
        "worded for, the audience that can use it, and a referred new user can enter a creator's code from the app "
        "(within the referral window, before any purchase) so that a later verified paid purchase credits the creator.",
        "observedBehaviour": "The Explore card 'Refer a Friend' / '10 ROVA Points per verified referral.' is rendered "
        "for every user with no audience condition (ExploreScreen.kt:296-304; strings.xml:13-14) and opens the Creator "
        "Program application (ExploreFeatureEntry.kt:37), which requires a social handle. A referral code is shown only "
        "on the dashboard of approved creators, which is the approved creator-only model rather than a defect. "
        "applyReferralCode has no caller under android/feature (only PlusRepositories.kt:174-178, its interface and "
        "tests), so no screen accepts a code. The same journey has two further blocks recorded elsewhere: creator "
        "applications are refused until programme terms are published (FINDING-1024, B-17), and a referral converts "
        "only on a verified paid purchase, which the live build and the unconfigured backend cannot make "
        "(FINDING-507, FINDING-5500). Static analysis only.",
        "rootCause": "The Explore entry point is neither limited to nor worded for the creator programme audience, "
        "and the code-entry UI for referred users was never built.",
        "userImpact": "Every user is promised '10 ROVA Points per verified referral', which only approved creators "
        "can earn; tapping the card leads to a creator application. A referred user has nowhere to enter a creator's "
        "code, so no referral can be attributed from the app.",
        "dependencies": ["FINDING-2002", "FINDING-2003", "FINDING-1024", "FINDING-507", "FINDING-5500"],
        "recommendedResolution": "Within the approved creator-only model: (1) add code entry for referred users "
        "(FINDING-2002: a setup step or a Settings/Plus dialog calling the existing POST /api/v1/creators/referrals, "
        "inside the referral window and before the first purchase); (2) show the Explore referral card only to the "
        "approved audience, or word it as a Creator Programme entry that promises no points to non-creators "
        "(FINDING-2003). Referrals also need published programme terms (FINDING-1024) and Play Billing "
        "(FINDING-507, FINDING-5500) before any can convert. K may merge this finding into FINDING-2002.",
        "alternativeResolution": "Unapproved new scope, for the product owner only: a user-to-user referral flow "
        "(any user shares a code or link, a new user enters it at sign-up, points are credited). The approved scope "
        "makes referrals creator-only (ROVA_UI/KIRO_LOCAL.md:24, :50; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22-28), "
        "so this would change the reward rules and needs explicit approval.",
        "regressionTests": [
            "Android UI test: the Explore referral card is shown only to the approved audience, or its copy promises no points to non-creators",
            "End to end (demo, terms published): a synthetic referred account enters an approved creator's code before its first purchase, the attribution is 'joined', and a verified paid demo purchase credits the creator 10 points once",
        ],
        "acceptanceCriteria": [
            "No surface promises referral points to a user who cannot earn them",
            "A referred user can enter a creator's code from the app within the referral window",
            "Every advertised reward has a reachable path, or the advertisement is removed",
        ],
        "complexity": "M",
    },
)

# --- FINDING-508 (A) -------------------------------------------------------------------------------------------------
f508 = find("01-frontend/FRONTEND_FINDINGS.json", "FINDING-508")
revise(
    "01-frontend/FRONTEND_FINDINGS.json",
    "FINDING-508",
    "A",
    "Option (a) rewritten: editorial footprints or tips need an API provenance field (B0-4) and an Android label "
    "replacing 'Anonymous traveller' / 'Visited' (and the tip author line) before any is shown; linked FINDING-1503 "
    "and SEEDING_BLOCKERS.md:21-22, :36; label evidence added.",
    "Phase 4 PARTIALLY ACCEPTED. Source re-checked: community footprints must be location-verified "
    "(engagement/models.py:69; TEST-6004 re-ran the rejected insert); CommunityFootprint, LocalAwarenessItem and "
    "LocalAwarenessAuthor expose no provenance-like field (TEST-6004, generated OpenAPI); Android hard-codes "
    "'Anonymous traveller' and 'Visited %1$s' (FootprintScreens.kt:376-377, footprints strings.xml:18-19) and shows "
    "tips as 'Shared by %1$s' or 'ROVA traveller' (LocalAwarenessTipDialog.kt:222-227, localawareness "
    "strings.xml:26-27).",
    {
        "paths": f508["paths"]
        + [
            "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt",
            "android/feature/footprints/src/main/res/values/strings.xml",
            "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/LocalAwarenessTipDialog.kt",
            "android/feature/localawareness/src/main/res/values/strings.xml",
            "backend/app/domains/engagement/models.py",
        ],
        "lineNumbers": f508["lineNumbers"]
        + [
            {"path": "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt", "start": 375, "end": 377},
            {"path": "android/feature/footprints/src/main/res/values/strings.xml", "start": 18, "end": 19},
            {"path": "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/LocalAwarenessTipDialog.kt", "start": 222, "end": 227},
            {"path": "android/feature/localawareness/src/main/res/values/strings.xml", "start": 26, "end": 27},
            {"path": "backend/app/domains/engagement/models.py", "start": 69, "end": 69},
        ],
        "observedBehaviour": f508["observedBehaviour"]
        + " Labels: the footprint detail screen prints every community footprint as 'Anonymous traveller' and "
        "'Visited <date>' (FootprintScreens.kt:376-377; strings.xml:18-19), and a tip shows 'Shared by <display name>' "
        "or 'ROVA traveller' (LocalAwarenessTipDialog.kt:222-227; strings.xml:26-27). A community-visible footprint "
        "must be location-verified (engagement/models.py:69), and neither CommunityFootprint nor LocalAwarenessItem "
        "carries a provenance field (TEST-6004).",
        "dependencies": [
            "Agent F seeding readiness",
            "FINDING-1503",
            "06-data-readiness/SEEDING_BLOCKERS.md:21-22 (B0-4)",
            "06-data-readiness/SEEDING_BLOCKERS.md:36 (Android label for editorial authors)",
            "TEST-6004",
        ],
        "recommendedResolution": "Product owner to choose what 'profiles and travel posts' means for launch: "
        "(a) clearly labelled editorial footprints or tips. Today's model cannot label them: community footprints "
        "must be location-verified (FINDING-1503), the API has no provenance field, and Android shows every "
        "community footprint as 'Anonymous traveller' / 'Visited <date>' and every tip as a traveller's. Before any "
        "editorial item is shown it needs, at minimum, a provenance field in the API (B0-4, "
        "06-data-readiness/SEEDING_BLOCKERS.md:21-22) and an Android label that replaces 'Anonymous traveller' / "
        "'Visited' (and the tip author line) for non-traveller content (SEEDING_BLOCKERS.md:36). Or (b) approve a "
        "profile and post feature before seeding.",
        "regressionTests": f508["regressionTests"]
        + ["Android UI test: an editorial footprint or tip shows the editorial label, not 'Anonymous traveller', 'Visited <date>' or 'ROVA traveller'"],
        "acceptanceCriteria": f508["acceptanceCriteria"]
        + ["No editorial or demonstration item renders as 'Anonymous traveller' / 'Visited <date>' or as a traveller's tip"],
    },
)

# --- FINDING-1002 (B) ------------------------------------------------------------------------------------------------
f1002 = find("02-backend/BACKEND_FINDINGS.json", "FINDING-1002")
old_sentence = "Lists only read caches, so BestTime data appears only after someone opens a destination."
assert old_sentence in f1002["observedBehaviour"]
new_sentence = (
    "Explore, destination lists and the map read only caches (engine.py:333-335; repository test "
    "test_launch_explore_and_map_browsing_consume_zero_credits re-run in TEST-6000; TEST-6001: 0 provider calls). "
    "BestTime is called only for single-destination demand: the crowd sheet and typical week with fetch=demand "
    "(crowds/router.py:191-201, :234-245), and GET /quiet-nearby with destination_id and fetch=demand, which is the "
    "Android hero path on first load and on every refresh and retry (QuietNearbyViewModel.kt:155, :180, :184; "
    "CrowdRepositories.kt:96-99). That request looks up the origin and up to 3 alternatives, at most 12 credits per "
    "origin per local hour (crowds/router.py:470-505; besttime/service.py:70, :1058-1079; config.py:137-138). "
    "TEST-6001 (fake provider, uncached origin, alternatives unverified): 4 forecast_new calls, 8 credits reserved; "
    "a refresh in the same hour made 0 calls. Without a hero, Android sends lat/lon (CrowdRepositories.kt:101-102) "
    "and no lookup happens, even with fetch=demand (TEST-6001: 0 calls, every alternative 'unverified'), so "
    "alternatives stay unverified even with BestTime enabled."
)
revise(
    "02-backend/BACKEND_FINDINGS.json",
    "FINDING-1002",
    "B",
    "Replaced the incorrect 'lists only read caches' sentence with the Quiet Nearby lookup paths; budget "
    "recommendation now includes Quiet Nearby hero lookups; linked FINDING-4000, 4001, 3001; added TEST-6000/6001.",
    "Phase 4 PARTIALLY ACCEPTED. The reviewer's statement was confirmed in source (crowds/router.py:470-505) and at "
    "runtime with the fake provider (TEST-6001) and by re-running 10 existing repository Quiet Nearby/zero-credit "
    "tests (TEST-6000, all passed). The core claim (no producer of current readings in the default live "
    "configuration) is unchanged.",
    {
        "paths": f1002["paths"]
        + [
            "backend/app/domains/crowds/router.py",
            "backend/app/domains/crowds/besttime/service.py",
            "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt",
            "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt",
        ],
        "lineNumbers": f1002["lineNumbers"]
        + [
            {"path": "backend/app/domains/crowds/router.py", "start": 191, "end": 201},
            {"path": "backend/app/domains/crowds/router.py", "start": 234, "end": 245},
            {"path": "backend/app/domains/crowds/router.py", "start": 470, "end": 505},
            {"path": "backend/app/domains/crowds/besttime/service.py", "start": 70, "end": 70},
            {"path": "backend/app/domains/crowds/besttime/service.py", "start": 1058, "end": 1079},
            {"path": "backend/app/core/config.py", "start": 137, "end": 138},
            {"path": "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt", "start": 96, "end": 102},
            {"path": "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "start": 155, "end": 155},
            {"path": "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", "start": 179, "end": 185},
        ],
        "symbol": f1002["symbol"] + ["quiet_nearby", "besttime.enrich", "QUIET_NEARBY_CREDIT_CAP"],
        "observedBehaviour": f1002["observedBehaviour"].replace(old_sentence, new_sentence),
        "userImpact": f1002["userImpact"]
        + " Even with BestTime enabled, Quiet Nearby without a hero (the launch state, FINDING-3001) shows only "
        "unverified alternatives.",
        "infraCostImpact": f1002["infraCostImpact"]
        + " The budget must cover Quiet Nearby hero lookups as well as destination opens: up to 12 credits per hero "
        "origin per local hour (FINDING-4000, FINDING-4001).",
        "dependencies": f1002["dependencies"] + ["FINDING-4000", "FINDING-4001", "FINDING-3001", "TEST-6000", "TEST-6001"],
        "recommendedResolution": "Product owner decides the launch crowd source and budget (BestTime keys and "
        "limits, or an authorized source) before launch. Size a BestTime budget from expected destination opens "
        "(crowd sheet and typical week with fetch=demand) plus Quiet Nearby hero lookups (up to 12 credits per hero "
        "origin per local hour, refreshes in the same hour free; FINDING-4000, FINDING-4001). If a non-community hero "
        "fallback is adopted (FINDING-3001), every first Quiet Nearby open per origin and hour becomes a hero lookup, "
        "so include it in the sizing or load the fallback hero with fetch=cache until a budget is approved.",
        "regressionTests": f1002["regressionTests"]
        + [
            "Existing: tests/besttime/test_service.py::test_quiet_nearby_enrichment_is_bounded and ::test_quiet_nearby_hourly_cap_per_origin",
            "Existing: tests/test_sprint4_regressions.py::test_launch_explore_and_map_browsing_consume_zero_credits",
        ],
    },
)

# --- FINDING-5500 (J missed, owner B): record in BACKEND_FINDINGS.json, keep the ID --------------------------------
missed = copy.deepcopy(REVIEW["FINDING-5500"])
missed.pop("reviewRouting", None)
backend = docs["02-backend/BACKEND_FINDINGS.json"]["findings"]
assert not any(x["id"] == "FINDING-5500" for x in backend)
backend.append(missed)
revise(
    "02-backend/BACKEND_FINDINGS.json",
    "FINDING-5500",
    "B",
    "Recorded in BACKEND_FINDINGS.json with J's ID. Kept separate from FINDING-1024. Confirmed against "
    "creators/service.py and billing/service.py and at runtime (TEST-6003, TEST-6000); confidence HIGH CONFIDENCE -> "
    "CONFIRMED, verification STATICALLY VERIFIED -> RUNTIME VERIFIED (backend; Android live binding static); line "
    "ranges corrected; added to FINDING-1024 dependencies.",
    "Phase 4 MISSED finding routed to B. Kept separate from FINDING-1024 because the root cause and the fix differ: "
    "1024 is code issuance (no creators until the B-17 terms are published), 5500 is conversion (a referral "
    "converts only in on_purchase_paid after a verified paid Play purchase, B-02). Fixing either leaves the other.",
    {
        "confidence": "CONFIRMED",
        "verificationStatus": "RUNTIME VERIFIED",
        "paths": missed["paths"] + ["backend/app/domains/billing/google_play.py", "backend/tests/test_billing_creators.py"],
        "lineNumbers": [
            {"path": "backend/app/domains/creators/service.py", "start": 170, "end": 227},
            {"path": "backend/app/domains/billing/service.py", "start": 397, "end": 398},
            {"path": "backend/app/domains/billing/service.py", "start": 428, "end": 429},
            {"path": "backend/app/domains/billing/google_play.py", "start": 155, "end": 170},
            {"path": "android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt", "start": 33, "end": 59},
            {"path": "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md", "start": 26, "end": 28},
            {"path": "backend/tests/test_billing_creators.py", "start": 368, "end": 415},
        ],
        "symbol": missed["symbol"] + ["get_play_client", "verify_purchase", "reconcile_token"],
        "observedBehaviour": missed["observedBehaviour"].replace(" Static analysis only; not run.", "")
        + " Phase 5 evidence: on_purchase_paid is called only from verify_purchase (billing/service.py:397-398) and "
        "reconcile_token (:428-429); no other code sets a referral to 'converted'. get_play_client raises 503 "
        "billing_provider_not_configured when the Play package name or service account is missing, and the "
        "simulated 'demo' provider is refused outside demo mode (google_play.py:155-170). TEST-6003 (default live "
        "server configuration, synthetic accounts, terms published in the test database): the referred user's code "
        "was accepted (201, attribution 'joined'); POST /api/v1/billing/verify returned 503 "
        "billing_provider_not_configured; the creator saw joined 1, subscribed 0, points 0; the attribution stayed "
        "'joined'. TEST-6000 re-ran the repository test test_referral_rules_points_and_reversal (passed): a trial does "
        "not convert, the first verified paid purchase converts once (10 points) and a refund reverses it. The "
        "Android live binding (LiveBindingsModule.kt:33-59) is static evidence.",
        "dependencies": missed["dependencies"] + ["TEST-6000", "TEST-6003"],
        "regressionTests": [
            "Existing: tests/test_billing_creators.py::test_referral_rules_points_and_reversal (an attribution stays 'joined' until a verified paid purchase, then converts once; a refund reverses it)",
            "Android live: creator dashboard copy matches the billing state",
        ],
    },
)

f1024 = find("02-backend/BACKEND_FINDINGS.json", "FINDING-1024")
revise(
    "02-backend/BACKEND_FINDINGS.json",
    "FINDING-1024",
    "B",
    "Added FINDING-5500 to dependencies (only change).",
    "Required by the routed correction for FINDING-5500: the referral journey needs both published terms (this "
    "finding) and a verifiable paid purchase (FINDING-5500).",
    {"dependencies": f1024["dependencies"] + ["FINDING-5500"]},
)

# --- FINDING-1503 (C) ------------------------------------------------------------------------------------------------
f1503 = find("03-database/DATABASE_FINDINGS.json", "FINDING-1503")
revise(
    "03-database/DATABASE_FINDINGS.json",
    "FINDING-1503",
    "C",
    "recommendedResolution and acceptanceCriteria extended: provenance exposed in CommunityFootprint and "
    "LocalAwarenessItem (additive) and an Android editorial label before any editorial row is community-visible; "
    "dependency FINDING-508 and TEST-6004 added.",
    "Phase 4 PARTIALLY ACCEPTED. Re-run TEST-6004: the unverified community insert is still rejected by "
    "ck_footprints_community_requires_verified, and the generated OpenAPI schemas CommunityFootprint, "
    "LocalAwarenessItem and LocalAwarenessAuthor have no provenance-like property. A column alone would therefore "
    "not reach the client, and Android would still label editorial items as traveller content (FINDING-508).",
    {
        "recommendedResolution": f1503["recommendedResolution"]
        + " A column alone is not enough: before any editorial row is community-visible, expose provenance in "
        "CommunityFootprint and LocalAwarenessItem as additive fields (Android's RovaJson ignores unknown keys, so "
        "older clients still decode), and have Android render an editorial label instead of 'Anonymous traveller' / "
        "'Visited <date>' on footprints and instead of 'Shared by <name>' / 'ROVA traveller' on tips (FINDING-508).",
        "acceptanceCriteria": f1503["acceptanceCriteria"]
        + [
            "CommunityFootprint and LocalAwarenessItem expose provenance as additive fields; existing clients still decode them",
            "Before any editorial row is community-visible, Android renders an editorial label instead of 'Anonymous traveller' / 'Visited' (and the tip author line) for every non-traveller item",
        ],
        "regressionTests": f1503["regressionTests"]
        + [
            "Contract test: provenance present in CommunityFootprint and LocalAwarenessItem; a payload with the new field decodes with the current Android DTOs",
            "Android UI test: an editorial footprint or tip shows the editorial label",
        ],
        "dependencies": f1503["dependencies"] + ["FINDING-508", "TEST-6004"],
    },
)

# --- FINDING-3500 (G) ------------------------------------------------------------------------------------------------
f3500 = find("10-crowd-intelligence/CROWD_FINDINGS.json", "FINDING-3500")
revise(
    "10-crowd-intelligence/CROWD_FINDINGS.json",
    "FINDING-3500",
    "G",
    "Severity P2 -> P1; blocksLaunch false -> true; FINDING-3001 and TEST-6002 added to dependencies; userImpact and "
    "recommendedResolution state the hero-source dependency.",
    "Phase 4 RECLASSIFIED. Spec section 23 lists incorrect destination information as P1, and section 20 asks "
    "whether a distant destination can appear nearby. G's reassessment of blocksLaunch: the defect appears on every "
    "Quiet Nearby view that has a hero, whatever the hero's source: organic Nearby Favourites (3 distinct savers) "
    "or the non-community fallback hero recommended for P1 FINDING-3001, which would make it universal. Without a "
    "hero, Android sends lat/lon and distances are from the user, so an empty launch database hides it only until "
    "a hero exists. The fix is Android-only and small, so launch should not ship with it. TEST-6002 re-ran the "
    "backend half: 8 of 8 alternatives had distance_m equal to distance_from_origin_m for the hero request.",
    {
        "severity": "P1",
        "blocksLaunch": True,
        "observedBehaviour": f3500["observedBehaviour"]
        + " Phase 5 re-run (TEST-6002, fake provider, synthetic destinations): for GET /quiet-nearby with "
        "destination_id and fetch=demand, 8 of 8 alternatives had distance_m == distance_from_origin_m.",
        "userImpact": f3500["userImpact"]
        + " This affects every Quiet Nearby view that has a hero, from any source; the non-community fallback hero "
        "recommended for FINDING-3001 would make it every view.",
        "dependencies": f3500["dependencies"] + ["FINDING-3001", "TEST-6002"],
        "recommendedResolution": f3500["recommendedResolution"]
        + " Ship this before, or together with, any FINDING-3001 hero fallback.",
    },
)

# --- FINDING-4516 (I) ------------------------------------------------------------------------------------------------
f4516 = find("09-reliability/RELIABILITY_FINDINGS.json", "FINDING-4516")
revise(
    "09-reliability/RELIABILITY_FINDINGS.json",
    "FINDING-4516",
    "I",
    "Severity P3 -> P2; userImpact records the user-visible loss (offline saves missing and offline removals "
    "reappearing after the next sign-in, with no warning); queued mutation types and full-sync evidence added.",
    "Phase 4 RECLASSIFIED. Silent loss of changes the user made is data loss rather than cleanup, and FINDING-1019 / "
    "FINDING-4514 can trigger it without user action. Not P1: the loss is limited to unsynced wishlist changes and "
    "the user can redo them. Static only; the Android regression test cannot run here (TEST-6005 BLOCKED).",
    {
        "severity": "P2",
        "paths": f4516["paths"]
        + [
            "android/core/database/src/main/kotlin/com/rova/core/database/dao/WishlistDao.kt",
            "android/core/data/src/main/kotlin/com/rova/core/data/wishlist/OfflineFirstWishlistRepository.kt",
        ],
        "lineNumbers": f4516["lineNumbers"]
        + [
            {"path": "android/core/database/src/main/kotlin/com/rova/core/database/dao/WishlistDao.kt", "start": 139, "end": 154},
            {"path": "android/core/data/src/main/kotlin/com/rova/core/data/wishlist/OfflineFirstWishlistRepository.kt", "start": 177, "end": 205},
        ],
        "observedBehaviour": f4516["observedBehaviour"]
        + " The queue holds wishlist saves and removals (WishlistDao.recordAdd / recordRemove, WishlistDao.kt:139-154). "
        "clearAll also deletes the sync state (CacheDatabaseCleaner.kt:25), so the next sign-in runs a full sync that "
        "replaces the local list with the server copy (OfflineFirstWishlistRepository.kt:177-190, :205).",
        "userImpact": "Silent loss of the user's own changes. A user who saved or removed destinations while offline "
        "and then logs out, or is signed out by an expired or revoked session (FINDING-1019, FINDING-4514), loses "
        "those changes without any warning: places saved offline are missing from the wishlist after the next "
        "sign-in, and places removed offline reappear, because the server never received the change and the full "
        "sync rebuilds the list from the server copy. Likely for travellers who save places with poor connectivity.",
        "dependencies": f4516["dependencies"] + ["TEST-6005"],
    },
)

for p, (indent, nl) in FILES.items():
    s = json.dumps(docs[p], indent=indent, ensure_ascii=True)
    (AUD / p).write_text(s + ("\n" if nl else ""), encoding="utf-8")
print("revised: 504, 508, 1002, 5500 (added), 1024 (dependency), 1503, 3500, 4516")
