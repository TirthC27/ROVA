# Implementation roadmap

Agent K, part 2. Audit base `main` at `63bcb0e`, audit date 2026-12-31 (sandbox clock). This is a plan. Nothing in it has
been built, seeded, merged or deployed, and no provider was called. It consolidates reports `00` to `10` after the
independent review (`11-review/REVIEW_VERDICT.md`, final verdict APPROVED). Evidence classes are those of the source
reports and section 24 of the task brief.

Detail files:

| File | Content |
|---|---|
| `12-roadmap/TASK_BACKLOG.md` | Every task with dependencies, evidence and acceptance checks |
| `12-roadmap/SEQUENCE_AND_GATES.md` | Milestones, parallel tracks, launch criteria, what moves each readiness area |
| `12-roadmap/DECISIONS_AND_APPROVALS.md` | Choices only the owner can make |
| `12-roadmap/POST_LAUNCH_DEFERRALS.md` | What waits, and what would bring it back |

Handoffs for other sessions are in `13-handoffs/`.

## 1. Starting point

* 4,231 Maharashtra and 1,130 Bengaluru-city records exist as unreviewed OpenStreetMap records. None is curated, has a
  photo or a description, or has a BestTime mapping. VERIFIED.
* The recommended first footprint is Scenario A: 54 destinations in South Mumbai, Bandra-Juhu, Central Bengaluru and
  Lalbagh-Basavanagudi-Jayanagar. 51 are existing records and 3 are new street records that need approval. The selection
  is HYPOTHESIS; the counts are VERIFIED.
* The current architecture (FastAPI, PostgreSQL with PostGIS, the existing job queue and BestTime ledger) is enough for
  this launch. No new infrastructure is needed. The work is curation, a publication filter, a content import path,
  several correctness fixes and paid-call protection.

## 2. What must happen first

### 2.1 Owner actions that block engineering or have a date

| Id | Action | Why it is first |
|---|---|---|
| P1, P2 | Confirm Scenario A, and say whether a curated list exists outside GitHub | An owner's list takes precedence over this shortlist |
| P3, D1 | Choose how a selected set is published (a curation table is recommended) | Blocks T03 and T04 |
| P10, R1 | Decide whether the launch build keeps background location; file the Google Play fine-location declaration | The declaration is mandatory from 2027-01-27, four weeks after this audit (a 60-day extension can be requested) |
| P19, R2 | Approve or refuse the BestTime validation (core cap 36 forecast credits) and send the BestTime clarification e-mail | Coverage and the permission to share one observation between users are both unanswered |

Ids `D` and `P` are those of `UNRESOLVED_DECISIONS.md`; `R` ids and the full order are in
`12-roadmap/DECISIONS_AND_APPROVALS.md`.

### 2.2 Implementation tasks, in order

