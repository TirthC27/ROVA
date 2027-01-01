# Master audit report

`ROVA_REGIONAL_DESTINATION_INTELLIGENCE_AUDIT`. Code base `main` at `63bcb0e` (contract 0.11.0, `minSdk` 33), audit date
2026-12-31 (sandbox clock). Consolidation by Agent K of reports `00` to `11`. Nothing was implemented, seeded, merged,
deployed or bought, and no BestTime endpoint was called.

Founder answers and verdicts: `EXECUTIVE_SUMMARY.md`. Every file: `README.md`.

## 1. Method

| Step | Content |
|---|---|
| Phase 0 | Repository and catalogue discovery |
| Agents A to D | Catalogue and database; geography; BestTime; location |
| Agents E to G | Crowd fusion; quiet alternatives; enrichment |
| Agents H, I | Costs; seeding and launch readiness |
| First-experience owner | The ten first-user scenarios |
| Agent J | Independent adversarial review, three rounds |
| Correction rounds | Two (the maximum) |
| Agent K | Root reports, roadmap, handoffs, this consolidation |

Evidence classes follow section 24 of the task brief. The catalogue was inspected from a release dump, not from a
restored database. No server with PostgreSQL, Android build, emulator or device was run. Only 67 mocked BestTime client
and matcher tests ran. Details: `AUDIT_LIMITATIONS.md`.

## 2. Overall result

ROVA has sound foundations for a curated regional launch and is not ready to make one. PostGIS modelling, stable
catalogue ids, a shared BestTime cache with a credit ledger, privacy-preserving presence and honest handling of missing
data are in place. Content, curation, a publication mechanism, several correctness fixes, paid-call protection and any
evidence of crowd coverage are missing.

| Area | Verdict |
|---|---|
| Existing destination catalogue | NOT READY |
| Maharashtra launch | NOT READY |
| Bengaluru launch | NOT READY |
| BestTime integration | READY WITH CONDITIONS (code) |
| BestTime coverage verification | INSUFFICIENT EVIDENCE |
| First-party location intelligence | NOT READY |
| Geofencing | NOT READY for crowd use; adequate for discovery |
| Crowd accuracy | INSUFFICIENT EVIDENCE |
| Quiet alternatives | NOT READY |
| Content enrichment | NOT READY |
| API budget | NOT READY |
| Database seeding | NOT READY |

## 3. Findings by area

### 3.1 Catalogue and database (`01-catalogue/`)

| Finding | Class |
|---|---|
| 4,231 Maharashtra, 1,130 Bengaluru-city and 130 Bengaluru-district records; all active, none reviewed | VERIFIED |
| 0 descriptions, 0 photos, 0 BestTime ids; parsed hours on 358 and 71 records | VERIFIED |
| Polygons on 2,718 and 931 records; `locality` null on 49 % of Maharashtra records | VERIFIED |
| Parks are 45 % and 49 % of records; likely duplicates are at least 67 and 34 surplus records | VERIFIED counts, review candidates |
| 14 records identify private homes or addresses (names withheld); more are non-visitor records | VERIFIED names, HYPOTHESIS status |
| Siddhivinayak (Prabhadevi), Dagdusheth Ganpati, Church Street, MG Road and Colaba Causeway have no record | VERIFIED (name search) |
| Search ignores alternative and local names | STATICALLY VERIFIED |
| PostGIS types and indexes are adequate; no index change blocks launch | STATICALLY VERIFIED; timings DOCUMENTED |

### 3.2 Geography (`02-geography/`)

Three cumulative scenarios: A (54 destinations, 4 clusters), B (113, 10 clusters), C (184, 19 clusters plus 11
excursions that need approval). Start with A. Counts are VERIFIED; the selection is HYPOTHESIS. See
`REGIONAL_LAUNCH_STRATEGY.md`.

### 3.3 BestTime (`03-besttime/`)

| Finding | Class |
|---|---|
| Values are busyness relative to the venue's own peak, never visitor counts; live only for some venues | DOCUMENTED |
| No Maharashtra or Bengaluru coverage is verified | VERIFIED absence |
| Typical weeks are never refreshed from Android and expire after 35 days (BT-002) | STATICALLY VERIFIED |
| `main` lets anonymous callers trigger paid calls and keeps limits in memory; fixed on unmerged PRs (BT-008) | STATICALLY VERIFIED |
| Duplicate catalogue records can each pay (BT-003) | STATICALLY VERIFIED, SIMULATED |
| Permission to cache and share one reading with many users is not stated | UNAVAILABLE |

### 3.4 Location and geofencing (`04-location/`)

| Finding | Class |
|---|---|
| Foreground discovery works and degrades honestly without permission | STATICALLY VERIFIED |
| Venue presence has no consumer and keeps no history (LOC-001) | STATICALLY VERIFIED |
| At 50 m accuracy, 80.5 % (MH) and 85.3 % (BLR) of eligible venues can never be selected (LOC-002) | ESTIMATED |
| Hill-station places are mostly ineligible; key streets have no record (LOC-003) | VERIFIED, ESTIMATED |
| Background location and the fine-location declaration carry Play policy risk (LOC-005; severity disputed) | DOCUMENTED |
| Accuracy and battery have never been measured | UNAVAILABLE |

### 3.5 Crowd intelligence (`05-crowd-intelligence/`)

