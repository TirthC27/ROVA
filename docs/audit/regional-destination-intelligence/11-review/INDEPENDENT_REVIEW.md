# Independent adversarial review (Agent J)

Workflow `ROVA_REGIONAL_DESTINATION_INTELLIGENCE_AUDIT`, brief section 20. Audit base `main` at `63bcb0e`; worktree branch
`audit/regional-destination-intelligence`. Round 1 reviewed reports 00 to 10 at `4858c61`; round 2 re-reviewed correction
round 1 at `de3aa52`; round 3 re-reviewed correction round 2 at `09dd42d`. Evidence classes follow brief section 24.

Agent J wrote none of the reviewed reports. Disputed findings with verdicts are in `DISPUTED_FINDINGS.json`; the verdict
is in `REVIEW_VERDICT.md`. Scratch work is in `.agents/tasks/rova-regional-destination-audit/agent-j/` (git-ignored).

## Round history

| Round | Date (sandbox clock) | Input | Result |
|---|---|---|---|
| 1 | 2026-12-31 | `00-preflight/` to `10-experience/` at `4858c61`. No `CORRECTION_ROUND_*.md` existed, so this is the first review | CHANGES_REQUESTED: 4 findings returned (J-21, J-22, J-32, J-33); 5 disagreements preserved |
| 2 | 2026-12-31 | `CORRECTION_ROUND_1.md` and its commit `de3aa52` (14 files). Only J-21, J-22, J-32 and J-33 were re-judged, plus a check of what the edits could have broken | CHANGES_REQUESTED: J-21, J-22 and J-32 resolved; J-33 partly resolved and returned for the last correction round (three more personal-home names in the `castle` category); D1 to D5 still preserved |
| 3 (final) | 2026-12-31 | `CORRECTION_ROUND_2.md` and its commit `09dd42d` (7 files). Only J-33 was re-judged, plus a check of what the edits could have broken. No further correction round will run | APPROVED: J-33 resolved; nothing returned; D1 to D5 preserved as unresolved disagreements; J-34 to J-36 remain open evidence gaps |

Section R3 is the round 3 re-review and the last. Section 0 is the round 2 re-review. Sections 1 to 8 are the round 1
review as written at `4858c61`. Where a later round supersedes an earlier statement, the later section says so; the
earlier text is kept as the record.

## R3. Round 3 re-review (correction round 2, `09dd42d`)

### R3.1 What was checked

| Check | How | Result |
|---|---|---|
| Correction diff | `git show 09dd42d`, all 7 files | Edits match `CORRECTION_ROUND_2.md`. Only files under `REPORT_ROOT` changed; `INDEPENDENT_REVIEW.md`, `DISPUTED_FINDINGS.json`, `REVIEW_VERDICT.md` and the gate file were not touched by the correctors |
| Names gone | `agent-j/r3_name_check.py` read the four names from the inventory at `ab9dbb4` and searched every file under `REPORT_ROOT`, including `11-review/`, for the full names; `agent-j/r3_token_ctx.py` checked each distinctive name word | 0 full-name hits for all four records. Two common words (a given name and a common surname) still occur in 10 and 5 lines of other records, none of them the withheld rows. No reviewer file reproduces any of the names |
| OSM tag statements | `agent-j/r3_osm_keys.py` on the public OSM API 0.6 (`api.openstreetmap.org/api/0.6/nodes.json` and `node/{id}/history.json`, OpenStreetMap contributors, ODbL, accessed 2026-12-31; tags can change). It prints tag keys, a few classification values and a true/false for "creating account shares a name word", never names, addresses, contact values or account names | `[withheld-residence-02]` v1 `historic=manor` + name; `[withheld-residence-05]` v1 `historic=castle` + name; `[withheld-residence-11]` v1 `historic=castle`, `addr:housenumber`, `name:en`; `[withheld-residence-06]` v20 `historic=castle` + name. None carries `heritage`, `wikidata`, `wikipedia`, `tourism`, `building` or `start_date`. Creator shares a name word: true, false, true, false, as `CORRECTION_ROUND_2.md` states. Kept close calls: `[withheld-residential-building-05]` `historic=monument`; `[withheld-residential-building-07]` `historic=manor`, `access=permissive`. Both match `DATA_COMPLETENESS_REPORT.md:130-131`. DOCUMENTED |
| Scan scope | Read `phase5-r2/residence_scan_all.py` and its full output (245 hits) | The script covers all 5,491 rows and 33 categories, skips rows already withheld, and its pattern is a superset of the word list printed at `DATA_COMPLETENESS_REPORT.md:107-110`. Hit count 245 and category split reproduce. I read every hit by name; the four withheld are the only hits whose names state an individual's house without being a known public site, building or institution, subject to the note in R3.3 on Mumbai building names |
| Counts | Inventory and enrichment CSV recount | Inventory 5,491 × 27, uniform; 14 withheld, 14 flagged, and the flagged ids equal the enrichment CSV's withheld ids. Enrichment 5,512 rows × 20, uniform; owner decisions 5,136 "not in the curated launch set" / 178 generic / 14 "private residence or address suspect: deactivate", sum 5,328. Matches `DATA_COMPLETENESS_REPORT.md:11-14`, `DESTINATION_CONTENT_REQUIREMENTS.md:107` and CAT-09. No stale "ten" or "5,140" remains outside `11-review/` |
| Simulation impact | Ran an unmodified copy of `agent-f/density.py` (`agent-j/r3_density.py`, output in `agent-j/`) on the corrected flags and compared with the committed `06-recommendations/ALTERNATIVE_DENSITY_MATRIX.csv` and with the correctors' re-run in `phase5-r2/` | My re-run equals the correctors' re-run row for row. 10 of 184 rows differ from the committed matrix by one survivor, exactly the rows `QUIET_ALTERNATIVE_AUDIT.md:150-156` names. No `catalogue_alternatives_verdict` or `curated_pool_verdict` changes, and the ranking-simulation fields behind section 7.3 (first-three unusable, self and incompatible slots) are identical to Agent F's original run, so the tables in sections 7.1 to 7.3 stand. SIMULATED |
| Breakage | All four report JSON files and `DISPUTED_FINDINGS.json` parse; `REGIONAL_USER_JOURNEYS.md:21` still withholds its name; no file outside `REPORT_ROOT` in the commit | Nothing broken |

