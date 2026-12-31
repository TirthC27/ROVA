# Missed findings (Agent J, Phase 4, round 0)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. IDs are from J's range (5500 to 5999). Full records, with all 29 fields of the shared schema plus `tags`, `revisionHistory` and J's routing note, are at the end of this file and in `DISPUTED_FINDINGS.json` (`missedFindings`). Both findings are statically verified only.

| ID | Severity | Title | Routed to | Phase 5? |
|---|---|---|---|---|
| FINDING-5500 | P2 | Verified referrals cannot convert in live: conversion requires a verified paid Play purchase, which the live build cannot make | B (owner of the creator and billing backend audit) | Yes, in `review-gate.json` |
| FINDING-5501 | P2 | Product decision: ROVA Plus has no launch-ready benefit, because both non-deferred Plus benefits are unavailable in live | K, for `UNRESOLVED_DECISIONS.md` | No; it consolidates existing findings and needs no new investigation |

## FINDING-5500: referral conversion depends on billing

The referral journey has three independent blocks, and the audit recorded only two:

1. No code can be issued: applications are refused until terms are published (FINDING-1024, B-17).
2. No code can be entered (FINDING-2002).
3. **(new) No attribution can convert.** An attribution created by `attach_referral` (`backend/app/domains/creators/service.py:170-201`) becomes `converted`, and the creator earns 10 points, only in `on_purchase_paid` (`:204-224`). That function is called from `backend/app/domains/billing/service.py:398` and `:429` after a verified paid purchase. The draft creator terms define a verified referral the same way (`docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:26-28`). The live app cannot make a purchase (`LiveBindingsModule.kt:33-57`, FINDING-507).

The user-visible symptom is already counted by FINDING-2002 (P1), so this finding is P2. Its purpose is roadmap order: the FINDING-2002 fix must not be planned as if it made referrals work.

## FINDING-5501: Plus at launch

The approved Plus benefits are Hidden Gems, advanced 3D terrain and future crowd predictions (`ROVA_UI/KIRO_LOCAL.md:43`; `PlusViewModels.kt:36`; entitlement flags at `backend/app/domains/billing/service.py:147`).

- 3D terrain is not built (FINDING-506).
- Crowd predictions cannot be produced (FINDING-1003).
- Hidden Gems is **UNDER DEVELOPMENT, INTENTIONALLY DEFERRED** (§31.1). It is named here only so that it can be excluded: it is not assessed as a defect, not counted as a blocker and not proposed for the roadmap.

No finding states the combined consequence. Once billing works, a Plus or Trip Pass purchase would deliver neither of the two non-deferred benefits. That calls for one product-owner decision: sell Plus at launch, or keep purchase entry points hidden until a benefit ships.

## Candidates examined and not filed

| Candidate | Why not filed |
|---|---|
| A single `inappropriate_photo` flag hides a footprint photo immediately (`engagement/router.py:584-586`) | Safety-first design. Flags are de-duplicated per user (primary key `footprint_id, user_id`); full auto-hide needs 3 users |
| Admin routes without role checks | None found: all 30 `/internal/admin` routes take `AdminUser` or `ReviewerUser` |
| `favourite_counts` counts saves by suspended accounts (`discovery/service.py:447-469`) | Very low impact; suspended accounts are rare and the cohort threshold is a privacy floor, not a quality signal |
| minSdk 26 in the snapshot vs 33 in the brief | Already recorded by P0 as a product-owner decision (`00-preflight/REPOSITORY_SNAPSHOT.md:93`); not a defect |
| Without a hero, Quiet Nearby never triggers live lookups, so alternatives stay unverified even with BestTime enabled | Real, but it corrects FINDING-1002, so J routed it there rather than filing a duplicate |
| Backup of tokens or caches to the cloud | Not an issue: `data_extraction_rules.xml` excludes token files (I, `AUTHENTICATION_AUDIT.md:48`) |

## Full records

