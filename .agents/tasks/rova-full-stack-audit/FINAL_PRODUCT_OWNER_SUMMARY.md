# ROVA full-stack integration audit: summary for the product owner

Audited commit `21b66d148f5c474e3d59be78e90ea65ceed542bf` (`main`). Audit only: no application code, schema or configuration changed, nothing seeded, no paid API called, nothing pushed or merged.

**Audit completion status: COMPLETE** against the specification's criteria (§31). This describes the audit, not the product. No journey is verified end to end, because no Android SDK or device was available.

**ROVA is not ready to seed and not ready to launch.**

## Critical findings first

No P0 was found. 17 findings block launch (16 P1 and 1 P2), and 6 more P1 findings block it unless you remove the feature.

| Group | What is wrong | Findings |
|---|---|---|
| Cannot sign in or onboard legally | Live configuration is empty; production is not deployed; Terms and Privacy cannot be opened; consents are recorded against `pending-b13` | FINDING-509, 1018, 502, 503 |
| Empty core proposition | No destination has a current crowd reading by default; the catalogue has no photos or descriptions | FINDING-1002, 3000 |
| Misleading or broken behaviour | Quiet Nearby shows distance from the hero place as your distance; four lists fail on page 2; footprints fail after a destination is deactivated; a chosen area can never be cleared | FINDING-3500, 1000, 1001, 500 |
| Privacy and safety | Photos stay public after deletion or unsharing; footprints cannot be reported; background location is declared while its approval is open | FINDING-1501, 539, 4501 |
| Sold but not working | 3D terrain and crowd predictions are advertised and cannot be delivered; new users cannot enter a referral code | FINDING-506, 1003, 2002 |
| Store release | Placeholder launcher icon | FINDING-2015 |

## Verdicts

| Area | Verdict |
|---|---|
| Repository snapshot completeness | READY WITH CONDITIONS |
| Audit completeness | READY WITH CONDITIONS |
| Database seeding readiness | NOT READY |
| API contract readiness | READY WITH CONDITIONS |
| Integration implementation readiness | READY WITH CONDITIONS |
| Runtime verification readiness | NOT READY |
| Production launch readiness | NOT READY |

## Findings

| Severity | Count | Block launch: yes | Block launch: depends on a decision |
|---|---|---|---|
| P0 | 0 | 0 | 0 |
| P1 | 22 | 16 | 6 |
| P2 | 60 | 1 | 33 |
| P3 | 48 | 0 | 1 |

130 canonical findings, 19 duplicates merged, 0 rejected, 0 unresolved. 56 were independently reviewed, including all 22 P1.

## Your 18 questions

"Verified" means observed by running the real backend on a disposable database. "Static" means read in source. "Estimate" is derived, not measured.

### 1. How much is genuinely implemented? (static)

| 35 launch features | Result |
|---|---|
| Code present in every layer needed | 26 (74%) |
| Android UI, logic and API client complete | 7 (20%) |
| Backend endpoint and logic complete | 18 of 32 (56%) |
| Database support complete | 29 of 30 (97%) |

| Overall status | Features |
|---|---|
| Fully integrated and verified | 0 |
| Implemented but unverified | 4 |
| Partially integrated | 14 |
| Broken integration | 7 |
| Frontend missing | 5 |
| Content missing | 1 |
| External dependency blocked | 4 |

### 2. How many features are fully connected across Android, backend and database?

**0 verified.** 3 have no known partial or broken part in code: offline maps (FEAT-007), venue presence detection (FEAT-2007) and offline route preview (FEAT-2015).

### 3. How many exist only in the UI? (static)

**4:** 3D terrain (FEAT-013), ROVA Plus purchase (FEAT-019; the plan list works), push delivery (FEAT-2006), Terms and Privacy access (FEAT-2014).

### 4. How many backend capabilities are missing?

| Measure | Count |
|---|---|
| App calls with no backend route | 0 of 78 |
| Data the app needs that no operation provides | 7 |
| App operations no screen uses | 13 |

Community profiles and travel posts, which your seeding plan assumes, have no schema, API or screen.

### 5. How many JSON or API contract incompatibilities are there?

| Measure | Count |
|---|---|
| Structural mismatches (705 fields, 78 operations) | 0 |
| Success responses the Android models failed to decode (verified) | 0 of 95 |
| Meaning-level mismatch records | 11 |
| Operations that return HTTP 500 on page 2 (verified) | 4 |

### 6. Which features depend on mock or hardcoded data? (static)

No production screen is filled from sample data. 10 placeholders exist; the ones that matter are the `pending-b13` consent version, the dead Terms and Privacy labels, the missing live billing channel and the empty live configuration. Demo builds hide the fact that data is simulated (FINDING-525).

### 7. What would appear empty to the first real user?

With the catalogue restored and location granted, 10 sections are empty: Quiet Nearby hero and carousel, crowd levels, crowd predictions, destination photos, destination descriptions, community summary, Local Awareness, Community Footprints, Offline Maps and help answers. Explore shows artwork and entry cards but no destinations. With nothing loaded, every discovery screen is empty (verified on the server).

### 8. Is the database ready for about 100 initial profiles and content?

**No.** Accounts have only a display name, there are no posts, and community footprints are anonymous and must be location-verified. The target of 100 also does not fit the screens: most content is capped per area, and profiles are not shown anywhere. Size content per launch area instead (estimate from page and card sizes).

### 9. What must be done before seeding?