No test suite was re-run, no database was used, no BestTime endpoint was called. The only external reads were public
OSM API tag lookups for 13 nodes.

### R3.2 Re-judged finding

| Id | Round 2 | Round 3 | Reason |
|---|---|---|---|
| J-33 | PARTIALLY ACCEPTED, returned | **ACCEPTED** | The three records the review named are withheld, flagged and set to "deactivate" in both CSVs, and the OSM tags give no heritage reason to keep any of them. The correctors also withheld a fourth record of the same pattern (`[withheld-residence-06]`, a given name plus a word for house, `historic=castle`, name tag only), which I checked and agree with. The scan now covers every category, its scope and word list are in `DATA_COMPLETENESS_REPORT.md` section 4, and every count is updated. Evidence classes are right: stored names VERIFIED, OSM tags DOCUMENTED, private-home status HYPOTHESIS |

### R3.3 Not returned, recorded for Agent K

No further correction round will run, so these are recorded, not returned. None changes a recommendation.

* **"Multi-occupancy" is HYPOTHESIS.** `DATA_COMPLETENESS_REPORT.md:124` calls the kept Mumbai `castle` records
  "named multi-occupancy buildings". Six of them have a person's or family's name plus "House" or "Mansion"
  (`node/14500443001`, `node/14491103801`, `node/14489803802`, `node/14498794501`, `node/14487855001`,
  `node/14500443101`). Their OSM tags carry `historic=castle`, a name and in some cases a street address, and no
  `building` tag, so nothing in OSM shows they are multi-occupancy. The keep decision is defensible: the ids are
  consecutive edits by one mapper, the names follow the South Mumbai convention for named buildings, and none has
  personal contact tags. But the label should be HYPOTHESIS. All of them are non-visitor records to be deactivated
  under CAT-09 either way.
* **Close calls kept.** `[withheld-residential-building-07]` (a surname only, `historic=manor`, `access=permissive`) could be withheld as
  a precaution on the same reasoning that withheld `[withheld-residence-06]`. Keeping it is a judgement, not an error; the
  record is near Nagpur, outside every launch cluster, and is deactivated under the allow-list launch either way.
* **"Read by name" wording.** `DATA_COMPLETENESS_REPORT.md:110-111` says each record outside the three round 1
  categories was read by name. That cannot be checked from the scratch files, which hold only the 245 scan hits. Agent
  K should cite the check as "every scan hit read, plus a manual read of non-park categories as reported".
* **Plausible-type column.** For `RB-058`, `RB-064` and `RB-065` the re-run also lowers
  `surviving_and_provider_type_plausible_HYPOTHESIS` by one. `QUIET_ALTERNATIVE_AUDIT.md:150-156` mentions only the
  survivor counts. Immaterial; the committed CSV keeps the original counts and says so.
* **Git history.** `agent-j/r3_history_check.py` counted, per commit, the withheld rows that still carry their stored
  name: 10 of 14 at `4858c61` and `c8ceccd`, 4 at `de3aa52` and `ab9dbb4`, 0 at `09dd42d`. The first-pass four were
  never committed with names. Ten names therefore remain in this branch's history. This matters only if the branch is
  pushed or shared. Rewriting history is destructive and outside this workflow; the integration owner decides before
  any push.
* **Coordinates of withheld rows.** Unchanged from round 2: kept by Agent A's rule; truncation is a product-owner
  choice.

### R3.4 Section 20 failure modes after round 3

No failure-mode row changes. Correction round 2 touched only the catalogue privacy handling, which is a section 20
"critical privacy considerations" check rather than one of the twenty failure modes; that check now passes for every
residence-word hit (R3.1). Failure mode 15 (invented destination data) stays not committed: no record was added or
altered except the name, `name_en`, flag and owner-decision fields of the four withheld rows.

### R3.5 Final status

Nothing is returned. Disagreements D1 to D5 (section 7, `REVIEW_VERDICT.md`) remain unresolved and are preserved for
Agent K and the product owner. J-34, J-35 and J-36 remain REQUIRES ADDITIONAL EVIDENCE and were never returned:
J-34 needs a fixture-check log that was not retained and that this review may not regenerate by re-running checks;
J-35 (corporation polygons equal the city boundary) rests on a 0.7 % area match against a news report and decides
only excursion classification outside Scenarios A and B; J-36 (₹93.64 per USD) rests on a secondary source and
should be confirmed with FBIL before any purchase. Agent K should cite each with that limitation.

## 0. Round 2 re-review (correction round 1, `de3aa52`)

### 0.1 What was checked

