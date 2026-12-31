"""Agent J (Phase 5 re-review, correction round 1): appends the round-1 verdicts to 12-review/DISPUTED_FINDINGS.json,
appends missed finding FINDING-5502 there and to TMP/review/missed_findings.json, and rewrites
TMP/review/review-gate.json. Round 0 content is kept unchanged. Current severity, confidence, verification status
and flags are read from the owners' findings files, never retyped. Refuses to run twice.
"""

from __future__ import annotations

import glob
import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
AUD = WT / "docs/audit/full-stack-integration"
TMP = WT / ".agents/tasks/rova-full-stack-audit"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
ROUND = 1

cur: dict[str, tuple[str, dict]] = {}
for f in sorted(glob.glob(str(AUD / "*/*FINDINGS.json"))):
    if "/12-review/" in f:
        continue
    d = json.load(open(f))
    for x in d["findings"]:
        cur[x["id"]] = (str(Path(f).relative_to(AUD)), x)

disp_path = AUD / "12-review/DISPUTED_FINDINGS.json"
disp = json.load(open(disp_path))
if any(r.get("round") == ROUND for r in disp.get("correctionRounds", [])):
    raise SystemExit("round 1 verdicts already appended; refusing to run twice")
round0 = {r["id"]: r for r in disp["records"]}
round0_missed = {m["id"]: m for m in disp["missedFindings"]}

OWNER = {
    "FINDING-504": "A", "FINDING-508": "A", "FINDING-1002": "B", "FINDING-1503": "C",
    "FINDING-3500": "G", "FINDING-4516": "I", "FINDING-5500": "B", "FINDING-1024": "B",
}

