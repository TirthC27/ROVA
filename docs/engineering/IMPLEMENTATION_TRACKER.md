# ROVA implementation tracker

This is the working order for integration work. It preserves the S0–S9 sequence from `IMPLEMENTATION_HANDOFF_0.14.0.md` (PR #17, `docs/audit/full-stack-integration-differential/handoffs/`). Finding details and A/B status are in `FINDING_REGISTER.json`; sources are in `AUDIT_INDEX.md`.

**Status on 2027-01-01: no implementation step has started.** Nothing is merged, seeded or deployed.

Update this file in the same PR as the work. A step is DONE only when its gate passed on the integrated tree and the evidence (command, test names, ref) is recorded in the step's row.

## 1. Targets

- **Integration target:** backend contract **0.14.0**, which needs compatibility verification on a machine with the Android SDK. The backend stack is PR #11 → #13 → #14 → #15. Android base is `main` @ `63bcb0e`.
- **Sequencing rule:** minimum contract alignment and schema prerequisites (S1–S5, where they gate seeding) may precede initial content population (Workflow 2). General feature integration (the rest of S6 and the Workflow 3 backlog) waits for population.

## 2. Safeguards (checklist for every PR in S1–S5)

| # | Safeguard | Finding | Enforced at |
|---|---|---|---|
| G1 | Android `consent_generation` support (commit `c1483b4`, carried by #11) ships no later than any backend at 0.12.0+ reaching app users. No 0.12.0+ server serves app builds without it. | FINDING-7004 | S1 gate; deploy checklist |
| G2 | The Android re-pin to 0.14.0 (`android/contract/CONTRACT_PIN`, `ContractConformanceTest`) and `QuietAlternativeDto.primary_photo` are in the same change as #14+#15 | FINDING-7005 | S3 |
| G3 | #14 is never merged or deployed without #15 | FINDING-7010 | S3 |
| G4 | Only #15's corrected migration 0016 reaches a shared database. 0016 and 0017 are deployed together. | FINDING-7010 | S3; deploy checklist |
| G5 | New migrations start after the verified head. Run `alembic heads` on the integration branch (expected `0017`; `main` is `0013`). The next revision is `0018` with `down_revision = "0017"`, on one linear chain. | handoff §2 M-4 | S4, S5, seeding schema |
| G6 | FINDING-1501 covers both photo deletion (restore the `cab2a85` backend hunks, which apply cleanly to `68cbe70`) and consent revocation (new work) | FINDING-1501 | S4 |
| G7 | Merge commits only for #11, #13, #14, #15, in order. No squash. Never merge `b9abaf9`. | MERGE_SEQUENCE | S1–S3 |
| G8 | Deploy order: migrations → server → app. `FORWARDED_ALLOW_IPS` is set for the production proxy. | FINDING-1011 | S7 |
| G9 | No paid provider calls in tests. Keep the credit ledger, in-flight cap, shared circuit breaker and sign-in for paid demand. | FINDING-1010, BAA:F-27 | all |
| G10 | Do not regress Android performance work (ANDPERF entries). Rerun the Nothing Phone (3a) measurements for navigation, refresh or artwork changes. | ANDPERF | S6, S9 |
| G11 | Hidden Gems stays UNDER DEVELOPMENT — INTENTIONALLY DEFERRED | FINDING-536 | all |

## 3. Steps

| Step | Content | Findings | Depends on | Migrations | Gate | Status |
|---|---|---|---|---|---|---|
| S0 | Product decisions (section 5) | 7000, 503, 506, 4501, 1002, 1003, 3000, 509, 505, 507, 508, 1502, 1503, 3001 | — | — | Decisions written down | OPEN (partly decided; see section 5) |
| S1 | Integration branch off `main`. Merge #11 (merge commit). | 7004 (G1); resolves on B: 1000, 1010, 1011, 4506, 4511, 2507 | — | 0014 | Android `assembleDebug testDebugUnitTest :app:testDemoDebugUnitTest` on the merged tree; 7004 tests; backend `pytest` (609 passed on #11 in PR #17); `next_cursor` to the end on 4 lists | NOT STARTED |
| S2 | Merge #13 | — (connection lifecycle, paid-trigger counts) | S1 | 0015 | Backend pytest; ledger tests | NOT STARTED |
| S3 | Merge #14 and #15 together, plus the 7005 Android change | 7005, 7010; optional 2500/523 | S2 | 0016 (#15 version) + 0017 | `:core:network:verifyContractPin testDebugUnitTest`; 0.14.0 decode incl. gzip and ETag/304; 0016 re-run test; `upgrade head` on a populated copy; backend pytest (685 passed on #15 in PR #17) | NOT STARTED |
| S4 | Backend fixes on the integrated tree: 1501 part 1 → part 2 → 1001, one after another (shared `engagement/router.py`) | 1501, 1001 | S3 | 0018 only if 1501 part 2 needs it | Handoff §4.1, §4.2 tests | NOT STARTED |
| S5 | Terms acceptance and 18+ record; contract 0.15.0 and Android re-pin | 7000 (with 503) | S0 (D-T), S3 | next after the verified head | Handoff §4.3 tests | BLOCKED on decision D-T |
| S6 | Android blockers: 500, 539, 2002, 3500 can run in parallel (disjoint modules); 503 after 539 (shared `FootprintViewModels.kt`); 506 and 4501 after their decisions | 500, 539, 2002, 3500, 503, 506, 4501 | S3 | — | Handoff §4.4 tests; full Android unit run | NOT STARTED (506, 503, 4501 blocked on decisions) |
| S7 | Configuration and production | 509, 1018, 2015, 1002, 1003 | S0 | — | Staging `missing_configuration` empty; brand gate passes | BLOCKED on owner inputs |
| S8 | Photo and description enrichment as a seeding prerequisite (B0-1 to B0-3), then Workflow 2 seeding | 3000 (+ 1507, 1518, 3002; RDI:CAT-01, CAT-06) | S3; launch destination list | seeding schema (1502/1503/1504/1505) if chosen: after the verified head | 0 duplicate destinations; licensed photos; idempotent re-run | NOT STARTED |
| S9 | Workflow 4: end-to-end journeys, device validation on Nothing Phone (3a) | all | all | — | `docs/audit/full-stack-integration/14-handoffs/WORKFLOW_4_FINAL_VALIDATION.md` (PR #16) | NOT STARTED |

## 4. Launch blockers (Baseline B: 16)

All 16 are tracked. Baseline A has one more, FINDING-1000, which #11 resolves in S1.

| Finding | Subject | Step | Blocked on | Status |
|---|---|---|---|---|
| FINDING-7000 | Terms acceptance and 18+ record | S5 | D-T | OPEN |
| FINDING-1501 | Photos public after delete or revocation | S4 | — | OPEN |
| FINDING-1001 | `GET /footprints` 500 after deactivation | S4 | — | OPEN |
| FINDING-500 | Manual area cannot be cleared | S6 | sign-out rule | OPEN |
| FINDING-539 | Footprints cannot be reported | S6 | — | OPEN |
| FINDING-2002 | No referral-code entry | S6 | entry point | OPEN |
| FINDING-3500 | Alternative distance measured from the hero | S6 | — | OPEN |
| FINDING-503 | Consent version `pending-b13` | S6 | D8 policy text | OPEN |
| FINDING-506 | 3D terrain advertised in Plus | S6 | D4 | OPEN |
| FINDING-4501 | Background location declared | S6 | D9 / RDI P10 | OPEN |
| FINDING-509 | Live build configuration empty | S7 | D10 + values | OPEN |
| FINDING-1018 | Production not configured | S7 | owner | OPEN |
| FINDING-2015 | Placeholder launcher icon | S7 | brand masters | OPEN |
| FINDING-1002 | No current crowd reading by default | S7 | BestTime plan and budget (RDI P18, P19) | OPEN |
| FINDING-1003 | Plus predictions cannot be produced | S7 | D4 | OPEN |
| FINDING-3000 | No photos or descriptions in the launch catalogue | S8 | launch destination list (RDI P1–P3) | OPEN |

**Conditional blockers** (block launch unless a decision removes the feature), all still open on both baselines: 505 (push), 507 (billing), 508, 1502 and 1503 (community profiles and posts, seeding content model), 3001 (community-signal surfaces).

## 5. Product decisions

### Established (recorded 2027-01-01; not to be re-decided by engineering)

| Topic | Decision | Closes or narrows |
|---|---|---|
| Launch geography | Selected Maharashtra and Bengaluru destinations | Narrows FSIA D2 and FINDING-3002; the exact list is still open (RDI P1–P3) |
| Crowd intelligence | BestTime plus ROVA first-party location capabilities; no additional paid crowd providers | Narrows D3 and FINDING-1002; the plan and budget are still open |
| Hidden Gems | UNDER DEVELOPMENT — INTENTIONALLY DEFERRED | — |
| Android minSdk | 33 | Closes FSIA D11 (ADR-A003 text still says 26: FINDING-7006) |
| Sequencing | Initial content population precedes general feature integration; minimum contract alignment and schema prerequisites may precede it | — |
| Architecture | Keep FastAPI and PostgreSQL/PostGIS; keep the Android performance optimisations | — |
| Backend target | Contract 0.14.0 via #11 → #13 → #14 → #15, merge commits, not yet merged | Narrows D12 |

### Still required before the affected step

| # | Decision | Gates | Findings |
|---|---|---|---|
| D-T | Terms acceptance and age (18+) confirmation: keep the published requirement (and where in sign-up) or change the Terms | S5 | 7000 |
| D8 | Publish versioned Terms, Privacy, consent and venue-visit disclosure texts | S5, S6 | 503, 502 residual, 7000 |
| D4 | Sell ROVA Plus at launch? 3D terrain, predictions and billing | S6, S7 | 506, 1003, 507 |
| D9 / RDI P10 | Background location and venue presence in the launch release? | S6 | 4501, RDI:LOC-005 |
| D1 / RDI P17 | Initial content form: editorial destination content only, labelled editorial tips, or profiles and posts (new scope); how seeded accounts count | S8, Workflow 2 | 508, 1502, 1503, 1504, 3001 |
| RDI P1–P3, P5–P7 | Exact launch destinations (Scenario A 54 or A+B 113; Pune?); curated publication and how (D1 in RDI: config list vs curation table); religious sites; photo requirement; excursions | S8 | 3000, 3002, RDI:CAT-01–03 |
| RDI P18, P19 | BestTime plan and monthly budget; approve the 36-credit validation | S7 | 1002, RDI:BT-001, COST-01–04 |
| D5 | Push notifications: ship FCM or hide push and alerts | S6/S7 | 505, 1005 |
| D6 | Referral scope and where the code entry sits | S6 | 2002, 5500 |
| D10 | Sign-in mandatory (no guest mode)? Google client IDs | S7 | 509, ANDPERF:P1-14 |
| — | Whether sign-out clears the manually chosen area | S6 | 500 |
| — | FINDING-1501 part 2: revocation marks media `removed`, or visibility is checked when the photo is served | S4 | 1501 |
| — | FINDING-7003: does the creator application need one social handle or both? | S6 | 7003 |
| RDI P8, P12, P13, P15, P16 | Unreviewed-hours display; claim wording; Quiet Nearby candidate rule (ADR-B034); hero without community favourites; show destinations on Explore | Workflow 3 | 1006, 1004, 3501, 510, 3001 |

The full lists are in PR #16 `UNRESOLVED_DECISIONS.md` (D1–D12) and PR #18 `UNRESOLVED_DECISIONS.md` (P1–P21).