| Check | How | Result |
|---|---|---|
| Correction diff | `git show de3aa52`, all 14 files | Edits match `CORRECTION_ROUND_1.md`; no file outside `REPORT_ROOT` was changed |
| Withheld names gone (J-33) | `agent-j/r2_name_check.py`: took the six names from the inventory at `c8ceccd` and searched every file under `REPORT_ROOT`, including `11-review/`, for the full names; `agent-j/r2_token_check.py` searched each distinctive word of those names | 0 full-name hits. The only word-level hits are other records that share a common surname or a mall name; none refers to the six records. Inventory: 10 rows withheld, 10 flagged `private_residence_suspect` |
| OSM tag claims (J-33) | Public OSM API 0.6, `api.openstreetmap.org/api/0.6/nodes.json`, OpenStreetMap contributors, ODbL, accessed 2026-12-31 (tags can change) | `[withheld-residence-10]` carries `building=apartments`; `[withheld-residence-08]` carries a house number and personal e-mail and phone tags; `[withheld-residence-13]` has only name tags and `tourism=attraction`. All three statements in `CORRECTION_ROUND_1.md` are correct. Contact values are not reproduced here |
| Residual scan (J-33) | `agent-j/r2_residence_scan.py` and `r2_residence_scan2.py`: residence words over every category, not only the three named in round 1 | Three records outside the scanned categories name an individual's house (section 0.2, J-33) |
| Simulation impact (J-33) | Ran an unmodified copy of `agent-f/density.py` with output redirected to `agent-j/` (`r2_density.py`; it reads the corrected inventory flags), then compared with the committed `06-recommendations/ALTERNATIVE_DENSITY_MATRIX.csv` | 6 of 184 rows differ: `RB-020`, `RB-021`, `RB-066` lose one survivor at 10, 20 and 30 km; `RB-077`, `RB-160`, `RB-162` lose one at 30 km. No row changes at its applied radius, and no ADEQUATE / THIN verdict changes. The open caveat in `QUIET_ALTERNATIVE_AUDIT.md:145-148` is therefore immaterial. SIMULATED (re-run of the investigators' own script) |
| Pricing ladder (J-32) | Parsed `<select id="pricing-venues">` in `agent-h/pricing_2026-12-31.html` | 8 tiers, $66 / 1 to $2,999 / 100,000; Filter and Search 100,000 / 50 at 50 venues and 200,000 / 100 at 100 venues. Every figure in `OFFICIAL_CAPABILITIES.md:105, 114-119` and `CREDIT_CONSUMPTION_MATRIX.md:91-96` matches |
| Offers (J-22) | Same snapshot, page text | "Working on a student project? Are you a non-profit? Contact us", "Get free credits / a discount by posting a backlink to BestTime.app on your website" and a 20 % referral revenue share are present, with no amount or eligibility rule. `BESTTIME_COST_MODEL.md:166-173` quotes them correctly and assumes no discount |
| Strategy A fallback (J-21) | Recomputed Pro Usage price: $99 + $0.009 × 10,000 + $0.006 × 90,000 + $0.001 above 100,000 | 20,493 → $251.96; 204,930 → $833.93; 2,049,300 → $2,678.30. Matches $252 / $834 / $2,678. The 280-a-minute peak and the 300-a-minute limit match `REFRESH_STRATEGY_COMPARISON.md:45-46` and `OFFICIAL_CAPABILITIES.md:125`. Strategies B to F all serve users from a shared cache (`REFRESH_STRATEGY_COMPARISON.md` section 1), so the dependency sentence is correct |
| Breakage | All four report JSON files parse; inventory 5,491 rows × 27 columns and enrichment CSV 5,512 rows × 20 columns, uniform; the non-shortlist `owner_decision` counts 5,140 / 178 / 10 sum to 5,328, and the other 184 rows are the shortlist; grep for stale "four withheld" or "single 50-venue package" wording | Nothing broken. The only remaining "four" is the history sentence at `DATA_COMPLETENESS_REPORT.md:13`, which is correct |

No test suite was re-run, no database was used, no BestTime endpoint was called.

### 0.2 Re-judged findings

| Id | Round 1 | Round 2 | Reason |
|---|---|---|---|
| J-21 | PARTIALLY ACCEPTED, returned | **ACCEPTED** | `PAID_REQUEST_OPTIMISATION.md:9-25` and COST-02 (`BESTTIME_COST_MODEL.md:17`) now separate the implemented mechanism (STATICALLY VERIFIED) from the unanswered permission (HYPOTHESIS, REQUIRES AUTHORISED PROVIDER VALIDATION) and give the strategy A cost if per-user retrieval were required. One wording note, not returned: the page says Pro Venues has "unlimited data" and "unlimited venue week forecasts and queries", while for live it says only "Venue packages include Live for the venues in the package". "Live ... unlimited" at line 21-22 is a reasonable reading of the headline, and the rate-limit and per-user caveats that follow it are correct |
| J-22 | PARTIALLY ACCEPTED, returned | **ACCEPTED** | The paragraph at `BESTTIME_COST_MODEL.md:166-173` records both routes as DOCUMENTED and unpriced, changes no budget row, and names the decision owner |
| J-32 | REJECTED, returned | **ACCEPTED** | `OFFICIAL_CAPABILITIES.md` section 5.2, `CREDIT_CONSUMPTION_MATRIX.md` section 4, `CACHING_AND_USAGE_RIGHTS.md` question 9 and SRC-2 in `BESTTIME_FINDINGS.json` now state the ladder, and the provider and cost reports agree |
| J-33 | REJECTED, returned | **PARTIALLY ACCEPTED, returned again** | The six records are handled correctly and the evidence classes are right (the mansion is HYPOTHESIS, not VERIFIED). The scan, however, covered only `tourist_attraction`, `park` and `shopping_mall`, which is what round 1 asked for. Three records typed `castle` still publish names that state an individual's house: `[withheld-residence-02]` (OSM `historic=manor`, name is a person's name plus "house"), `[withheld-residence-05]` (`historic=castle`, a given name plus "Villa", created 2026-06-18) and `[withheld-residence-11]` (`historic=castle`, a family name plus "Villa", with `addr:housenumber`). For the first and third, the creating OSM account's display name contains the same family name, which suggests a mapper tagging a family home (HYPOTHESIS). They appear by name at `EXISTING_DESTINATION_INVENTORY.csv` lines 2751, 2755 and 4305 and `ENRICHMENT_REQUIREMENTS.csv` lines 2816, 2820 and 4360, and nowhere else. By the rule correction round 1 applied to the farm house typed `park` (`[withheld-residence-01]`), these three should be withheld. The round 1 request was too narrow; this is the reviewer's omission, not the correctors' |