# id: (verdict, reasons, evidence, notesForK)
V: dict[str, tuple[str, str, list[str], list[str]]] = {
    "FINDING-504": (
        "ACCEPTED",
        "Every required correction is in the record: the title names the card-audience and code-entry gap; the "
        "user-to-user referral flow is now alternativeResolution and marked as unapproved scope; FINDING-2002, 1024, "
        "507 and 5500 are dependencies, and FINDING-2003 (D's card-audience record) was added with a stated reason. "
        "Re-checked at the snapshot: the referral PointsCard is rendered in CardGrid with no audience condition and "
        "opens CreatorProgramRoute; applyReferralCode has no caller in any android/feature/*/src/main source set. "
        "Approved scope makes codes and referral points creator-only, and a referred user may apply a code only "
        "inside the referral window and before the first paid purchase (attach_referral). P1 and blocksLaunch=true "
        "stay consistent with FINDING-2002 (P1), which carries the code-entry half. Complexity L -> M follows the "
        "removal of the user-referral build.",
        [
            "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt:296-304 (referral PointsCard, points = 10, onClick = actions.onReferral; CardGrid :266 has no audience condition)",
            "android/feature/explore/src/main/res/values/strings.xml:13-14",
            "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreFeatureEntry.kt:37 (onReferral -> CreatorProgramRoute)",
            "git grep applyReferralCode at 21b66d1: PlusRepositories.kt:174,177; Repositories.kt:391; Services.kt:542; tests only (PlusRepositoriesTest.kt:126,130; CreatorViewModelsTest.kt:74)",
            "ROVA_UI/KIRO_LOCAL.md:24, :50, :104; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:22, :26-28",
            "backend/app/domains/creators/service.py:187-190 (referral window; refused after a paid purchase)",
        ],
        [
            "The claim 'requires a social handle' is true (CreatorViewModels.kt:136-138, ApplicationField.SOCIAL_REQUIRED), but the cited range CreatorViewModels.kt:77-106 is CreatorProgramViewModel.load and does not show it (citation from round 0). Cite :136-138.",
            "If K merges this finding into FINDING-2002, keep the card-audience half at FINDING-2003's P2; the P1 belongs to the code-entry gap. FINDING-5502 (footprint points promised to every user) is the same card-audience defect on the neighbouring Explore card.",
        ],
    ),
    "FINDING-508": (
        "ACCEPTED",
        "Option (a) now states the minimum prerequisites before any editorial footprint or tip is shown: an API "
        "provenance field (B0-4) and an Android label replacing 'Anonymous traveller' / 'Visited' and the tip author "
        "line. FINDING-1503 and SEEDING_BLOCKERS.md:21-22 and :36 are linked. The added tip-label evidence was not "
        "named in the round 0 requirement and is correct. Re-checked: the footprint detail prints fp_anonymous and "
        "fp_visited_on for every community footprint; the tip author line falls back to 'ROVA traveller'; the "
        "database refuses community visibility without location_verified; CommunityFootprint and "
        "LocalAwarenessItem / LocalAwarenessAuthor have no provenance field. Severity, confidence and flags are "
        "unchanged, which is right: the gap itself was never disputed.",
        [
            "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt:376-377 (only uses of fp_anonymous / fp_visited_on in main sources)",
            "android/feature/footprints/src/main/res/values/strings.xml:18-19",
            "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/LocalAwarenessTipDialog.kt:222-227; android/feature/localawareness/src/main/res/values/strings.xml:26-27",
            "backend/app/domains/engagement/models.py:69 (community_requires_verified)",
            "backend/app/domains/engagement/schemas.py:72-86; backend/app/domains/discovery/schemas.py:251-278 (no provenance field)",
            "docs/audit/full-stack-integration/06-data-readiness/SEEDING_BLOCKERS.md:21 (B0-4), :22 (B0-5), :36 (Android label for editorial authors)",
            "TEST-6004 (FAIL: unverified community insert rejected; no provenance-like OpenAPI property)",
        ],
        [
            "Dependency text 'SEEDING_BLOCKERS.md:21-22 (B0-4)' spans B0-4 (:21) and B0-5 (:22, editorial items with verified=false). Both apply; label it 'B0-4, B0-5'. The imprecision came from J's round 0 wording.",
        ],
    ),
    "FINDING-1002": (
        "ACCEPTED",
        "The incorrect sentence is gone and the Quiet Nearby lookup path is stated with correct references: the "
        "enrichment block runs only when origin is not None, fetch == 'demand' and BestTime is configured; it claims "
        "one run per origin per local hour, caps the request at QUIET_NEARBY_CREDIT_CAP = 12 and enriches at most "
        "besttime_quiet_nearby_max_enrichments = 3 alternatives (and only when besttime_live_enabled, default true, "
        "and no ranked alternative is verified). Android sends destination_id whenever a hero exists and lat/lon "
        "otherwise, with fetch=DEMAND on first load, retry and refresh; later automatic reloads are cache-only. "
        "engine.conditions_for is cache-only. The budget advice now includes hero lookups and the FINDING-3001 "
        "fallback risk, and FINDING-4000, 4001 and 3001 are linked. The core claim, P1 and blocksLaunch=true are "
        "unchanged, which is right. One sentence J itself required in round 0 is too strong (see notesForK); it "
        "needs a wording change only, no new evidence, so it is not routed back to B.",
        [
            "backend/app/domains/crowds/router.py:191-201, :234-245 (crowd sheet and typical week, fetch=demand)",
            "backend/app/domains/crowds/router.py:470-508 (Quiet Nearby enrichment: origin, fetch, configured(), claim_hour :482, ensure_fresh :486, enrich :496 behind besttime_live_enabled and all-unverified, release :506-508)",
            "backend/app/domains/crowds/besttime/service.py:70 (QUIET_NEARBY_CREDIT_CAP = 12); backend/app/core/config.py:113 (besttime_live_enabled = True), :137-138 (max enrichments 3), :143 (proactive plan off)",
            "backend/app/domains/crowds/engine.py:333-335 (cache only)",
            "grep ensure_fresh( in backend/app: router.py:195, :235, :486; besttime/service.py:1067 (inside enrich); workers/tasks.py:139 (proactive plan, off by default)",
            "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-102",
            "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt:155 (first load DEMAND, later CACHE), :180 (retry DEMAND), :184 (refresh DEMAND)",
            "TEST-6000 (PASS, existing repository tests); TEST-6001 (PASS: hero 4 forecast_new calls, 8 credits reserved with the fake client; same-hour refresh 0; no hero 0; lists and map 0)",
        ],
        [
            "J's own round 0 wording, adopted by R, overstates one point. 'Without a hero ... no lookup happens ... so alternatives stay unverified even with BestTime enabled' (observedBehaviour) and 'Quiet Nearby without a hero ... shows only unverified alternatives' (userImpact) hold only for a cold cache. quiet.rank marks a candidate verified_low from any current cached reading (backend/app/domains/crowds/quiet.py:92-117, verified_low at :108), and readings cached by crowd-sheet or typical-week opens or by hero lookups count. Suggested wording: 'the no-hero request never triggers a lookup, so its alternatives can be verified only from readings already cached by other requests; with a cold cache all are unverified (TEST-6001)'. Severity and flags do not change.",
            "Qualify 'BestTime is called only for single-destination demand' with 'in the default configuration': the proactive refresh plan (workers/tasks.py:139) also calls ensure_fresh but is off by default (config.py:143).",
        ],
    ),
    "FINDING-1503": (
        "ACCEPTED",
        "recommendedResolution and acceptanceCriteria now require, before any editorial row is community-visible, "
        "additive provenance in CommunityFootprint and LocalAwarenessItem and an Android editorial label in place of "
        "'Anonymous traveller' / 'Visited <date>' and the tip author line. FINDING-508 is a dependency. The "
        "backward-compatibility claim holds: RovaJson sets ignoreUnknownKeys = true, so an added field does not "
        "break decoding in current clients. The two added regression tests (contract, Android label) match the new "
        "criteria. Severity and flags are unchanged.",
        [
            "android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:21 (ignoreUnknownKeys = true)",
            "backend/app/domains/engagement/schemas.py:72-86 (CommunityFootprint: no provenance)",
            "backend/app/domains/discovery/schemas.py:251-278 (LocalAwarenessAuthor.display_name only; LocalAwarenessItem: no provenance)",
            "backend/app/domains/engagement/models.py:69",
            "TEST-1509, TEST-6004 (FAIL: constraint rejects the unverified community insert)",
        ],
        [],
    ),
    "FINDING-3500": (
        "ACCEPTED",
        "The reclassification was adopted: P1, blocksLaunch=true, FINDING-3001 added, and the hero-source dependency "
        "stated in userImpact and recommendedResolution. G's blocksLaunch reasoning is tied to likelihood and impact "
        "as section 23 requires: the defect follows any hero, an empty launch database only hides it until a hero "
        "exists, and the FINDING-3001 fallback would make it universal. Re-checked: AlternativeCard prints "
        "distanceMeters as a bare qn_distance_km and reaches qn_distance_from only when distanceMeters is null; the "
        "mapper always fills it from distance_m; for a destination_id request the server measures distance_m from "
        "the hero (quiet.py:150-160 sets distance_m and distance_from_origin_m from the same dist). The fix is "
        "Android-only and small.",
        [
            "android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyScreen.kt:518-520",
            "android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt:181 (distanceMeters = distanceM)",
            "android/feature/quietnearby/src/main/res/values/strings.xml:31-32",
            "android/core/model/src/main/kotlin/com/rova/core/model/Destinations.kt:24 (distanceMeters documented as distance from the user)",
            "backend/app/domains/crowds/quiet.py:150-160",
            "android/core/data/src/main/kotlin/com/rova/core/data/crowd/CrowdRepositories.kt:96-99 (hero request carries no lat/lon)",
            "TEST-3502, TEST-3512, TEST-6002 (FAIL: 8 of 8 alternatives distance_m == distance_from_origin_m)",
        ],
        [
            "lineNumbers cites android/feature/quietnearby/.../QuietNearbyViewModel.kt:66-69, which is missing from paths (from round 0). Add it to paths.",
            "R annotated CROWD_TRUSTWORTHINESS_AUDIT.md verdict item 2 ('Launch defects, P2') instead of moving FINDING-3500 to a P1 list; regroup it when the counts are recomputed.",
        ],
    ),
    "FINDING-4516": (
        "ACCEPTED",
        "Severity is P2 and userImpact now names the visible loss: offline saves missing and offline removals back "
        "after the next sign-in, with no warning, also on expiry-driven sign-outs. Re-checked: onSignedOut cancels "
        "the sync triggers first and then clearAll deletes the wishlist, the pending mutations and the sync state in "
        "one transaction, with no flush or warning; the queue holds wishlist save and remove mutations; without a "
        "sync token the next pull is a full sync that replaces the synced list with the server copy. "
        "blocksLaunch=false with the stated reason (limited to unsynced wishlist changes the user can redo) is "
        "consistent with P2.",
        [
            "android/core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt:42-49 (triggers.cancel(), then database.clearAll())",
            "android/core/database/src/main/kotlin/com/rova/core/database/CacheDatabaseCleaner.kt:19-27 (wishlist :22, pendingMutation :23, syncState :25)",
            "android/core/session/src/main/kotlin/com/rova/core/session/DefaultSessionRepository.kt:160-175",
            "android/core/database/src/main/kotlin/com/rova/core/database/dao/WishlistDao.kt:139-154 (recordAdd / recordRemove)",
            "android/core/data/src/main/kotlin/com/rova/core/data/wishlist/OfflineFirstWishlistRepository.kt:177-190, :205 (full sync -> replaceSynced)",
            "TEST-6005 BLOCKED (no Android SDK or device): static evidence only",
        ],
        [
            "R annotated RELIABILITY_AUDIT.md recommended-order item 5 ('P3 UX and cleanup') instead of moving FINDING-4516; regroup it with the P2 items.",
        ],
    ),
    "FINDING-5500": (
        "ACCEPTED",
        "Recorded in 02-backend/BACKEND_FINDINGS.json with J's ID, with the round 0 record preserved in "
        "12-review/DISPUTED_FINDINGS.json. Keeping it separate from FINDING-1024 is justified: 1024 is code issuance "
        "(no active creator until the B-17 terms are published), 5500 is conversion (on_purchase_paid after a "
        "verified paid purchase), and fixing one leaves the other broken. Re-checked: on_purchase_paid (204-227) is "
        "called only from verify_purchase (:397-398) and reconcile_token (:428-429), the only code that sets an "
        "attribution to 'converted'; get_play_client raises not_configured without a package name and service "
        "account and refuses the demo provider outside demo mode; live binds LiveUnconfiguredBillingChannel. "
        "CONFIRMED / RUNTIME VERIFIED is justified for the backend half by TEST-6003 (verify 503, attribution stays "
        "'joined', 0 points) and TEST-6000; the record states that the Android live binding is static. P2 and "
        "blocksLaunch UNKNOWN (depends on whether Plus is sold at launch, FINDING-507 / FINDING-5501) are kept, "
        "which is right. FINDING-1024 lists FINDING-5500 as a dependency.",
        [
            "backend/app/domains/creators/service.py:170-201 (attach_referral), :204-227 (on_purchase_paid)",
            "backend/app/domains/billing/service.py:397-398, :428-429",
            "git grep on_purchase_paid / 'converted' in backend/app at 21b66d1: callers only billing/service.py:398, :429; status set only at creators/service.py:218",
            "backend/app/domains/billing/google_play.py:155-170",
            "android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt:33-59",
            "backend/tests/test_billing_creators.py:368-415 (test_referral_rules_points_and_reversal; passed in TEST-1000 and TEST-6000)",
            "TEST-6003 (FAIL: 201 joined, POST /billing/verify 503 billing_provider_not_configured, 0 points)",
        ],
        [
            "observedBehaviour still opens with J's round 0 ranges 'creators/service.py:204-224' and 'LiveBindingsModule.kt:33-57'; the lineNumbers field has the correct :204-227 and :33-59. Harmonise the text.",
            "The ID is in J's range (5500-5999) but sits in BACKEND_FINDINGS.json, as J required; a per-file range check flags it by design.",
            "FINDING-504 and FINDING-5500 list each other as dependencies. Read them as related-finding links, not an order; the roadmap order is terms (1024) and Play Billing (507, B-02) before or with code entry (2002).",
        ],
    ),
    "FINDING-1024": (
        "ACCEPTED",
        "Collateral change required by the FINDING-5500 correction: FINDING-5500 was added to dependencies, recorded "
        "in revisionHistory with the previous value. No other field changed.",
        ["02-backend/BACKEND_FINDINGS.json FINDING-1024 revisionHistory round 1 (previous.dependencies = [])"],
        [],
    ),
}