1. Choose the content form (D1). Recommended: editorial destination content only, which needs no schema change.
2. Name the launch areas (D2).
3. Get the private catalogue dump and restore it with timezones.
4. Add photo and description enrichment that matches existing places without creating duplicates.
5. Stop labelling unchecked OpenStreetMap hours as verified.
6. Only for editorial tips or profiles: account type and provenance, an Android editorial label, and a safe seed command.

### 10. Can integration safely start after seeding?

**Yes, with conditions.** Fix the page-2 and deactivated-destination errors first, ship the editorial label before any editorial item is visible, decide which open branches merge, and use a machine that can build Android.

### 11. Which issues could cause inaccurate crowd information?

| Finding | Effect | Evidence |
|---|---|---|
| FINDING-3500 | Alternative distance shown as your distance | verified |
| FINDING-1004 | "Verified quieter" compares incompatible scales; becomes critical if the contributor pipeline is enabled | verified |
| FINDING-3501 | Duplicate places appear as separate alternatives | verified |
| FINDING-513 | Estimates appear unqualified on Quiet Nearby | static |
| FINDING-514 | Expired values can stay on screen | static |
| FINDING-1006 | Unchecked opening hours labelled verified | static and server output |
| FINDING-3503 | Copy promises live insight the default setup cannot supply | static |

On the server, no run showed unknown, missing or expired data as "low", zero or "live".

### 12. Which issues could make navigation slow?

Quiet Nearby waits for up to 8 sequential paid lookups before showing anything (FINDING-4000; **estimate** 5 to 7 seconds typical, up to about 79 seconds in the worst documented case; not measured). Most screens wait for the network despite a valid cache (FINDING-522), one Quiet Nearby load makes about 13 requests (static, FINDING-523), and hero photos download at full size (FINDING-527). No device performance was measured.

### 13. Which issues could consume paid API credits unnecessarily?

Anonymous callers can trigger paid lookups (FINDING-1010); the per-IP limit can be bypassed (FINDING-1011); the app asks for a lookup on routine screen opens (FINDING-524); repeated requests make a venue "hot" (FINDING-4002). The credit budget held in every case tested with a fake provider. Default limits allow about 16 first-time places a day, after which crowd data is unavailable (FINDING-4001).

### 14. Which issues could increase cloud costs?

A larger BestTime budget; storage for images, user photos and map packages (FINDING-1505, 1016, 3003); data kept with no retention limit (FINDING-1513). No cost was measured. No new infrastructure is recommended.

### 15. Which issues genuinely block launch?

The 17 in the first table. The 6 that depend on you: push (FINDING-505), billing (507), community profiles (508), profile schema (1502), editorial content (1503), empty community surfaces (3001).

### 16. Which decisions need your input?

| ID | Decision | Needed before |
|---|---|---|
| D1 | What the initial content is | Workflow 2 |
| D2 | Launch areas | Workflow 2 |
| D3 | Crowd source and budget | Launch |
| D4 | Sell ROVA Plus at launch? Neither of its non-deferred benefits works today | Launch |
| D5 | Push notifications: ship or hide | Launch |
| D6 | Referrals and points: creators only, or all users | Launch |
| D7 | Local Experiences, filters, sharing: in or out | Launch |
| D8 | Terms, Privacy and consent texts | Seeding public content |
| D9 | Background location, operations and hosting | Launch |
| D10 | Is sign-in mandatory? | Launch |
| D11 | minSdk: your brief says 33, the code uses 26 | Workflow 3 |
| D12 | Merge or discard the open branches (PRs #11, #13, #14, `android/initial`) | Workflow 3 |

Hidden Gems is **under development, intentionally deferred**. It is not a defect or blocker. While deferred, Explore, onboarding and the Plus list still advertise it: keep, label "coming soon", or leave as is?

### 17. What should the next workflow execute?

Workflow 2, database seeding: record D1 and D2, restore the catalogue, enrich the launch areas, fix hours labelling, publish map packages and legal texts, then load and verify. Add the editorial steps only if you choose labelled tips.

### 18. Which findings remain unverified because of environment limits?

| Not verified | Why |
|---|---|
| All Android behaviour and every journey end to end (0 of 21 launch journeys) | No Android SDK or device |
| 81 of 130 findings rest on source or documents alone | Same, plus no deployment |
| Real BestTime, Google, Play, FCM and storage behaviour | Paid or real services were not allowed |
| Real catalogue coverage | The dump is in a private repository |
| Anything deployed | Nothing is deployed |
| Unmerged branches and uncommitted local work | Not in the audited commit |

17 tests are blocked and 6 were not executed; none is counted as a pass. 146 test records: 76 pass, 47 fail (audit probes that reproduce defects), 17 blocked, 6 not executed.

## Key reports

All under `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/`:

- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/EXECUTIVE_SUMMARY.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/P0_P1_LAUNCH_BLOCKERS.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/UNRESOLVED_DECISIONS.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/LAUNCH_READINESS_REPORT.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/DATABASE_SEEDING_READINESS.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/IMPLEMENTATION_ROADMAP.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/14-handoffs/WORKFLOW_2_DATABASE_SEEDING.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/14-handoffs/HIDDEN_GEMS_DEVELOPMENT_STATUS.md`
- `/projects/sandbox/ROVA/.worktrees/full-stack-audit/docs/audit/full-stack-integration/AUDIT_LIMITATIONS.md`