### 0.3 Not returned, recorded for Agent K

* **Residential buildings typed as destinations.** The all-category scan also finds names that read as housing
  societies or residential towers in categories other than the three scanned: `castle` `node/14489808501`,
  `node/14500442901`, `[withheld-residential-building-01]`; `viewpoint` `[withheld-residential-building-02]`; `theme_park` `[withheld-residential-building-03]`; `market`
  `[withheld-residential-building-04]` (HYPOTHESIS from names). Agent A's rule keeps such building names and treats them as non-visitor
  records under CAT-09. They should be deactivated with CAT-09; no name needs withholding unless the correctors find
  personal contact tags, as for `[withheld-residence-08]`.
* **Coordinates of withheld records.** The ten withheld rows keep six-decimal coordinates and the OSM ref, so the name
  can be looked up on OSM. This follows Agent A's rule; the data is public ODbL data. Truncating them is a product-owner
  choice, as the correction says. Not disputed.
* **Git history.** The six names withheld in round 1 remain in the branch history (`4858c61`, `c8ceccd`). This
  matters only if the branch is ever pushed or shared. Rewriting history is a destructive operation outside this
  workflow's mandate; the integration owner should decide before any push.
* **Section 4.2 row "`03-besttime/` still contradicts it (J-32)"** and section 2 items 1 to 3 are superseded by the
  table above.

### 0.4 Round 2 returned for targeted reinvestigation (correction round 2, the last)

| Id | Report | What must be checked or changed |
|---|---|---|
| J-33 | `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv` lines 2751, 2755, 4305; `07-enrichment/ENRICHMENT_REQUIREMENTS.csv` lines 2816, 2820, 4360; `01-catalogue/CATALOGUE_FINDINGS.json` CAT-09; `01-catalogue/DATA_COMPLETENESS_REPORT.md` lines 11-13 and 84-105; `07-enrichment/DESTINATION_CONTENT_REQUIREMENTS.md:107` | Apply the correction round 1 rule to `[withheld-residence-02]`, `[withheld-residence-05]` and `[withheld-residence-11]` (withhold name and `name_en`, flag `private_residence_suspect`, owner decision "deactivate"), or record from their OSM tags why one is a public heritage site and keep it. Extend the residence-word scan to every remaining category and record its scope in section 4. Update the withheld and unpublished counts. Do not reproduce mapper account names or contact tags |

### 0.5 Section 20 failure modes after round 2

Failure mode 6 (unsupported caching behaviour), previously "partly committed" through J-21, is now **not committed**:
every report that relies on the shared cache carries the permission caveat. Failure mode 7 (underestimated costs) and 8
(subscription minimums) are unchanged and not committed; the corrected Pro Venues text uses only documented tiers.
No other failure-mode row is affected by correction round 1.

## 1. What this review did

| Check | How | Result |
|---|---|---|
| Read every report in 00 to 10 | All Markdown and JSON files in full; CSV files profiled by script | Section 3 onward |
| Catalogue counts | Recounted from `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv` and, for Maharashtra totals and hours, from the raw Phase 0 extract `phase0/destinations.tsv` | All reported counts reproduced (4,231 / 1,130 / 130; parks 45.2 % / 49.0 %; parsed hours 358 / 71; no polygon 1,513 / 199; null locality 2,091; 0 descriptions, photos and BestTime ids) |
| Shortlist and scenarios | `agent-j/check_shortlist.py`: joined every shortlist row to the inventory and recomputed scenario totals and alternative counts with haversine | Every figure in `02-geography/LAUNCH_SCENARIOS.md` sections 1 and 2 reproduced exactly. The 7 rows not in the inventory are Bengaluru excursions outside Bengaluru Urban district; all 11 excursion ids exist in the raw dump |
| Cost formulas | `agent-j/recompute_costs.py`: an independent Python implementation written from the formulas in `08-costs/BESTTIME_COST_MODEL.md` section 4, not an import of `cost_model.js`. Output `agent-j/recompute_costs.out` | All headline and sensitivity numbers reproduced (section 4.1) |
| Provider claims | Read Agent C's snapshot of the BestTime API reference (credit table, coverage rule, refresh guidance, query-week rule); fetched the BestTime pricing page; parsed Agent H's pricing HTML snapshot | Section 4.2 |
| Android and Play claims | Fetched Google Play Help 17033915 and 9799150 | LOC-005 facts confirmed; severity disputed (J-29) |
| External statistics | Fetched PIB release 2199002 (Maharashtra tourist visits), The Hindu Lalbagh flower show article, the exchange-rate source X1 | Each number quoted in the reports matches its source |
| Source code claims | `git show main:` on the files behind every high-severity finding (list in section 5) | Confirmed, with two reclassifications |
| Recorded tests | Read the logs the investigators left: `agent-c/pytest_besttime_main.log` (67 passed); hashes of `agent-e/crowd_sim.py` and its output match `CROWD_SIMULATION_RESULTS.md`; `agent-d/geofence_calc.out` matches LOC-002 | Agent D's fixture check (920 checks, 0 failures) has no retained log (J-34) |

Not done, by instruction or rule: no test suite was re-run, no database was created, no BestTime or other paid endpoint was
called, no file outside `11-review/`, the gate file and the scratch folder was written.

## 2. Overall assessment