records = []
for fid, (verdict, reasons, evidence, notes) in V.items():
    src, x = cur[fid]
    r0 = round0.get(fid) or round0_missed.get(fid)
    hist = [h for h in x.get("revisionHistory", []) if h.get("round") == ROUND]
    assert hist, f"{fid}: no round-1 revision entry"
    records.append({
        "id": fid,
        "owningAgent": OWNER[fid],
        "sourceFile": src,
        "title": x["title"],
        "round0Verdict": (r0.get("verdict") if r0 and "verdict" in r0 else ("MISSED" if fid in round0_missed else None)),
        "routedInRound0": fid != "FINDING-1024",
        "reinvestigationChange": hist[-1]["change"],
        "severityAfterRound": x["severity"],
        "confidenceAfterRound": x["confidence"],
        "verificationAfterRound": x["verificationStatus"],
        "blocksLaunchAfterRound": x["blocksLaunch"],
        "verdict": verdict,
        "reasons": reasons,
        "evidence": evidence,
        "requiredCorrection": "NONE",
        "notesForK": notes or "NONE",
        "routedToNextRound": False,
        "round": ROUND,
    })

missed_5502 = {
    "id": "FINDING-5502",
    "title": "Footprint points are promised to every user, but only active approved creators can earn them",
    "affectedFeature": ["FEAT-005", "FEAT-010", "FEAT-2017", "FEAT-021"],
    "affectedJourney": ["S17-03", "S17-14", "JOURNEY-2032"],
    "layer": ["android-ui", "backend-service"],
    "severity": "P2",
    "confidence": "CONFIRMED",
    "verificationStatus": "STATICALLY VERIFIED",
    "paths": [
        "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt",
        "android/feature/explore/src/main/res/values/strings.xml",
        "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt",
        "backend/app/domains/engagement/router.py",
        "backend/tests/test_billing_creators.py",
        "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md",
    ],
    "lineNumbers": [
        {"path": "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt", "start": 287, "end": 295},
        {"path": "android/feature/explore/src/main/res/values/strings.xml", "start": 12, "end": 12},
        {"path": "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt", "start": 222, "end": 222},
        {"path": "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt", "start": 289, "end": 289},
        {"path": "backend/app/domains/engagement/router.py", "start": 199, "end": 205},
        {"path": "backend/tests/test_billing_creators.py", "start": 418, "end": 437},
        {"path": "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md", "start": 24, "end": 25},
    ],
    "symbol": ["CardGrid", "PointsCard", "explore_footprints_body", "FootprintRewardsCard", "_maybe_award"],
    "expectedBehaviour": "Approved rule: footprint points are exclusive to active approved creators (owner decision 2026-12-17 in engagement/router.py:201; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:24-25). Surfaces that advertise footprint points are shown to, or worded for, users who can earn them.",
    "observedBehaviour": "Explore's Community Footprints card reads 'Earn 1 ROVA Point per approved Footprint.' and is rendered for every user (ExploreScreen.kt:287-295 in CardGrid, which has no audience condition; strings.xml:12). The Community Footprints screen shows FootprintRewardsCard to every user (FootprintScreens.kt:222) with the hard-coded caption '1 FP per footprint' (:289). The backend awards a footprint point only when the author is an active approved creator (_maybe_award, engagement/router.py:199-205). The repository test test_footprint_points_for_creators_only_with_reversal (test_billing_creators.py:418-437) asserts that a non-creator's verified footprint earns 0 points; it passed in B's full-suite run (TEST-1000). Creator applications are refused until programme terms are published (FINDING-1024), so in live no user can earn footprint points at launch. The Android display is static evidence (no SDK or device).",
    "rootCause": "The points copy on Explore and Community Footprints predates, or ignores, the 2026-12-17 decision that footprint points are creator-only; neither surface checks the creator status.",
    "userImpact": "Every non-creator who leaves a verified footprint expecting the advertised point sees a balance that stays at 0 FP, with no explanation. This is the footprint counterpart of the referral-card promise in FINDING-504 / FINDING-2003.",
    "technicalImpact": "Android copy and the backend award rule disagree; no API field tells the client whether the user can earn points.",
    "dataIntegrityImpact": "NONE (the ledger is correct; only the promise is wrong).",
    "performanceImpact": "NONE",
    "infraCostImpact": "NONE",
    "dependencies": ["FINDING-504", "FINDING-2003", "FINDING-1024", "TEST-1000"],
    "recommendedResolution": "Android copy only, within the approved rule: show the points line on the Explore Community Footprints card and on FootprintRewardsCard only to active creators (the client already loads the creator overview for the Creator Programme), or reword both so they promise no points to non-creators. Decide the wording together with the FINDING-2003 referral card.",
    "alternativeResolution": "Product owner reverses the 2026-12-17 decision and lets every user earn footprint points. This changes the reward economics and needs explicit approval.",
    "recommendedOwner": "android",
    "regressionTests": [
        "Android UI test: a signed-in non-creator sees no footprint-points promise on Explore or Community Footprints",
        "Existing: tests/test_billing_creators.py::test_footprint_points_for_creators_only_with_reversal",
    ],
    "acceptanceCriteria": [
        "No surface promises footprint points to a user who cannot earn them",
        "An active creator still sees the footprint points line and balance",
    ],
    "complexity": "S",
    "blocksSeeding": False,
    "blocksIntegration": False,
    "blocksLaunch": "UNKNOWN",
    "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    "revisionHistory": [
        {
            "round": 1,
            "by": "J",
            "change": "created",
            "reason": "Found while re-verifying the FINDING-504 card-audience correction: the neighbouring Explore card makes the same creator-only promise for footprint points, and no agent filed it (MOCK_AND_PLACEHOLDER_AUDIT.md:40, :42 lists the strings only as copy). Evidence is complete (source plus a passing repository test), so it is routed to K for consolidation and needs no reinvestigation.",
        }
    ],
    "reviewRouting": "K: carry into MASTER_FINDINGS.json next to FINDING-2003 / FINDING-504 (card-audience cluster); blocksLaunch follows the FINDING-2003 wording decision.",
}

