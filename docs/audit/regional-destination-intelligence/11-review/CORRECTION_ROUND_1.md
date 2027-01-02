# Correction round 1

Phase 5, round 1 of at most 2. Date 2026-12-31. Audit base `main` at `63bcb0e`; corrections made on
`audit/regional-destination-intelligence` after review commit `c8ceccd`. Input: `review-gate.json` (verdict
CHANGES_REQUESTED), `DISPUTED_FINDINGS.json` and `INDEPENDENT_REVIEW.md`. Only the four findings returned for
reinvestigation (J-33, J-32, J-21, J-22) were reworked. No application code, schema, database or configuration was
touched. No BestTime endpoint was called and no credit was used. The only external reads were the public BestTime
pricing page snapshot already saved by Agent H and one read of public OpenStreetMap node tags.

## J-33: names of private homes published in the reports

**Dispute.** Agent A withheld four names that identify a private home or flat address, but three records naming
public figures' homes in Mumbai (`[withheld-residence-14]`, `[withheld-residence-10]`, `[withheld-residence-03]`) were published with names
in the inventory, the enrichment CSV and one simulated journey tile. Agent F had already withheld them.

**What was checked.**

* The inventory rows and the enrichment rows by record id. The three names appeared only in
  `EXISTING_DESTINATION_INVENTORY.csv`, `ENRICHMENT_REQUIREMENTS.csv` and `REGIONAL_USER_JOURNEYS.md` line 21 of
  the committed reports. Among the git-ignored scratch outputs under `agent-f`, `agent-g`, `agent-i` and `agent-x`,
  only `agent-x/first_user_sim.txt` contains one of the names. It is outside `REPORT_ROOT`, is never committed, and
  was left unchanged.
* A name scan of all 234 `tourist_attraction`, 2,528 `park` and 293 `shopping_mall` inventory records for residence
  words (house, bungalow, residence, villa, mansion, apartment, flat, niwas, bhavan, farm, cottage, society and
  similar), for possessive and title forms of personal names, and for well-known Mumbai celebrity home names.
* The public OSM tags of the candidates (OpenStreetMap API 0.6, OpenStreetMap contributors,
  `https://api.openstreetmap.org/api/0.6/nodes`, accessed 2026-12-31; ODbL data; tags can change after this date).

**Result.** The rule was applied to six records. Their names are now `[withheld: private residence or personal
address]`, `name_en` is blank, and the inventory flag `private_residence_suspect` is added. The id, coordinates and
OSM ref are kept, as for Agent A's four. In the enrichment CSV the owner decision becomes "private residence or
address suspect: deactivate".

| OSM ref | Category | Basis | Evidence class |
|---|---|---|---|
| `[withheld-residence-14]` | tourist_attraction | Name states a public figure's house | VERIFIED (stored name) |
| `[withheld-residence-10]` | tourist_attraction | Name states a public figure's house; OSM `building=apartments` | VERIFIED (stored name), DOCUMENTED (OSM tag) |
| `[withheld-residence-03]` | tourist_attraction | Name states a public figure's house | VERIFIED (stored name) |
| `[withheld-residence-13]` | tourist_attraction | Name is a family's mansion; OSM has only a name and `tourism=attraction` | HYPOTHESIS that it is a private home; withheld as a precaution |
| `[withheld-residence-01]` | park | Name states an individual's farm house | VERIFIED (stored name) |
| `[withheld-residence-08]` | park | Named apartment building; OSM carries a house number and personal contact tags (not reproduced) | DOCUMENTED (OSM tags) |

Read and kept: parks that only honour a person (for example `Dr. Ambedkar Park`), society and apartment common areas
(Agent A already lists them as a group in CAT-09 without withholding), and farm or estate names with no residence
word (for example `node/12878347456`, `node/5316062222`), which may be commercial venues. This is a judgement from names
and OSM tags; nothing was checked on the ground.

**Files changed.**

* `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv`: six rows (name, name_en, quality_flags).
* `07-enrichment/ENRICHMENT_REQUIREMENTS.csv`: six rows (name, owner_decision).
* `10-experience/REGIONAL_USER_JOURNEYS.md`: the Juhu Beach tile now shows the withheld label and OSM ref.
* `01-catalogue/CATALOGUE_FINDINGS.json`: CAT-09 summary, evidence classes and the six refs.
* `01-catalogue/DATA_COMPLETENESS_REPORT.md`: withheld count (4 to 10) and section 4 list with the scan method.
* `07-enrichment/DESTINATION_CONTENT_REQUIREMENTS.md`: unpublished-record split (5,146 / 178 / 4 to 5,140 / 178 / 10),
  recounted from the CSV.
* `06-recommendations/QUIET_ALTERNATIVE_AUDIT.md`: note that the three original records are now flagged, and that
  the simulation did not exclude the three added ones.

**Remaining disagreement and limits.** None with the reviewer on the three named records. Two limits remain.
The coordinates of the ten records are still published at six decimals; the reviewer's check asked only for names,
and Agent A's rule keeps coordinates, so they were left. The product owner may decide to truncate them. Agent F's
simulation (`agent-f/density.py`) excluded only the original three refs, so survivor counts near `[withheld-residence-13]`,
`[withheld-residence-01]` or `[withheld-residence-08]` may be one too high; they were not recomputed.

## J-32: Pro Venues described as a single 50-venue package

