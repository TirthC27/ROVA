# Sequence, milestones and launch gates

Agent K. Task ids refer to `TASK_BACKLOG.md`. Milestone thresholds are proposals (HYPOTHESIS) for the product owner.

## 1. Dependency order

```
P1, P3 ──► T03 ──► T04 ──► pilot ──► import wave A ──► publish
T01 ─────► T03, T07, T09, T11
T02 ─────► T04, T12
T03 ─────► T08, T09, T10, T11
T09 + T11 ──► T13
P10, R1 ─► T14
P19 + T02 ─► T12 ──► plan choice ──► T11c, T11g
T06 (content) runs alongside and feeds the pilot and wave A
T15 (device checks) after T08, T09, T10
```

## 2. Milestones

| Milestone | Contains | Exit when |
|---|---|---|
| M0 Decisions and base | P1 to P3, P10, P19, R1, R2; T01; T02 | Decisions recorded; `main` carries the protections; dump restored with matching checksums |
| M1 Curation can publish | T03, T04, T05, pilot of 10; T12 if approved | Dry run, apply, verify and rollback pass; hours per record measured; coverage results recorded or refusal noted |
| M2 First session works | T07 to T11, T14, T16 as approved; T06 complete | Section 3 checks pass on wave A in a non-production environment |
| M3 Wave A closed test | 54 destinations (fewer if the three new street records are refused); T15 | Every published record passes checklist sections A, B and D; description and credited photo on each; 0 duplicate identities; 0 unreviewed hours shown as verified; a BestTime state (mapped, unmapped, unsupported or not tested) per record |
| M4 Wave A public | Same content | M3 accepted; `docs/BLOCKERS.md` release blockers closed or their features excluded; a named owner switches records off and on for closures |
| M5 Wave B | +59 destinations | Wave A criteria still hold; gates in `../02-geography/REGIONAL_COVERAGE_STRATEGY.md` section 6 |

## 3. Verification at M2

| Check | Expected |
|---|---|
| `GET /explore`, `GET /destinations` from each cluster centre | Only published ids |
| `GET /search?type=destination` by display name and alias | Published record in the first results |
| `GET /search?type=place` for the area names in `../09-seeding/UNSUPPORTED_LOCATION_EXPERIENCE.md` section 3 | Supported area ranks first |
| `GET /destinations/{id}` | Description, credited photo, hours reviewed or `unknown` |
| Crowd fields with BestTime disabled | `unavailable` on every surface, never a level or "quiet" |
| Geofence cells over the clusters | No unpublished venue |
| Outside-area and permission-denied journeys | Tests 1 to 8 in `UNSUPPORTED_LOCATION_EXPERIENCE.md` section 6 |

API checks run with BestTime disabled and `fetch=cache`, so they spend nothing.

## 4. What moves each readiness area

The verdicts and their explanations are in the root topical reports; the levels below match the reviewer's positions
(`../11-review/REVIEW_VERDICT.md`). The table maps each area to the tasks that advance it.

| Area | Current verdict | Smallest tasks to the next level |
|---|---|---|
| Existing catalogue | NOT READY | T02, T05, T06 pilot |
| Maharashtra launch | NOT READY | T03, T04, T06 (Mumbai), T08 |
| Bengaluru launch | NOT READY | T03, T04, T06 (Bengaluru), T08 |
| BestTime integration | READY WITH CONDITIONS (code) | T01, T11; written shared-cache permission; plan choice |
| BestTime coverage | INSUFFICIENT EVIDENCE | P19, T12 |
| First-party location intelligence | NOT READY | Not on the launch path; see `POST_LAUNCH_DEFERRALS.md` |
| Geofencing | NOT READY for crowd use; adequate for discovery | T14, T15 |
| Crowd accuracy | INSUFFICIENT EVIDENCE | T12, then a reference source for any ROVA-derived claim |
| Quiet alternatives | NOT READY | T09, T11, T12 |
| Content enrichment | NOT READY | T04, T06 |
| API budget | NOT READY | Owner budget, T01, T11c |
| Database seeding | NOT READY | P3, T02, T03, T04 |

## 5. Risks to the sequence

| Risk | Effect | Response |
|---|---|---|
| Branch integration is slow or conflicts with `main` Android | T03 and T09 would be written twice | Settle T01 first; content work (T06) does not wait for it |
| BestTime validation returns poor coverage | Wave A shows mostly "no crowd data" | Owner decides P9 before M4; weight later waves to covered types |
| Content takes more than 2 hours a destination | M3 slips | Measure the first 10; publish cluster by cluster |
| Play rejects the background-location declaration | Release blocked | T14a removes the permission |
| Monsoon or festival orders (Lonavala, Girgaum and Juhu immersion days, New Year street closures) | Stale or unsafe recommendations | Named closure owner; `status = inactive` survives refreshes |