assert "FINDING-5502" not in cur and "FINDING-5502" not in round0_missed
disp["missedFindings"].append(missed_5502)

counts = {}
for r in records:
    counts[r["verdict"]] = counts.get(r["verdict"], 0) + 1
disp.setdefault("correctionRounds", []).append({
    "round": ROUND,
    "phase": 5,
    "agent": "J",
    "session": "fresh session; no reasoning inherited from the reinvestigator (R) or from J's round 0 session",
    "reinvestigationDoc": ".agents/tasks/rova-full-stack-audit/review/round-1/REINVESTIGATION.md",
    "worktreeHead": "42c2df7",
    "snapshotSha": SHA,
    "method": "Each routed finding (and FINDING-1024, changed as a consequence) was re-read in its owner's findings file, its round-1 revisionHistory entry checked for the previous values, and every changed claim compared with source at the snapshot. No new tests were run; R's records TEST-6000 to TEST-6005 and B's junit output were read as evidence.",
    "counts": {
        "reviewed": len(records),
        "routedInRound0": sum(1 for r in records if r["routedInRound0"]),
        "verdicts": counts,
        "routedToRound2": 0,
        "newMissedFindings": 1,
    },
    "records": records,
    "newMissedFindings": ["FINDING-5502"],
})

disp_path.write_text(json.dumps(disp, indent=1, ensure_ascii=False) + "\n")

mf_path = TMP / "review/missed_findings.json"
mf = json.load(open(mf_path))
assert all(m["id"] != "FINDING-5502" for m in mf["findings"])
mf["findings"].append(missed_5502)
mf_path.write_text(json.dumps(mf, indent=1, ensure_ascii=False) + "\n")

(TMP / "review/review-gate.json").write_text(json.dumps({
    "verdict": "APPROVED",
    "findings": [],
    "reviewDoc": str(AUD / "12-review/INDEPENDENT_REVIEW.md"),
}, indent=1, ensure_ascii=False) + "\n")

print(json.dumps(disp["correctionRounds"][-1]["counts"], indent=1))