Sources stay separate and are never averaged; missing data is never quiet. Only a cold-start launch is supported.
Participating users cannot be turned into attendance. Defects to fix before trusting labels: contributor percentiles
computed only over busy windows (CI-02), a prediction check that scores the model against itself (CI-03), cross-venue
comparison of venue-relative levels (CI-05), "quieter than usual" shown for any low live value (CI-06), expired readings
indistinguishable from none (CI-07) and fixed confidence values without derivation (CI-08). STATICALLY VERIFIED, with
SIMULATED effects.

### 3.6 Quiet alternatives (`06-recommendations/`)

No launch destination has an alternative with crowd data. Ranking takes the nearest 200 records of any category, so it
can offer the origin itself, a duplicate or an unrelated experience. With only the curated set published, 11 of 51 wave A
records have 3 or more compatible alternatives, 30 have 1 or 2 and 10 have none. VERIFIED counts, HYPOTHESIS rules.

### 3.7 Content (`07-enrichment/`)

No content and no write path. OpenStreetMap hours are stamped "verified" at import without review (FINDING-1006). Photo
credit appears only on the detail page. Wave A needs 54 descriptions and at least 54 licensed photos.

### 3.8 Costs (`08-costs/`)

With the shared cache, cost follows destinations and open hours, not users: about 2,400 to 4,400 credits a month for 54
destinations between 100 and 10,000 DAU. A live plan starts at $96 to $119 a month. Ledger caps are far below launch
need. The calculator is `08-costs/calculator/index.html`. ESTIMATED. The independent review reproduced the formulas.

### 3.9 Seeding and first experience (`09-seeding/`, `10-experience/`)

No destination is publishable today. No scenario of the ten is acceptable as built without conditions: scenarios 4, 6
and 8 are acceptable with conditions, and 1, 2, 3, 5, 7, 9 and 10 are not. The main causes are that Explore lists no
destinations (UX-01), Quiet Nearby has no featured place without three community users (UX-02), and no screen knows the
supported areas (UX-08). Simulated walkthroughs from source, not device tests.

## 4. Earlier integration findings, re-checked on `63bcb0e`

| Finding | State on `main` | Note |
|---|---|---|
| 510 Explore shows no destinations | Open | Server sends the list; Android does not draw it |
| 513 Estimates shown unlabelled | Partly fixed | Typical, closed and live worded apart |
| 524 Routine screens trigger paid lookups | Open | |
| 1004 Venue-relative values compared | Open for contributor and mixed bases | Only BestTime live is excluded |
| 1006 Unverified hours drive "Open now" | Open | |
| 3500 Alternative distance misread | Open | Distance from the hero printed as bare "km" |
| 3501 Duplicates offered as alternatives | Open | |
| 4000 Sequential provider calls | Open | 18 s deadline on unmerged branches |

Class: STATICALLY VERIFIED.

## 5. High-severity findings and their review

| Finding | Severity | Review verdict |
|---|---|---|
| CAT-01 no launch content | P1 | Accepted |
| CAT-02 well-known places missing | P1 | Accepted |
| CAT-03 lists dominated by parks | P1 by Agent A | Reclassified to P2 (unresolved, D5) |
| BT-001 no verified coverage | P1 | Accepted |
| LOC-001 presence unused | High | Accepted |
| LOC-002 edge rule excludes most venues | High | Accepted |
| LOC-003 boundaries missing for excursions and streets | High | Accepted |
| LOC-005 Play background and fine location | Critical by Agent D | Reclassified into two risks (unresolved, D4) |
| FINDING-1004, 3500, 510; UX-02 | Verdict-level | Accepted |
| COST-01, COST-03, COST-11 | Headline | Accepted |
| COST-02 sharing one reading | Headline | Accepted after correction: permission caveat added |

Across 36 reviewed findings: 24 accepted, 6 partially accepted, 3 reclassified, 3 requiring additional evidence, 0
rejected.

## 6. Independent review and corrections

| Round | Commit reviewed | Result |
|---|---|---|
| Review 1 | `4858c61` | CHANGES_REQUESTED: cost permission caveat, budget offers, plan ladder, three private-home names |
| Correction 1 | `de3aa52` | All four reworked |
| Review 2 | `de3aa52` | CHANGES_REQUESTED: three more private-home names |
| Correction 2 | `09dd42d` | Those three and one more withheld; scan extended to all categories |
| Review 3 | `09dd42d` | APPROVED |

Records: `11-review/`.

## 7. Recommendation and sequence

Publish 54 curated destinations in South Mumbai, Bandra–Juhu, Central Bengaluru and Lalbagh–Basavanagudi–Jayanagar.
Decide publication (D1), merge the stacked backend branches, build the publication filter and import command, produce
content, fix Explore and Quiet Nearby, add supported areas, then limit paid calls before enabling BestTime. Run the
approved validation in parallel. Ship venue detection off. Detail: `IMPLEMENTATION_ROADMAP.md`, `12-roadmap/`,
`13-handoffs/`.

## 8. Unresolved and unproven

Disagreements D1 to D5 and the product-owner decisions are in `UNRESOLVED_DECISIONS.md`. Evidence gaps: the location
fixture check has no retained log (J-34), the Bengaluru city boundary is not confirmed against the gazette (J-35) and the
exchange rate is from a secondary source (J-36). BestTime coverage, caching permission, slot rules and GST treatment are
unknown.

**Branch history:** ten withheld private-home names remain in commits `4858c61` to `ab9dbb4`. No current file publishes
them. The integration owner decides before any push.
