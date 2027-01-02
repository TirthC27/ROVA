---
inclusion: always
---

# ROVA audit-driven development (mandatory for every implementation workflow)

ROVA audits exist to guide implementation and defect resolution. Treat them as working engineering references.
Tracking register: `docs/engineering/FINDING_REGISTER.json` (source of truth) and `docs/engineering/FINDING_REGISTER.md`
(summary). This file sets the rules; the register holds the state. Do not copy findings into this file.

## 1. Audit discovery (before changing existing functionality)

Before implementing, modifying, refactoring or optimising existing functionality, find and read the reports relevant
to the assigned work. Read only what is relevant; do not load every report.

1. Start with the register. Filter `findings` by affected files, layer, feature ID or keyword, and follow each
   record's `sourceDocument`, `aliases` and `relatedFindings`.
2. Search these locations on the working tree **and** on remote branches, since audits often live only on an
   unmerged branch:
   - `docs/audit/`, `docs/android/performance/`, `docs/handoff/`, `docs/validation/`, `docs/backend/performance/`
   - API contracts: `contracts/openapi.yaml`, `android/contract/CONTRACT_PIN`, `docs/backend/API_ROUTES.md`,
     `docs/INTEGRATION_MATRIX.md`
   - Architecture decisions: `docs/ARCHITECTURE_DECISIONS.md`, `docs/android/performance/ADR_AMENDMENTS.md`,
     `docs/android/performance/MINSDK33_ADR_AMENDMENT.md`
   - Roadmaps: `*/IMPLEMENTATION_ROADMAP.*`, `*/13-roadmap/`, `docs/android/performance/ROADMAP.md`, section H of
     `docs/audit/BACKEND_ARCHITECTURE_AUDIT_*.md`
   - Independent reviews: `*/12-review/`, `*INDEPENDENT_REVIEW*`, `*REVIEW*`, `.agents/tasks/*/review/`
   - Unresolved decisions: `*UNRESOLVED_DECISIONS*`, `*DISPUTED*`, `docs/BLOCKERS.md`,
     `docs/backend/INFRASTRUCTURE_COST_POLICY.md` section 11
3. Discover dynamically. Include any new audit directory. Useful commands:
   - `git fetch origin` then `git branch -r`
   - `git ls-tree -r --name-only origin/<branch> -- docs .agents | grep -iE 'audit|review|finding|handoff|roadmap|decision|performance'`
   - `git show origin/<branch>:<path>` to read a file without checking out or merging the branch.
4. If a relevant audit exists only on a remote branch, inspect it there. **Never merge an audit or application
   branch to read it.** If a referenced document cannot be found, record it as a missing dependency in the register
   (`missingDependencies`) and in your report. Do not reconstruct its contents.

## 2. Precedence

- Current source code establishes current behaviour. Approved product requirements establish intended behaviour.
  Audit findings establish documented gaps that need investigation.
- When several audits cover the same functionality, prefer the latest independently reviewed findings that apply to
  the current source snapshot. Keep earlier findings as historical evidence.
- Explicit product-owner decisions override audit recommendations.
- Verify every finding against the current source before acting on it. A finding recorded against another snapshot
  (for example `21b66d1` or `b9abaf9`) may be outdated.
- Identify contradictions between reports and record them in the register (`relatedFindings`, `statusBasis`).
- Never implement an outdated recommendation blindly. Never silently ignore an unresolved finding.

## 3. Finding traceability

Every audit-driven task and implementation batch must state which findings it intends to resolve and, for each:

- original finding ID (and aliases), source audit document,
- affected functionality and relevant source files,
- root cause and recommended resolution (as verified against current source),
- required acceptance criteria and regression tests,
- related findings and dependencies.

## 4. Central finding register

- Keep `FINDING_REGISTER.json` and `FINDING_REGISTER.md` consistent, updated in the same commit as the change that
  moves a finding.
- Preserve original IDs. Never renumber or delete; use SUPERSEDED with `supersededBy`.
- Deduplicate overlapping findings by keeping the duplicates as `aliases` with their original source. Record
  overlaps that no source states explicitly as `relatedFindings` ("possible overlap"), not as merges.
- Statuses: OPEN, CONFIRMED, PLANNED, IN PROGRESS, IMPLEMENTED, VERIFIED, PARTIALLY RESOLVED, BLOCKED, SUPERSEDED,
  INTENTIONALLY DEFERRED, REOPENED. Definitions are in the register's `statusVocabulary`.
- Track for every finding: ID, source audit, severity, current status, responsible layer, dependencies,
  implementation batch, implementation commit, test evidence, review evidence, remaining limitations, last verified
  source snapshot. Append every status change to `statusHistory`.
- A fix on an unmerged branch is IN PROGRESS. **Never mark a finding VERIFIED merely because code changed.**
  VERIFIED requires the section 6 checklist with recorded test and review evidence against a named snapshot.
- Add findings from new audits with their original IDs and a new `sources` entry. Do not create entries for
  reports that are unavailable.

## 5. Implementation safeguards

Preserve existing engineering decisions unless the product owner approves a change:

- Android minimum SDK 33 (Android 13 to 17).
- Existing Android performance optimisations (`docs/android/performance/IMPLEMENTATION_STATUS.md`) and navigation
  improvements.
- Cache and freshness protections (crowd `valid_until`, cache-first reads, HTTP cache bounds).
- PostgreSQL and PostGIS architecture; Postgres job queue; no new infrastructure without need.
- Paid-provider budget protections (BestTime ledger, caps, single-flight, circuit breaker, sign-in for demand).
- Database connection protections (timeouts, pool limits, connection release).
- API contract compatibility (`contracts/openapi.yaml` and the Android contract pin).
- User privacy and consent requirements.
- Approved product designs.

Do not introduce unnecessary infrastructure. Do not undo earlier fixes while implementing unrelated changes.

## 6. Regression prevention (before declaring a batch complete)

1. Verify the original finding on the current source.
2. Establish the expected behaviour.
3. Implement the approved correction.
4. Run the relevant automated tests.
5. Run integration tests where available.
6. Check related audit findings.
7. Check for performance regressions.
8. Check API compatibility.
9. Obtain independent review for material changes.
10. Update the central finding register.

Record blocked or skipped tests honestly, with the reason. Successful compilation is not successful integration.

## 7. Current product decisions

- Initial geography: selected Maharashtra and Bengaluru locations.
- Initial crowd intelligence: BestTime and ROVA's own location capabilities.
- Hidden Gems remains intentionally under development. Its incompleteness is not a defect.
- Initial destination and community data population happens before general integration implementation. Minimum
  technical prerequisites for seeding may be implemented before population.
- AI itineraries, bookings and telecom integrations are outside the current launch scope unless explicitly approved.

## 8. Cross-workflow coordination

Workflows must be able to find findings from the full-stack integration audit, the differential integration audit,
the Android performance audit, the backend architecture audit, the Sprint 4.5 validation, and future audits
(including the regional destination intelligence and community architecture audits, which were not available when
the register was created). When a new audit lands, add its findings to the register before implementation starts.

## 9. Implementation completion report

Every implementation batch reports:

- findings addressed, verified, partially resolved and remaining;
- new regressions discovered;
- tests executed and tests blocked;
- architecture decisions affected;
- documentation updated (including the register).