```json
[
 {
  "id": "FINDING-5500",
  "title": "Verified referrals cannot convert in live: conversion requires a verified paid Play purchase, which the live build cannot make",
  "affectedFeature": [
   "FEAT-2009",
   "FEAT-021",
   "FEAT-2017",
   "FEAT-019"
  ],
  "affectedJourney": [
   "JOURNEY-2016",
   "S17-16"
  ],
  "layer": [
   "backend-service",
   "android-logic",
   "external-provider"
  ],
  "severity": "P2",
  "confidence": "HIGH CONFIDENCE",
  "verificationStatus": "STATICALLY VERIFIED",
  "paths": [
   "backend/app/domains/creators/service.py",
   "backend/app/domains/billing/service.py",
   "android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt",
   "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md"
  ],
  "lineNumbers": [
   {
    "path": "backend/app/domains/creators/service.py",
    "start": 170,
    "end": 224
   },
   {
    "path": "backend/app/domains/billing/service.py",
    "start": 398,
    "end": 398
   },
   {
    "path": "backend/app/domains/billing/service.py",
    "start": 429,
    "end": 429
   },
   {
    "path": "android/app/src/live/kotlin/com/rova/app/live/LiveBindingsModule.kt",
    "start": 33,
    "end": 57
   },
   {
    "path": "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md",
    "start": 26,
    "end": 28
   }
  ],
  "symbol": [
   "attach_referral",
   "on_purchase_paid",
   "LiveUnconfiguredBillingChannel"
  ],
  "expectedBehaviour": "Per the approved creator rules (ROVA_UI/KIRO_LOCAL.md:50) a creator earns 10 points per verified referral, and creators progress towards the 2,500-subscriber reward.",
  "observedBehaviour": "A referral attribution is created in status 'joined' when a referred user applies a code before any paid purchase (attach_referral, creators/service.py:170-201). It becomes 'converted' and awards REFERRAL_POINTS only in on_purchase_paid, called from billing/service.py:398 and :429 after a verified paid purchase (creators/service.py:204-224). The live flavour binds LiveUnconfiguredBillingChannel, which returns NotConfigured for every query and purchase (LiveBindingsModule.kt:33-57, FINDING-507), and backend Play verification is unconfigured (B-02, FINDING-1018). So even after the code-entry screen of FINDING-2002 is built and terms are published (FINDING-1024), no referral can convert, no referral points can be earned, and the 2,500 threshold cannot move. Static analysis only; not run.",
  "rootCause": "Referral conversion is defined as a paid conversion, and paid conversion depends on Google Play Billing, which is not integrated in live.",
  "userImpact": "Creators see a referral dashboard and a '10 ROVA Points per verified referral' promise that stays at 0 at launch. This adds no new user-visible symptom beyond FINDING-2002 (P1); it is recorded so the roadmap does not treat the FINDING-2002 fix as sufficient.",
  "technicalImpact": "Roadmap dependency: the referral journey needs three fixes to work: code entry (FINDING-2002), published programme terms (FINDING-1024, B-17) and Play Billing (FINDING-507, B-02).",
  "dataIntegrityImpact": "NONE (attributions stay 'joined'; nothing is miscounted).",
  "performanceImpact": "NONE",
  "infraCostImpact": "NONE",
  "dependencies": [
   "FINDING-2002",
   "FINDING-1024",
   "FINDING-507",
   "FINDING-1018",
   "FINDING-504"
  ],
  "recommendedResolution": "Sequence the referral work after or together with Play Billing. Until then, either hide referral points from creator surfaces or state that points are credited when a referred user's paid subscription is verified. Do not change the conversion rule without a product decision.",
  "alternativeResolution": "Product owner redefines a verified referral (for example a verified sign-up) for launch. This is a business-rule change with fraud implications; it needs explicit approval.",
  "recommendedOwner": "product-owner",
  "regressionTests": [
   "Backend: an attribution stays 'joined' until a verified paid purchase, then converts once (existing creator tests)",
   "Android live: creator dashboard copy matches the billing state"
  ],
  "acceptanceCriteria": [
   "The roadmap lists FINDING-507 as a prerequisite of FINDING-2002",
   "No creator-facing copy promises points that cannot be earned in the shipped configuration"
  ],
  "complexity": "S",
  "blocksSeeding": false,
  "blocksIntegration": false,
  "blocksLaunch": "UNKNOWN",
  "tags": {
   "crowd": false,
   "hiddenGems": false,
   "launchScope": "LAUNCH"
  },
  "revisionHistory": [
   {
    "round": 0,
    "by": "J",
    "change": "created",
    "reason": "Missed by A, B and D: their referral findings cover code issuance and entry but not the paid-conversion dependency."
   }
  ],
  "reviewRouting": "B: confirm against creators/service.py and billing/service.py, record it in BACKEND_FINDINGS.json (keep the ID) or state why it belongs in FINDING-1024, and add it to the dependencies of FINDING-1024."
 },
 {
  "id": "FINDING-5501",
  "title": "Product decision: ROVA Plus has no launch-ready benefit, because both non-deferred Plus benefits are unavailable in live",
  "affectedFeature": [
   "FEAT-019",
   "FEAT-020",
   "FEAT-013",
   "FEAT-2018"
  ],
  "affectedJourney": [],
  "layer": [
   "android-ui",
   "backend-service",
   "docs"
  ],
  "severity": "P2",
  "confidence": "HIGH CONFIDENCE",
  "verificationStatus": "STATICALLY VERIFIED",
  "paths": [
   "ROVA_UI/KIRO_LOCAL.md",
   "android/feature/plus/src/main/kotlin/com/rova/feature/plus/PlusViewModels.kt",
   "backend/app/domains/billing/service.py"
  ],
  "lineNumbers": [
   {
    "path": "ROVA_UI/KIRO_LOCAL.md",
    "start": 43,
    "end": 43
   },
   {
    "path": "android/feature/plus/src/main/kotlin/com/rova/feature/plus/PlusViewModels.kt",
    "start": 36,
    "end": 36
   },
   {
    "path": "backend/app/domains/billing/service.py",
    "start": 147,
    "end": 147
   }
  ],
  "symbol": [
   "PLUS_FEATURES",
   "Features(hidden_gems, terrain_3d, crowd_predictions)"
  ],
  "expectedBehaviour": "A paid tier sold at launch delivers at least one of its advertised benefits.",
  "observedBehaviour": "The approved Plus benefits are Hidden Gems, advanced 3D terrain and future crowd predictions (KIRO_LOCAL.md:43; PlusViewModels.kt:36; entitlement flags billing/service.py:147). 3D terrain is not built (FINDING-506). Crowd predictions cannot be produced without contributor history (FINDING-1003). Hidden Gems is UNDER DEVELOPMENT - INTENTIONALLY DEFERRED by product decision (spec section 31.1). That status is respected here: it is not assessed as a defect and not counted as a blocker. No finding states the combined consequence: once billing exists (FINDING-507), a Plus or Trip Pass purchase would deliver none of the two non-deferred benefits. Static analysis only.",
  "rootCause": "Each Plus benefit has an independent, already-recorded reason for being unavailable at launch; nobody consolidated them into one sell / do-not-sell decision.",
  "userImpact": "If Plus is sold at launch, paying users receive no working advertised benefit except the deferred Hidden Gems, which raises refund and trust risk. If it is not sold, the upgrade popups shown to free users are misleading.",
  "technicalImpact": "Decision input for the roadmap and for FINDING-506, FINDING-1003 and FINDING-507; no code change by itself.",
  "dataIntegrityImpact": "NONE",
  "performanceImpact": "NONE",
  "infraCostImpact": "NONE",
  "dependencies": [
   "FINDING-506",
   "FINDING-1003",
   "FINDING-507",
   "FINDING-2001",
   "FINDING-2000"
  ],
  "recommendedResolution": "Product owner records one decision in UNRESOLVED_DECISIONS: sell Plus at launch (and with which benefits and copy) or keep purchase entry points hidden until a benefit ships. Hidden Gems remains deferred either way (section 31.1).",
  "alternativeResolution": "NONE",
  "recommendedOwner": "product-owner",
  "regressionTests": [
   "Plus popups and entitlement flags list only benefits that work in the shipped configuration"
  ],
  "acceptanceCriteria": [
   "UNRESOLVED_DECISIONS.md contains the Plus-at-launch decision with its consequences"
  ],
  "complexity": "S",
  "blocksSeeding": false,
  "blocksIntegration": false,
  "blocksLaunch": "UNKNOWN",
  "tags": {
   "crowd": true,
   "hiddenGems": false,
   "launchScope": "LAUNCH"
  },
  "revisionHistory": [
   {
    "round": 0,
    "by": "J",
    "change": "created",
    "reason": "Cross-cutting consequence of FINDING-506 and FINDING-1003 not stated by any agent. Routed to K for UNRESOLVED_DECISIONS; needs no reinvestigation."
   }
  ],
  "reviewRouting": "K: carry into UNRESOLVED_DECISIONS.md and MASTER_FINDINGS.json; keep Hidden Gems excluded from readiness counts."
 }
]
```