The investigation is unusually disciplined. Every reviewed claim about provider capability, coverage, attendance, prices
and device behaviour is either sourced or labelled as HYPOTHESIS, ESTIMATED or SIMULATED. No investigator invented
BestTime coverage, confused relative busyness with visitor counts, treated participating users as attendance, assumed
continuous background location, assumed the private catalogue was empty, or proposed new infrastructure. The cost model is
arithmetically correct.

The material problems found are narrow:

1. **Privacy inconsistency (J-33).** Two CSVs and one journey table name three public figures' private homes with
   coordinates, although the audit's own rule (Agents A and F) withholds such names.
2. **Contradictory provider plan description (J-32).** `03-besttime/` still says Pro Venues is a single 50-venue package;
   the pricing page source shows a ladder (50 to 100,000 venues), which `08-costs/` uses.
3. **Two cost-report gaps (J-21, J-22).** The "100 users share one observation" answer omits that the permission for a
   shared cache is UNKNOWN, and the budget table omits BestTime's documented student and non-profit contact route.
4. **Severity calibration (J-29, J-30, J-31).** LOC-005 "critical", CAT-03 "P1" and the "likely" BestTime rating for
   major temples are stronger than their evidence.

None of these changes a launch recommendation. All four returned items can be resolved from sources already available.

## 3. Section 20 failure modes

