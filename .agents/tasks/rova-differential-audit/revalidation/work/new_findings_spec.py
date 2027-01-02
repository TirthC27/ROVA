"""Final new findings (differential range FINDING-7000..7499): deduplicated from investigation candidates.

Text fields are taken from the base candidate; enum fields are normalised to the shared schema
(00-preflight/SHARED_AUDIT_SPECIFICATION.md section 4). Merged candidates contribute observations,
paths, line numbers, symbols, tests and acceptance criteria.
"""

# id -> spec
SPECS = [
    {
        "id": "FINDING-7000", "base": "NEW-A-003", "merged": [],
        "severity": "P1", "owner": "product-owner", "complexity": "M",
        "affectedFeature": ["FEAT-003", "FEAT-2014", "FEAT-004"], "affectedJourney": ["S17-01", "JOURNEY-2025"],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": True,
        "baselines": ["A", "B"], "stash_dependent": False,
        "confidence": "HIGH CONFIDENCE", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": ["FINDING-502", "FINDING-503", "FINDING-1018", "TEST-A-05"],
        "addObserved": " Revalidation (this step): https://its-rova.app/terms fetched read-only on 2027-01-01; section 2.1 requires users to be 18 or older to create an account and section 2.4 states 'When you create an account in the app, we will ask you to accept these Terms and confirm that you are 18 or older ... We keep a record of the version you accepted and when.' git grep on 63bcb0e and 68cbe70 finds no Terms-acceptance or Terms-version field outside the Creator Programme (creators/router.py accepted_terms_version) and no acceptance step in android/feature/auth, setup or onboarding. Repository source for the same text (revalidation round 1, review note N2): git show cab2a85:rova-landing/content/legal/terms.md (version 2.0, effective 26 December 2026), line 70 (section 2.1, 18 and over) and line 76 (section 2.4, acceptance by the user's own action and a record of the accepted version and time). cab2a85 is in main's history, but 9302111 removed rova-landing/ from it, so the file does not exist on 63bcb0e.",
        "extraRevisions": [{"round": 1, "by": "revalidation", "change": "added the repository citation cab2a85:rova-landing/content/legal/terms.md lines 70 and 76 to observedBehaviour",
                            "reason": "review round 1, non-blocking note N2; severity, blocker status and stash flag unchanged"}],
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7001", "base": "NEW-A-001", "merged": [],
        "severity": "P2", "owner": "android", "complexity": "S",
        "affectedFeature": ["FEAT-2008", "FEAT-012", "FEAT-009", "FEAT-010", "FEAT-015", "FEAT-016", "FEAT-014"],
        "affectedJourney": ["S17-18", "S17-21"],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": ["FINDING-515", "FINDING-4512"],
        "addObserved": " Revalidation (this step): git diff 21b66d1 63bcb0e -- android/core/ui/src/main/kotlin/com/rova/core/ui/UiStateContent.kt removes the isStale branch and staleText(); git grep finds no Kotlin reference to rova_ui_stale or rova_ui_stale_as_of on 63bcb0e.",
        "tags": {"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7002", "base": "NEW-A-002", "merged": [],
        "severity": "P2", "owner": "android", "complexity": "S",
        "affectedFeature": ["FEAT-009", "FEAT-010", "FEAT-001"], "affectedJourney": ["S17-14", "S17-24"],
        "blocksSeeding": "UNKNOWN", "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": ["FINDING-525", "FINDING-1502", "FINDING-1504"],
        "addObserved": " Revalidation (this step): ContributionCards.kt:158 on 63bcb0e replaces Regex('(?i)\\s*\\((demo|simulated)\\)') unconditionally; backend/app/demo/seed.py:114-116 names demo accounts 'Asha (demo)', 'Rohan (demo)', 'Tirth (demo)'. Relation to FINDING-525: 525 covers demo-build wording; this finding is the unconditional stripping in community cards in every build, which matters for the Workflow 2 rule that synthetic or editorial accounts are not presented as genuine travellers.",
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7003", "base": "NEW-F-001", "merged": ["NEW-C-003"],
        "severity": "P2", "owner": "product-owner", "complexity": "S",
        "affectedFeature": ["FEAT-021"], "affectedJourney": ["JOURNEY-2035"],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": True,
        "stash_note": "Under b9abaf9's backend (both handles required, platform-specific patterns, contract 0.4.0) the Android form would match the server and this finding would not exist; that backend is historical and not authoritative (Addendum 1).",
        "confidence": "CONFIRMED", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": [],
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7004", "base": "NEW-C-001", "merged": ["NEW-A-006", "NEW-B-002"],
        "severity": "P2", "owner": "android", "complexity": "M",
        "affectedFeature": ["FEAT-2007"], "affectedJourney": ["JOURNEY-2041"],
        "blocksSeeding": False, "blocksIntegration": True, "blocksLaunch": False,
        "baselines": ["B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "RUNTIME VERIFIED",
        "extraDependencies": ["FINDING-4501", "FINDING-4500"],
        "addObserved": " Revalidation (this step): git grep on 63bcb0e finds 0 occurrences of consent_generation/consentGeneration under android/; 7 android files on 0159176 contain it; 0159176 backend/app/domains/crowds/presence.py:84 sets obsolete = (event.consent_generation or 1) != authorization.consent_generation and answers 'stale'.",
        "tags": {"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7005", "base": "NEW-B-001", "merged": ["NEW-C-002"],
        "severity": "P2", "owner": "android", "complexity": "S",
        "affectedFeature": ["FEAT-006"], "affectedJourney": [],
        "blocksSeeding": False, "blocksIntegration": True, "blocksLaunch": False,
        "baselines": ["B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "AUTOMATED TEST VERIFIED",
        "extraDependencies": ["FINDING-523", "FINDING-7004"],
        "addObserved": " Revalidation (this step): android/contract/CONTRACT_PIN reads version=0.12.0 sha256=4a1a37e3... on 0159176, a3d7320 and 68cbe70, while contracts/openapi.yaml is 0.13.0 (a12f1bb1) on a3d7320 and 0.14.0 (a7aabd87) on 68cbe70; git merge-tree --write-tree --name-only 63bcb0e 68cbe70 exits 0 with no conflicted file.",
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7006", "base": "NEW-A-005", "merged": [],
        "severity": "P3", "owner": "android", "complexity": "S",
        "affectedFeature": ["FEAT-001"], "affectedJourney": [],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": ["FINDING-2505"],
        "addObserved": " Revalidation (this step): RovaBuild.kt:19 on 63bcb0e cites docs/android/performance/MINSDK33_ADR_AMENDMENT.md, which git cat-file reports absent on 63bcb0e and present on b9abaf9; docs/android/ENVIRONMENT_SETUP.md:26 and LANE_BRIEF.md:36 still state minSdk 26.",
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7007", "base": "NEW-E-001", "merged": [],
        "severity": "P3", "owner": "backend", "complexity": "S",
        "affectedFeature": ["FEAT-006", "FEAT-012"], "affectedJourney": ["S17-07", "S17-08"],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": False,
        "confidence": "HIGH CONFIDENCE", "verificationStatus": "STATICALLY VERIFIED",
        "extraDependencies": ["FINDING-4000", "FINDING-4003"],
        "tags": {"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7008", "base": "NEW-F-003", "merged": [],
        "severity": "P3", "owner": "backend", "complexity": "S",
        "affectedFeature": ["FEAT-021"], "affectedJourney": ["JOURNEY-2035"],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["A", "B"], "stash_dependent": True,
        "stash_note": "b9abaf9's backend uses per-platform patterns, so cross-platform links would be rejected there (F); historical only.",
        "confidence": "CONFIRMED", "verificationStatus": "RUNTIME VERIFIED",
        "extraDependencies": ["FINDING-7003"],
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7009", "base": "NEW-D-001", "merged": [],
        "severity": "P3", "owner": "backend", "complexity": "S",
        "affectedFeature": ["FEAT-006", "FEAT-012"], "affectedJourney": [],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "RUNTIME VERIFIED",
        "extraDependencies": [],
        "tags": {"crowd": True, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
    {
        "id": "FINDING-7010", "base": "NEW-D-002", "merged": [],
        "severity": "P3", "owner": "database", "complexity": "S",
        "affectedFeature": ["FEAT-006"], "affectedJourney": [],
        "blocksSeeding": False, "blocksIntegration": False, "blocksLaunch": False,
        "baselines": ["B"], "stash_dependent": False,
        "confidence": "CONFIRMED", "verificationStatus": "RUNTIME VERIFIED",
        "extraDependencies": [],
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
    },
]

MERGED_INTO_BASELINE = {
    "NEW-A-004": ("FINDING-1501", "Same defect (photos stay publicly downloadable after deletion or detachment); the new facts (cab2a85 fix dropped by 9302111, new Android 'Remove photo' path, published Terms section 13.6) are recorded as evidence and rationale of FINDING-1501, which already blocks launch."),
    "NEW-F-002": ("FINDING-1009", "Same root cause (export column allow-list) and same acceptance criterion ('Export lists all user-linked data'); recorded as evidence of FINDING-1009."),
}

CANDIDATE_TO_FINAL = {}
for s in SPECS:
    CANDIDATE_TO_FINAL[s["base"]] = s["id"]
    for m in s["merged"]:
        CANDIDATE_TO_FINAL[m] = s["id"]
for k, (v, _) in MERGED_INTO_BASELINE.items():
    CANDIDATE_TO_FINAL[k] = v