| Order | Task | Fixes | Depends on |
|---:|---|---|---|
| 1 | **T01** Integrate the stacked backend branches (PRs #11, #13, #14, #15) into `main`, keeping `main`'s newer Android code | BT-008, LOC-012; later tasks edit the same files | Integration owner |
| 2 | **T02** Restore the canonical catalogue dump into a non-production database and register the three editorial data sources | Stable destination ids for everything that follows | Access to the dump |
| 3 | **T03** Publication allow-list, launch areas and editorial overrides, filtered on every read path | No way to publish a selected set | P3, T01 |
| 4 | **T04** Import command with dry run, apply, verify and rollback; pilot 10 records | No write path for content | T02, T03 |
| 5 | **T07** Serve unreviewed OpenStreetMap hours as unknown | FINDING-1006 | T01, owner decision |
| 6 | **T08** Show published destinations on Explore | FINDING-510 | T03 |
| 7 | **T09** Quiet Nearby correctness: same-place suppression, distance labels, comparison rule, wording, unverified banner | FINDING-3501, 3500, 1004; CI-06; UX-05 | T01, T03 |
| 8 | **T10** Supported areas in the picker, alias search, outside-area state | UX-08, CAT-04 | T03 |
| 9 | **T11** Paid-call readiness: curated-only paid calls, scheduled typical-week refresh, sized limits | COST-03, COST-05, BT-002 | T01, T03, budget (P18) |
| 10 | **T13** Featured place without community favourites, and the other crowd-state screens | UX-02, UX-03, UX-06 | **T09 and T11** |

Two tracks run in parallel from the start: **T06** content production for wave A (27 to 108 people-hours, ESTIMATED at
0.5 to 2 hours a destination; measure the first 10) and, if approved, **T12** the controlled BestTime validation, which
needs only T02.

T13 comes after T09 and T11 for a reason. Today Quiet Nearby cannot spend credits at launch because it has no featured
place (J-28). Adding one turns on the paid path on screen load, and in the current ranking 52 of 153 first enrichment
targets for wave A are unusable (SIMULATED).

## 3. What must be true before a public launch

1. Only reviewed, published records are visible in the four clusters.
2. Each has a reviewed name and category, a checked point or boundary, one record per place, a description and at least
   one licensed, credited photo.
3. No unreviewed opening hours are labelled verified.
4. Explore lists destinations. The area picker resolves "Mumbai", "Bombay", "Bengaluru" and "Bangalore" to supported
   areas, and users outside them are told so.
5. Missing crowd data reads as missing. No "quieter" wording without comparable evidence.
6. Each destination has 3 published destinations within 5 km or an explicit "no similar place" state (threshold
   HYPOTHESIS).
7. Paid calls are limited to published destinations, limits are sized to an approved budget, and the protections from
   T01 are in place.
8. Release blockers in `docs/BLOCKERS.md` (hosting, live data loading, BestTime terms, location disclosure, device
   testing) are closed by their owners or the feature they block is left out of the release.

If BestTime coverage proves poor, wave A can still ship as destination discovery with honest "no crowd data", but it
could not then claim to answer "how crowded is it?". That is the owner's call (P9).

## 4. What can wait until after launch

| Item | Bring it back when |
|---|---|
| Wave B (Pune, Lonavala-Khandala, Indiranagar-Ulsoor, Malleshwaram-Sankey, suburbs, Elephanta) | Wave A criteria hold, content hours are measured, a closure rule exists for Lonavala |
| Wave C and Bengaluru excursions | Demand and crowd-coverage evidence; excursions need separate approval |
| Venue presence display, first-party trends, any blend with BestTime | Gates G1 to G8 in `05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md` section 6 |
| Proactive polling of live data (strategies C, D, E) | Request metrics show which venues are hot |
| Travel-time routing, visitor redistribution, cafés and restaurants as records | A separate product decision |
| Parent and child model, accessibility, entry fees, boundary index, third photo size | A launch surface needs them |
| Redis, Kafka, Celery, separate services | Measured load shows PostgreSQL cannot cope; none does in the model |
| Hidden Gems | Stays deferred by instruction |

Detail: `12-roadmap/POST_LAUNCH_DEFERRALS.md`.

## 5. Dependencies on other sessions

| Session | What it must resolve | Handoff |
|---|---|---|
| Full-stack integration audit | Branch integration, FINDING-510, 524, 1004, 1006, 3500, 3501, 4000, contract changes, publication filter on every read path | `13-handoffs/FULL_STACK_INTEGRATION_HANDOFF.md` |
| Community content | Profiles and posts that point only at published ids; seeded accounts kept out of "Nearby Favourites"; photo licences | `13-handoffs/COMMUNITY_CONTENT_HANDOFF.md` |
| Database seeding | Restore, import, curation, verification, provider validation | `13-handoffs/DATABASE_SEEDING_HANDOFF.md` |
| Local Kiro | Device and database tests, local files and configuration | `13-handoffs/LOCAL_KIRO_HANDOFF.md` |

## 6. Unresolved and uncertain

The review left these open. This roadmap does not settle them.

| Id | Disagreement | How the roadmap treats it |
|---|---|---|
| D1 | Whether a schema change is required before seeding (configured id list, or a publication table) | T03 needs a read-path change either way; the owner chooses (P3) |
| D2 | BestTime coverage of major temples: "Likely" (Agent C) or "Mixed" (Agent B); the reviewer says "Uncertain" | Treated as uncertain until T12 |
| D3 | 20 km city-coast and 30 km excursion radii | Use only with a travel gate and a user-distance cap, both unbuilt. Not a default |
| D4 | LOC-005 severity: critical (Agent D), or background location high and conditional plus a dated medium compliance task (reviewer) | P10 and R1 carry the two parts |
| D5 | CAT-03 (lists dominated by parks): P1 (Agent A) or P2 (reviewer) | Unresolved. T03 removes uncurated parks from launch lists under either rating |

Evidence gaps: the location fixture check (920 checks, 0 failures) has no retained log (J-34); the Bengaluru city boundary
rests on a 0.7 % area match with a news report (J-35, affects only excursion classification); the exchange rate of
₹93.64 per USD is from a secondary source (J-36, confirm with FBIL before any purchase).

**Before any push of this branch:** ten withheld private-home names remain in its history (commits `4858c61` to
`ab9dbb4`). The integration owner decides what to do. Rewriting history is destructive and was not done.