| # | Failure mode | Finding | Verdict | Evidence |
|---|---|---|---|---|
| 1 | Invented BestTime capabilities | None found. Every capability row cites the API reference snapshot or the pricing page; conflicts between them are kept as symbols (`c_ref`, `c_filter`). Snapshot lines checked: credit table, "public business with at least 100 visitors per week", 2-4 week refresh, hourly live, free query-week within a day | Not committed | `03-besttime/OFFICIAL_CAPABILITIES.md` sections 2-5; `agent-c/besttime_docs_2026-12-31.txt` lines 17-110, 377-418, 3117 |
| 2 | Assumed unsupported geographic coverage | None. Coverage is UNAVAILABLE for every Maharashtra and Bengaluru destination in every report and both matrices (`besttime_coverage_verification` never "verified"). Two type-level likelihood ratings are stronger than their evidence (J-24, J-31) | Not committed; calibration disputed | `09-seeding/REGIONAL_LAUNCH_MATRIX.csv` (184 rows: 168 NOT VERIFIED, 14 no record, 2 ineligible) |
| 3 | Popularity confused with visitor counts | None. Unit, "no absolute visitor counts" and the cross-venue limit are stated and enforced in the comparability table | Not committed | `06-recommendations/CROWD_COMPARABILITY.md` sections 1-3; docs L80 |
| 4 | Participating users confused with attendance | None. S1 shows a count of 10 users is consistent with about 100 to 18,000 people; code never extrapolates (CI-10). I recomputed the Garwood bounds divided by the 0.1 % and 5 % shares: 96-18,390 for 10 users | Not committed | `05-crowd-intelligence/CROWD_SIMULATION_RESULTS.md` S1 |
| 5 | Statistically invalid weighting formulas | None proposed. Agents E and F reject new weights; F proposes lexicographic claim tiers; E gates every first-party use on pre-registered out-of-time validation. Existing weights (`quiet.py` 0.45/0.25/0.20/0.10, fixed confidences) are flagged as unvalidated heuristics. Strategy E's 20 % skip is labelled HYPOTHESIS | Not committed | `06-recommendations/RANKING_RECOMMENDATIONS.md` sections 2-3; `05-crowd-intelligence/HYBRID_INTELLIGENCE_STRATEGY.md` CI-08, section 6 |
| 6 | Unsupported caching behaviour | Agent C classes shared-cache permission as UNKNOWN and stale-while-revalidate is not used. But `08-costs/PAID_REQUEST_OPTIMISATION.md` section 1 answers "Yes" to sharing one observation among 100 users without carrying that permission caveat (J-21) | Partly committed | `03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3 |
| 7 | Underestimated provider costs | Not found. Formulas reproduce exactly; the steady-state bound is derived and the model is conservative where it counts Quiet Nearby demand loads that cannot spend without a hero (J-28). Strategy A counts 1 credit per interaction; a naive design that re-forecasts would cost up to 3 (J-17 note) | Not committed | Section 4.1 |
| 8 | Ignored subscription minimums | None. Basic $29 minimum, Pro Usage $99 base and the Pro Venues tiers are applied in every budget row | Not committed | `08-costs/BESTTIME_COST_MODEL.md` section 6 |
| 9 | Ignored first-party sample bias | None. A 15-factor bias table, multiplicative pass rates, adoption-growth simulation (S3) | Not committed | `05-crowd-intelligence/SAMPLE_BIAS_AUDIT.md` |
| 10 | Assumed continuous background location | None. Agent D documents single fixes, WorkManager, Doze and recommends shipping without background location | Not committed | `04-location/PRESENCE_DETECTION_AUDIT.md` sections 4-6 |
| 11 | Ignored operating-system restrictions | None. Doze, background limits, geofence latency, 100-geofence limit and Play policy are cited from official pages | Not committed | `04-location/BATTERY_AND_PRIVACY_AUDIT.md` section 6 |
| 12 | Inappropriate geofence radii | None recommended. Defaults (200/400 m) are shown to be wrong for large and dense venues; polygon-first with per-destination boundary classes is proposed. Two reports count polygons beyond the radius with different reference points (J-26) | Not committed | `04-location/DESTINATION_BOUNDARY_STRATEGY.md` |
| 13 | Geographically unsuitable alternatives | Mostly avoided (compatibility gates, water/ghat barrier rule, non-substitutable sites). The proposed 20 km city-coast and 30 km excursion radii can surface alternatives that are a different trip; F says so for excursions but still proposes the radius (J-23) | Partly committed | `06-recommendations/GEOGRAPHIC_RADIUS_STRATEGY.md` lines 132, 137 |
| 14 | Straight-line confused with travel distance | Not committed: every distance is labelled straight-line, and travel time is stated as UNAVAILABLE. One unsourced road-time figure ("about 4 to 5 hours by road", marked "not measured") should be labelled HYPOTHESIS (J-27) | Not committed (labelling nit) | `02-geography/MAHARASHTRA_CLUSTER_PLAN.md` line 42 |
| 15 | Invented destination data | None. New candidates carry blank coordinates and HYPOTHESIS; all 170 existing ids join to real records | Not committed | `agent-j/check_shortlist.out` |
| 16 | Missing private datasets assumed empty | None. Phase 0 located, checksum-verified and inspected the release dump; owner-held curated lists are recorded as UNAVAILABLE, not as absent | Not committed | `00-preflight/DATASET_DISCOVERY.md` section 1 |
| 17 | Unnecessarily expensive infrastructure | None. PostgreSQL-only design defended against Redis, Kafka and Celery with the existing job queue, advisory locks and single flight | Not committed | `08-costs/PAID_REQUEST_OPTIMISATION.md` section 3 |
| 18 | Premature geographic expansion | None. Scenario A (54 destinations, 4 clusters) first; B and C gated; excursions held | Not committed | `02-geography/REGIONAL_COVERAGE_STRATEGY.md` sections 1, 6 |
| 19 | Ignored image licensing | None. Per-file licence checks, credit on every surface, no hotlinking, no scraping, contributor licence gap, ASI rules | Not committed | `07-enrichment/CONTENT_SOURCING_STRATEGY.md`; `PHOTO_REQUIREMENTS.md` section 4 |
| 20 | Duplicated the integration audit | Limited. Phase 0 scoped the overlap; agents re-checked only the eight listed findings and those their own areas touch (FINDING-1010, 4001-4003). Some UI surface inventory in `07-enrichment` and `10-experience` overlaps PR #16's screen work, but is used for destination content and first-session questions only | Not materially committed | `00-preflight/REPOSITORY_SNAPSHOT.md` section 6 |

## 4. Independent validation

### 4.1 Cost formulas (recomputed)

All values below are my recomputation from the documented formulas (`agent-j/recompute_costs.out`); every one equals the
reported value.

| Quantity | Reported | Recomputed |
|---|---|---|
| Strategy B, 54 destinations, typical, credits/month at 100 / 1,000 / 10,000 DAU | 2,362 / 4,317 / 4,425 | 2,362 / 4,317 / 4,425 |
| Pro Usage USD for those | 120 / 138 / 139 | 120.3 / 137.8 / 138.8 |
| Footprint B (113) | 3,333 / 7,971 / 9,256 | same |
| B at 1,000 DAU for 25 … 1,000 destinations | 2,046 … 26,769 | same |
| F at 1,000 DAU for 25 … 1,000 destinations | 1,649 … 9,716 | same |
| Strategy A credits / USD | 20,493 / 204,930 / 2,049,300; $252 / $834 / $2,678 | same |
| Sensitivities (`m`, `λ`, `c_ref`, 16 hours, 1-day negative cache, `α`) | `BESTTIME_COST_MODEL.md` section 5 | same |
| Strategies at 100 DAU (requests/day, credits/month) | A 675/20,493; B 75/2,362; C 142/4,426; D 84/2,664; E 68/2,174; F 28/921 | same |
| 10 DAU (COST-03) | about 760 | 758 |
| Upper bound, N = 54 | about 4,400; about 19,600 with `m = λ = 1` | 4,426; 19,671 without and 20,065 with the 2 % failure uplift. The second figure is slightly low (rounding, not material) |
| ₹ conversions at ₹93.64 | $96 → 8,989 / 10,608 incl GST; $119 → 11,143 / 13,149 | same |
| Budget rows | ₹1,000 → $10.68; ₹5,000 → $53.40, 1,334 Basic credits, about 440 forecast-only destinations | same (441) |
| Validation plan cap | 36 credits; $1.44 Basic, $0.32 Pro Usage | same |
| Live example | 18,000 credits → $138 + $99 | same |
| Content effort | A 27/54/108 h, B 57/113/226 h, C 92/184/368 h | same |
| Photo storage | 0.12 / 0.24 / 0.4 GB | 0.11 / 0.24 / 0.39 GB |
| Egress | 1.2 TB, about $120 | same |
| Monthly totals with hosting | ₹4,120 … ₹23,977 | same |

I also checked a model assumption the formulas depend on. The no-live term `L/(1+L)` (at most one call per day) is right in
steady state: the no-live streak is never reset by another miss, so after three misses every later miss renews the 24 h
cooldown (`backend/app/domains/crowds/besttime/service.py:507-511`). A "closed" reading resets the streak, so a venue whose
typical week has expired (BT-002) can cost up to three calls a day. The effect is small and the model's `m`, `λ`
uncertainty dominates.

### 4.2 Provider claims

| Claim | Check | Verdict |
|---|---|---|
| Plans: Basic $29 minimum, $0.04/credit, no live; Pro Usage $99 + 0.009/0.006/0.001; Pro Venues $96 for 50 | Pricing page fetched 2026-12-31 | Confirmed |
| Pro Venues ladder $66 (1), $96 (50), $119 (100), $149 (500), $249 (1,000) … $2,999 (100,000) | `agent-h/pricing_2026-12-31.html`, `<select id="pricing-venues">` `data-price`/`data-venues` | Confirmed. `03-besttime/` still contradicts it (J-32) |
| Credit table: forecast 2 / 1, live 1, query 1, venue filter 1 per 10, search 1 or 5 per 20 | Snapshot lines 377-418 | Confirmed |
| Pricing page: forecast by venue id 1, Venue Filter 1 per venue, search example 45 credits | Pricing page | Confirmed; the conflict is correctly kept as a symbol |
| Eligibility "public business with at least 100 visitors per week"; live "select high-traffic venues"; refresh every 2-4 weeks; live every clock hour | Snapshot lines 17-40, 78-110 | Confirmed |
| Query week free within one day of a new forecast | Snapshot line 3117 | Confirmed (ROVA's record disagrees; kept as conflict) |
| `venue_live_forecasted_delta` parsed and never read by ROVA | `git grep` on `main`: parsed `client.py:390`, stored `service.py:519`, no reader | Confirmed |
| ROVA probe record: 31 venues, 22 matched; India 6 tested, 3 matched, live 0 of 2; worldwide live 6 of 10 | `docs/backend/besttime/coverage_sample.json` | Confirmed |
| Pricing page "student project / non-profit: contact us" and "free credits or a discount for a backlink" | Pricing page | Not mentioned in any report (J-22) |

### 4.3 Proposed launch blockers

| Blocker (source) | Check | Verdict |
|---|---|---|
| Explore renders no destinations (FINDING-510; UX-01, Agent I) | `ExploreHome.sections` is built (`ExploreViewModel.kt:312-317`) and no file in `android/feature/explore/src/main` reads it | Confirmed blocker |
| Quiet Nearby has no hero without 3 community savers (UX-02) | `community_min_cohort = 3` (`config.py:147`); hero only from `nearbyFavouriteItems()` (`QuietNearbyViewModel.kt:264-266`) | Confirmed |
| No publication mechanism (G2; Agent I) | Every `status = 'active'` record is served; refresh inserts new records active | Confirmed. Whether the fix needs a schema change is disputed (disagreement D1) |
| No content write path (Agent G, I) | Admin `PATCH` sets only `status`, `is_hidden_gem` | Confirmed |
| OSM hours served as verified (FINDING-1006) | `upsert.py` stamps `hours_verified_at = now()` when hours exist | Confirmed |
| Ledger caps 100/200 a month below launch need (COST-03) | `config.py:129-133` | Confirmed |
| No BestTime coverage measured (BT-001) | Dump and repository | Confirmed |
| Background-location Play policy (LOC-005) | Play Help pages | Facts confirmed; a blocker only if the release keeps `ACCESS_BACKGROUND_LOCATION` (J-29) |
| Unmerged paid-call protections (BT-008) | Branch diffs as described | Confirmed |

### 4.4 Source combinations

The recommended combinations are sound: one displayed value has exactly one source and one scale; precedence, never
averaging; "quieter than usual" only from same-venue live versus typical; cross-venue "quieter" only from absolute
counts; first-party data internal until pre-registered gates G1 to G8 pass. I confirmed in code that the only current
cross-venue guard excludes `provider_live` alone (`quiet.py`, `comparable = o_ok and "provider_live" not in (...)`), so
FINDING-1004 is open for contributor and mixed bases as Agents E and F report.

One refinement for Agent K: `SOURCE_PRIORITY_MATRIX.md` row "quieter alternative", priority 1 ("two LIVE OBSERVED counts
with capacities"), supports "fuller or emptier against stated capacity", not "less crowded"; `CROWD_COMPARABILITY.md`
section 3 already says so. The two tables should use the same wording.

### 4.5 Privacy

The design findings hold: on-device polygon checks, no coordinates in presence, 45-minute expiry, withdrawal purge,
religious sites excluded, discovery coordinates rounded to 3 decimals. Two report-level issues:

* **J-33.** `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv` lines 2288, 2298 and 2302 and
  `07-enrichment/ENRICHMENT_REQUIREMENTS.csv` lines 2373, 2382 and 2386 name three public figures' homes (OSM
  `[withheld-residence-14]`, `[withheld-residence-10]`, `[withheld-residence-03]`), the inventory with coordinates to six decimals.
  `10-experience/REGIONAL_USER_JOURNEYS.md` line 21 names one of them. Agent F withheld these names deliberately
  (`QUIET_ALTERNATIVE_AUDIT.md` lines 139-143), and Agent A withheld four similar ones. The audit is not consistent with
  its own rule. The data is public OSM data, so the risk is moderate, but the reports should not publish it.
* `00-preflight/RESEARCH_LIMITATIONS.md` lines 25-30 record the lengths of three credentials. Lengths are not secret values
  and nothing was exposed; the consolidation should not repeat them.

### 4.6 Destination coverage claims

Catalogue counts, cluster counts, shortlist composition and alternative-density counts reproduce. Absence claims for
Siddhivinayak (Prabhadevi), Dagdusheth, Church Street, Brigade Road, Commercial Street, Colaba Causeway, Mapro, Charlotte
Lake and Kolaba Fort hold under a name search of the raw extract (the one "Siddhivinayak" hit is the Siddhatek temple).
"No plain Bengaluru, Bangalore, Lonavala, Matheran, Mahabaleshwar or Alibaug place record" holds against `places.tsv`.
Agent A's duplicate tiers miss same-name records whose points are far apart; Juhu Beach (points 2.2 km apart) is the
clearest case, which Agents B, C, D, F and I all treat as a duplicate (J-25).

## 5. High-severity findings reviewed

| Finding | Severity | Code or source re-checked | Verdict |
|---|---|---|---|
| CAT-01 catalogue has no launch content | P1 | Inventory recount | ACCEPTED (J-01) |
| CAT-02 flagship places missing | P1 | Raw-extract name search | ACCEPTED (J-02) |
| CAT-03 lists dominated by parks, nearest-200 cap | P1 | `discovery/router.py` | RECLASSIFIED to P2 (J-30) |
| BT-001 no verified coverage | P1 | `coverage_sample.json` | ACCEPTED (J-03) |
| LOC-001 presence has no consumer | high | `presence.py:1-5`; `git grep VenuePresence` | ACCEPTED (J-06) |
| LOC-002 edge rule makes most venues unconfirmable | high | `VenueShape.kt` `selectVenue`; `agent-d/geofence_calc.out` | ACCEPTED (J-07) |
| LOC-003 excursion clusters and streets lack boundaries | high | Calc output | ACCEPTED (J-08) |
| LOC-005 Play background and fine location | critical | Play Help 17033915, 9799150 | RECLASSIFIED (J-29) |
| BT-002, BT-008, BT-011 | P2/P3 | `service.py`, `config.py`, `git grep getTypicalWeek` | ACCEPTED (J-04, J-05; BT-011 confirmed at `service.py:961-969`) |
| QA-02 / CI-05 (FINDING-1004), QA-04 (FINDING-3500), UX-01 (FINDING-510), UX-02 | verdict-level | Code lines cited | ACCEPTED (J-10, J-11, J-13, J-14) |
| COST-01, COST-03, COST-11 | headline | Snapshot, config, recomputation | ACCEPTED (J-15, J-16, J-17) |
| COST-02 | headline | Rights doc | PARTIALLY ACCEPTED (J-21) |

## 6. Returned for targeted reinvestigation (round 1)

| Id | Report | What must be checked or changed |
|---|---|---|
| J-33 | `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv` (lines 2288, 2298, 2302); `07-enrichment/ENRICHMENT_REQUIREMENTS.csv` (2373, 2382, 2386); `10-experience/REGIONAL_USER_JOURNEYS.md` (21); `01-catalogue/CATALOGUE_FINDINGS.json` CAT-09 | Withhold the three names as Agent A did for four others; add their OSM refs to CAT-09; scan `tourist_attraction`, `park` and `shopping_mall` names in the inventory for other personal homes (words such as "House", "Bungalow", "Residence", "Villa") and apply the same rule |
| J-32 | `03-besttime/OFFICIAL_CAPABILITIES.md` line 105 (section 5.2); `03-besttime/CREDIT_CONSUMPTION_MATRIX.md` lines 91-94 | Replace the single 50-venue description with the documented ladder from `agent-h/pricing_2026-12-31.html`, or point to `08-costs/BESTTIME_COST_MODEL.md` section 2, so the two provider reports agree |
| J-21 | `08-costs/PAID_REQUEST_OPTIMISATION.md` line 9; `08-costs/BESTTIME_COST_MODEL.md` line 17 (COST-02) | State that showing one fetched observation to many users is technically implemented but its permission is UNKNOWN and REQUIRES AUTHORISED PROVIDER VALIDATION (`03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3), and what the cost figures become if per-user retrieval were required (strategy A) |
| J-22 | `08-costs/BESTTIME_COST_MODEL.md` section 6 (lines 155-160) | Record the pricing page's student and non-profit contact route and backlink credit offer as an unpriced option for the ₹0 to ₹5,000 rows, without assuming any discount amount |