## Correction round 1 (Agent J, Phase 5 re-review)

One more finding was found while re-verifying the FINDING-504 correction. It is in J's range and has all 29 fields of the shared schema plus `tags`, `revisionHistory` and the routing note. The full record is below, in `DISPUTED_FINDINGS.json` (`missedFindings`) and in `.agents/tasks/rova-full-stack-audit/review/missed_findings.json`.

| ID | Severity | Title | Routed to | Phase 5? |
|---|---|---|---|---|
| FINDING-5502 | P2 | Footprint points are promised to every user, but only active approved creators can earn them | K, next to FINDING-2003 / FINDING-504 (card-audience cluster) | No. The evidence is complete and no owner's claim is disputed |

### FINDING-5502: footprint points promised to non-creators

- The Explore Community Footprints card reads "Earn 1 ROVA Point per approved Footprint." It is rendered for every user (`android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt:287-295`, inside `CardGrid`, which has no audience condition; `android/feature/explore/src/main/res/values/strings.xml:12`).
- The Community Footprints screen shows `FootprintRewardsCard` to every user (`android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt:222`). Its caption is the hard-coded "1 FP per footprint" (`:289`).
- The backend awards a footprint point only to an active approved creator (`_maybe_award`, `backend/app/domains/engagement/router.py:199-205`; the docstring records "Owner decision 2026-12-17"). The draft terms say the same (`docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:24-25`).
- The repository test `test_footprint_points_for_creators_only_with_reversal` (`backend/tests/test_billing_creators.py:418-437`) asserts that a non-creator's verified footprint earns 0 points. It passed in B's full-suite run (TEST-1000, `TMP/B/pytest_junit.xml`).
- Creator applications are refused until the programme terms are published (FINDING-1024). In live, nobody can earn footprint points at launch.

