# Review verdict (Agent J, Phase 4, round 0)

**Verdict: CHANGES REQUESTED.** Seven items go to their owners for one targeted correction round (spec §25). Gate file: `.agents/tasks/rova-full-stack-audit/review/review-gate.json`.

This verdict is about the quality of the audit, not about whether ROVA is ready for production (§25).

## Why not approved

The audit's evidence is strong: every P1 was confirmed in source, the three runtime P1 defects reproduced in J's own probe, and no finding was rejected. Seven records still need correcting before consolidation, because K would otherwise carry a wrong statement, a fix that misleads users or spends credits, or a wrong severity into the roadmap:

| # | Finding | Owner | Verdict | Required correction (short) |
|---|---|---|---|---|
| 1 | FINDING-504 | A | PARTIALLY ACCEPTED | Reframe to the code-entry and card-audience gap. Approved scope makes referral codes creator-only, so a user-to-user referral flow is a product-owner option, not the fix. Link 2002, 1024, 507, 5500 |
| 2 | FINDING-508 | A | PARTIALLY ACCEPTED | "Labelled editorial content within today's model" is not possible: Android shows "Anonymous traveller · Visited <date>" and footprints must be location-verified. Require API provenance and an Android label first |
| 3 | FINDING-1002 | B | PARTIALLY ACCEPTED | Replace "lists only read caches…": Quiet Nearby with a hero spends up to 12 credits per origin per hour; without a hero it never looks up. Budget advice must include this |
| 4 | FINDING-1503 | C | PARTIALLY ACCEPTED | The provenance column alone would present editorial items as traveller visits. Add provenance in the DTOs and Android labelling to the resolution and acceptance criteria |
| 5 | FINDING-3500 | G | RECLASSIFIED P2 → P1 | Incorrect distance on the quieter-alternative cards (§23 "incorrect destination info"); FINDING-3001's fallback hero would make it universal |
| 6 | FINDING-4516 | I | RECLASSIFIED P3 → P2 | Silent deletion of unsynced user changes on logout or expiry is data loss, not cleanup |
| 7 | FINDING-5500 | B | MISSED | Referral conversion requires a verified paid purchase that live cannot make; confirm, record and link to 1024 |

Full reasons, evidence and line references: `DISPUTED_FINDINGS.json`, `INDEPENDENT_REVIEW.md` §4 to §6, `MISSED_FINDINGS.md`.

## Handled without reinvestigation (by K in Phase 6)

- **Duplicates.** 18 duplicates, 10 of them among P1, are mapped to canonical IDs, with the canonical severity to use (1008 → 1501 at P1; 511 → 3001 at P1).
- **Product decision.** FINDING-5501 (Plus at launch) goes to `UNRESOLVED_DECISIONS.md`.
- **Fix-risk notes** for accepted findings (`INDEPENDENT_REVIEW.md` §6). The most important: load any FINDING-3001 fallback hero with `fetch=cache` until a launch BestTime budget is approved, and fix FINDING-3500 first.

## What approval in round 1 requires

For items 1 to 7: the owner revises the record and appends to `revisionHistory`, keeping the original text in history; or the owner rebuts with source evidence. A reclassification is resolved when the owner either adopts the new severity or gives a reason tied to §23 likelihood and impact. FINDING-5500 is resolved when it is recorded (or merged into FINDING-1024 with its evidence) and linked. No new runtime test is required for any item. All seven are statically verifiable, and the runtime facts they rely on are already in TEST-2506, TEST-3502, TEST-3512 and TEST-5500 to TEST-5502.

## Counts

| | |
|---|---|
| P0 / P1 in audit | 0 / 32 |
| P1 verified against source | 32 (ACCEPTED 18, PARTIALLY ACCEPTED 4, DUPLICATE 10) |
| P2/P3 sampled | 42 of 114 (ACCEPTED 32, DUPLICATE 8, RECLASSIFIED 2) |
| REJECTED / NEEDS MORE EVIDENCE | 0 / 0 |
| Missed findings | 2 |
| J tests | TEST-5500 to TEST-5503, all reproduced the defect (FAIL) |
| Correction round | 0 of 2 used (`correction_rounds.json`) |