## 7. Preserved disagreements

| Id | Subject | Positions | Reviewer position | Who decides |
|---|---|---|---|---|
| D1 | Is a schema change required before seeding? | Agent A: a configured id list suffices, no column (`DATABASE_CAPABILITY_MATRIX.md:44`). Agents B and I: a publication or curation table (`REGIONAL_COVERAGE_STRATEGY.md:64`; `DESTINATION_SCHEMA_MAPPING.md:70-75`) | Either way a code change on every read path is needed; status toggling alone fails on refresh. The table is the more durable option, but "genuinely required" is an architecture choice, not a proven necessity | Product owner and implementation lead |
| D2 | BestTime likelihood for major temples | Agent C: "Likely" (`DESTINATION_TYPE_FEASIBILITY.md:42`). Agent B: "Mixed" (`DESTINATION_CATEGORY_MATRIX.md:28`) | "Uncertain": no religious site was ever probed, and Taj Mahal was not forecastable | Controlled validation |
| D3 | Context radii for coast (20 km in a city) and excursions (30 km) | Agent F (`GEOGRAPHIC_RADIUS_STRATEGY.md:132, 137`) | Not as defaults without the travel gate and user-distance cap; an excursion switch is a different trip, as F states | Product owner, after usage data |
| D4 | LOC-005 severity | Agent D: critical | Split: background location high and a release blocker only if kept; fine-location declaration a dated compliance task (2027-01-27, 60-day self-extension) | Product owner |
| D5 | CAT-03 severity | Agent A: P1, "first screen" | P2: Android `main` renders no Explore destinations, so the park-dominated list reaches users through Quiet Nearby, map and API lists | Agent K |

## 8. Notes for Agent K (consolidation)

* Founder questions 4 and 5 ask for **verified** destinations. The answer is 0 reviewed or curated destinations in each
  region; 4,231 Maharashtra and 1,130 Bengaluru-city records exist as unreviewed OSM records. Do not present the record
  counts as verified destinations.
* Question 16: technically yes, for one record within one clock hour (single flight and shared cache, statically verified,
  repository test not run here); permission for a shared cache is unanswered by BestTime.
* Question 17: quote the cost model with its assumptions (`m = 0.6`, `λ = 0.3` are assumptions, not measurements) and the
  Pro Venues flat-fee alternative, whose slot rules are undocumented.
* Use Agent D's count of polygons beyond the radius (326 MH / 119 BLR, measured from the representative point the code
  uses), not Agent A's centroid-based 301 / 102 (J-26).
* Keep the HYPOTHESIS label on `expected_after_crowd_validation` counts (J-24) and on all type-level coverage ratings.
* The reported fixture check (920 / 0) has no retained log; cite it as reported (J-34).