01-frontend `MOCK_AND_PLACEHOLDER_AUDIT.md:40` and `:42` list both strings as copy, but no finding compares them with the award rule. The fix is Android copy only and stays within the approved rule. It should be decided together with the FINDING-2003 referral card. The Android display is static evidence (no SDK or device).

### Full record (round 1)

```json
[
 {
  "id": "FINDING-5502",
  "title": "Footprint points are promised to every user, but only active approved creators can earn them",
  "affectedFeature": [
   "FEAT-005",
   "FEAT-010",
   "FEAT-2017",
   "FEAT-021"
  ],
  "affectedJourney": [
   "S17-03",
   "S17-14",
   "JOURNEY-2032"
  ],
  "layer": [
   "android-ui",
   "backend-service"
  ],
  "severity": "P2",
  "confidence": "CONFIRMED",
  "verificationStatus": "STATICALLY VERIFIED",
  "paths": [
   "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt",
   "android/feature/explore/src/main/res/values/strings.xml",
   "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt",
   "backend/app/domains/engagement/router.py",
   "backend/tests/test_billing_creators.py",
   "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md"
  ],
  "lineNumbers": [
   {
    "path": "android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreScreen.kt",
    "start": 287,
    "end": 295
   },
   {
    "path": "android/feature/explore/src/main/res/values/strings.xml",
    "start": 12,
    "end": 12
   },
   {
    "path": "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt",
    "start": 222,
    "end": 222
   },
   {
    "path": "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintScreens.kt",
    "start": 289,
    "end": 289
   },
   {
    "path": "backend/app/domains/engagement/router.py",
    "start": 199,
    "end": 205
   },
   {
    "path": "backend/tests/test_billing_creators.py",
    "start": 418,
    "end": 437
   },
   {
    "path": "docs/CREATOR_PROGRAMME_TERMS_DRAFT.md",
    "start": 24,
    "end": 25
   }
  ],
  "symbol": [
   "CardGrid",
   "PointsCard",
   "explore_footprints_body",
   "FootprintRewardsCard",
   "_maybe_award"
  ],
  "expectedBehaviour": "Approved rule: footprint points are exclusive to active approved creators (owner decision 2026-12-17 in engagement/router.py:201; docs/CREATOR_PROGRAMME_TERMS_DRAFT.md:24-25). Surfaces that advertise footprint points are shown to, or worded for, users who can earn them.",
  "observedBehaviour": "Explore's Community Footprints card reads 'Earn 1 ROVA Point per approved Footprint.' and is rendered for every user (ExploreScreen.kt:287-295 in CardGrid, which has no audience condition; strings.xml:12). The Community Footprints screen shows FootprintRewardsCard to every user (FootprintScreens.kt:222) with the hard-coded caption '1 FP per footprint' (:289). The backend awards a footprint point only when the author is an active approved creator (_maybe_award, engagement/router.py:199-205). The repository test test_footprint_points_for_creators_only_with_reversal (test_billing_creators.py:418-437) asserts that a non-creator's verified footprint earns 0 points; it passed in B's full-suite run (TEST-1000). Creator applications are refused until programme terms are published (FINDING-1024), so in live no user can earn footprint points at launch. The Android display is static evidence (no SDK or device).",
  "rootCause": "The points copy on Explore and Community Footprints predates, or ignores, the 2026-12-17 decision that footprint points are creator-only; neither surface checks the creator status.",
  "userImpact": "Every non-creator who leaves a verified footprint expecting the advertised point sees a balance that stays at 0 FP, with no explanation. This is the footprint counterpart of the referral-card promise in FINDING-504 / FINDING-2003.",
  "technicalImpact": "Android copy and the backend award rule disagree; no API field tells the client whether the user can earn points.",
  "dataIntegrityImpact": "NONE (the ledger is correct; only the promise is wrong).",
  "performanceImpact": "NONE",
  "infraCostImpact": "NONE",
  "dependencies": [
   "FINDING-504",
   "FINDING-2003",
   "FINDING-1024",
   "TEST-1000"
  ],
  "recommendedResolution": "Android copy only, within the approved rule: show the points line on the Explore Community Footprints card and on FootprintRewardsCard only to active creators (the client already loads the creator overview for the Creator Programme), or reword both so they promise no points to non-creators. Decide the wording together with the FINDING-2003 referral card.",
  "alternativeResolution": "Product owner reverses the 2026-12-17 decision and lets every user earn footprint points. This changes the reward economics and needs explicit approval.",
  "recommendedOwner": "android",
  "regressionTests": [
   "Android UI test: a signed-in non-creator sees no footprint-points promise on Explore or Community Footprints",
   "Existing: tests/test_billing_creators.py::test_footprint_points_for_creators_only_with_reversal"
  ],
  "acceptanceCriteria": [
   "No surface promises footprint points to a user who cannot earn them",
   "An active creator still sees the footprint points line and balance"
  ],
  "complexity": "S",
  "blocksSeeding": false,
  "blocksIntegration": false,
  "blocksLaunch": "UNKNOWN",
  "tags": {
   "crowd": false,
   "hiddenGems": false,
   "launchScope": "LAUNCH"
  },
  "revisionHistory": [
   {
    "round": 1,
    "by": "J",
    "change": "created",
    "reason": "Found while re-verifying the FINDING-504 card-audience correction: the neighbouring Explore card makes the same creator-only promise for footprint points, and no agent filed it (MOCK_AND_PLACEHOLDER_AUDIT.md:40, :42 lists the strings only as copy). Evidence is complete (source plus a passing repository test), so it is routed to K for consolidation and needs no reinvestigation."
   }
  ],
  "reviewRouting": "K: carry into MASTER_FINDINGS.json next to FINDING-2003 / FINDING-504 (card-audience cluster); blocksLaunch follows the FINDING-2003 wording decision."
 }
]
```