**Dispute.** `03-besttime/OFFICIAL_CAPABILITIES.md` section 5.2 and `03-besttime/CREDIT_CONSUMPTION_MATRIX.md`
section 4 described Pro Venues as $96 for 50 venues, while `08-costs/BESTTIME_COST_MODEL.md` section 2 documented a
ladder.

**What was checked.** The saved pricing page source `agent-h/pricing_2026-12-31.html` ("Foot Traffic API Pricing ·
BestTime", BestTime, `https://besttime.app/subscription/pricing`, read 2026-12-31). `<select id="pricing-venues">` has
eight options: 1 venue $66, 50 $96, 100 $119, 500 $149, 1,000 $249, 5,000 $399, 20,000 $999, 100,000 $2,999 a month.
Filter and Search allowances scale with the tier (`data-filter`, `data-search`, for example 100,000 and 50 at 50
venues). The visible text shows only the $96 default and says live is included for package venues. Limitation: a
marketing page; slot-counting rules are not documented.

**Evidence class.** DOCUMENTED (pricing page source). Slot counting for unforecastable venues, behaviour at the slot
limit and mid-month pro-rating: REQUIRES AUTHORISED PROVIDER VALIDATION.

**Files changed.**

* `03-besttime/OFFICIAL_CAPABILITIES.md` section 5.2: the plan row lists the ladder; a note gives the source and the
  undocumented points and points to `08-costs/BESTTIME_COST_MODEL.md` section 2.
* `03-besttime/CREDIT_CONSUMPTION_MATRIX.md` section 4: the cap sentence uses the tiers instead of a single package.
* `03-besttime/CACHING_AND_USAGE_RIGHTS.md` question 9: "one of the 50 monthly slots" becomes "one of the tier's
  monthly venue slots".
* `03-besttime/BESTTIME_FINDINGS.json` SRC-2 claims: the ladder.
* `08-costs/BESTTIME_COST_MODEL.md` section 2: records that the `03-besttime` files are now aligned.

**Remaining disagreement.** None.

## J-21: sharing one paid observation across 100 users

**Dispute.** `08-costs/PAID_REQUEST_OPTIMISATION.md` section 1 answered "Yes" and COST-02 relied on a shared cache
without the caveat that BestTime's permission for it is not established.

**What was checked.** `03-besttime/CACHING_AND_USAGE_RIGHTS.md` section 3: showing cached BestTime data to many users is
neither permitted nor forbidden explicitly (HYPOTHESIS that it is permitted; REQUIRES AUTHORISED PROVIDER
VALIDATION); the clarification e-mail is unsent (`docs/backend/besttime/SPRINT2_REPORT.md:14`, as cited there). The
strategy A figures in `08-costs/REFRESH_STRATEGY_COMPARISON.md` section 2 and COST-11. The pricing page snapshot for
what Pro Venues includes. The technical mechanism was not re-examined; the reviewer accepted it.

**Evidence class.** Mechanism STATICALLY VERIFIED (unchanged; repository test not run). Permission HYPOTHESIS,
REQUIRES AUTHORISED PROVIDER VALIDATION. Per-user costs ESTIMATED (existing model, default assumptions).

**Files changed.**

* `08-costs/PAID_REQUEST_OPTIMISATION.md` section 1: the answer separates technical feasibility from permission and
  states that strategies B to F all depend on the shared cache. If one retrieval per user view were required,
  strategy A applies: 20,493, 204,930 and 2,049,300 credits a month at 100, 1,000 and 10,000 DAU ($252, $834, $2,678
  on Pro Usage). A Pro Venues tier stays at a flat $119 for 100 venues, but at 10,000 DAU the assumed-peak load nears
  the 300-a-minute rate limit and heavier patterns exceed it.
* `08-costs/BESTTIME_COST_MODEL.md` COST-02: the permission caveat, its evidence class, and the pointer to COST-11.

**Remaining disagreement.** None. The permission question stays open until BestTime answers in writing. Whether a
per-user rule would still allow unlimited Pro Venues calls is also unknown, and the report says so.

## J-22: student, non-profit and backlink offers missing from the budget table

**Dispute.** The budget table in `08-costs/BESTTIME_COST_MODEL.md` section 6 did not mention the pricing page's
student and non-profit contact route or its backlink offer.

**What was checked.** The same pricing page snapshot. Its footer reads "Working on a student project? Are you a
non-profit? Contact us" and "Get free credits / a discount by posting a backlink to BestTime.app on your website". It
also offers a 20 % referral revenue share. No amount, eligibility rule, duration or effect on live access is given.

**Evidence class.** DOCUMENTED that the routes exist. Their value and ROVA's eligibility REQUIRE AUTHORISED PROVIDER
VALIDATION. No discount amount is assumed.

**Files changed.** `08-costs/BESTTIME_COST_MODEL.md` section 6: a paragraph after the table records both routes as
unpriced options for the ₹0 to ₹5,000 rows. It states that they change no row, that asking is a founder decision and
that a backlink is a public statement on ROVA's website. It also notes that the referral share is income, not a
discount, and is not modelled. `PAID_REQUEST_OPTIMISATION.md` has no budget-plan discussion, so it was not changed.

**Remaining disagreement.** None.

## Files not edited

`INDEPENDENT_REVIEW.md`, `DISPUTED_FINDINGS.json`, `REVIEW_VERDICT.md` and the gate file were not modified.
