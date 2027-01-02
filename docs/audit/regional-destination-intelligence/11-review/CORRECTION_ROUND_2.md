# Correction round 2

Phase 5, round 2 of at most 2. Date 2026-12-31. Audit base `main` at `63bcb0e`; corrections made on
`audit/regional-destination-intelligence` after review commit `ab9dbb4` (review of `de3aa52`). Input:
`review-gate.json` (verdict CHANGES_REQUESTED, round 2), `DISPUTED_FINDINGS.json` and `INDEPENDENT_REVIEW.md`
section 0. Only J-33 was returned, and only J-33 was reworked. No application code, schema, database or configuration
was touched. No BestTime endpoint was called and no credit was used. The only external reads were public
OpenStreetMap API 0.6 tag lookups for 19 nodes and one way. Scratch scripts and their output are in
`.agents/tasks/rova-regional-destination-audit/phase5-r2/`, outside the worktree, and are not committed.

## J-33: names of private homes published in the reports (residual)

**Dispute.** Round 1 withheld six names but scanned only `tourist_attraction`, `park` and `shopping_mall`. The
reviewer found three `castle` records whose names state an individual's house (`[withheld-residence-02]`,
`[withheld-residence-05]`, `[withheld-residence-11]`) and asked for them to be withheld, or kept with an OSM-tag reason why one is a
public heritage site. The reviewer also asked for the scan to cover every remaining category, with its scope recorded
in `DATA_COMPLETENESS_REPORT.md` section 4 and the counts updated.

**What was checked.**

* The OSM tags of the three records (OpenStreetMap API 0.6, `api.openstreetmap.org/api/0.6/nodes.json`,
  OpenStreetMap contributors, ODbL, accessed 2026-12-31; tags can change after this date). Each is version 1.
  `[withheld-residence-02]` has only `historic=manor` and a name. `[withheld-residence-05]` has only `historic=castle` and a
  name. `[withheld-residence-11]` has `historic=castle`, `addr:housenumber` and `name:en`. None carries `heritage`,
  `wikidata`, `wikipedia`, `tourism`, `building` or `start_date`, so OSM gives no reason to keep any of them as a
  public heritage site. A script compared the creating account's display name with the words of each record name and
  printed only true or false: true for `[withheld-residence-02]` and `[withheld-residence-11]`, false for `[withheld-residence-05]`. This
  confirms the reviewer's observation without reproducing account names.
* A residence-word scan of all 5,491 inventory records in all 33 stored categories
  (`phase5-r2/residence_scan_all.py`). The word list extends round 1's list with residency, sadan, kothi, wada, wadi,
  haveli, home, CHS, co-op, tower, heights, enclave, estate, manzil, mahal, kutir, bangla, ghar, griha, nest, lodge,
  manor, niketan, nilaya, kunj, dham, palace and rajwada. It also matches possessive forms and the OSM subcategory
  `manor`. It returned 245 records. Each record outside the three round 1 categories was read by name, and so were
  the new-word hits inside them.
* The OSM tags of the closest other candidates (`phase5-r2/osm_tags.py`, which prints tags with contact values and
  account names suppressed). These were the eight named Mumbai buildings typed `castle`, `[withheld-residential-building-01]`,
  `[withheld-residential-building-02]`, `[withheld-residential-building-03]`, `[withheld-residential-building-04]`, `[withheld-residential-building-05]`, `[withheld-residential-building-06]`,
  `[withheld-residential-building-07]`, `[withheld-residence-06]` and `[withheld-residential-building-08]`. None carries personal contact tags.
* The effect on Agent F's simulation. An unmodified copy of the reviewer's `agent-j/r2_density.py` re-run of
  `agent-f/density.py` was run with output in `phase5-r2/` and compared with the committed
  `06-recommendations/ALTERNATIVE_DENSITY_MATRIX.csv`.

**Result.** The rule was applied to four records. Their names are now `[withheld: private residence or personal
address]`, `name_en` is blank, and the inventory flag `private_residence_suspect` is added. The id, coordinates and
OSM ref are kept, as for the first ten. In the enrichment CSV the owner decision becomes "private residence or address
suspect: deactivate".

| OSM ref | Category | Basis | Evidence class |
|---|---|---|---|
| `[withheld-residence-02]` | castle (`manor`) | Name is a person's name plus "house"; no heritage tag; the creating account shares a word with the name | VERIFIED (stored name), DOCUMENTED (OSM tags), HYPOTHESIS (private home) |
| `[withheld-residence-05]` | castle | Name is a given name plus "Villa"; no heritage tag | VERIFIED (stored name), DOCUMENTED (OSM tags), HYPOTHESIS (private home) |
| `[withheld-residence-11]` | castle | Name is a family name plus "Villa"; OSM house number; the creating account shares a word with the name | VERIFIED (stored name), DOCUMENTED (OSM tags), HYPOTHESIS (private home) |
| `[withheld-residence-06]` | castle | Name is a given name plus "Manzil" (house); no heritage tag. Found by the extended scan, not named by the reviewer; same pattern and city as `[withheld-residence-05]` | VERIFIED (stored name), DOCUMENTED (OSM tags), HYPOTHESIS (private home); withheld as a precaution |

Read and kept, with reasons recorded in section 4:

* Named multi-occupancy buildings and housing societies typed `castle`, `viewpoint`, `theme_park` or `market`. The
  reviewer listed these in section 0.3. Their tags carry street addresses but no personal contact tags, and Agent A's
  rule keeps building names. They remain non-visitor records for CAT-09.
* Convents and religious houses, palaces and wadas that are museums or forts, and a garden named after an office.
* `[withheld-residential-building-05]`, a family name or the village-office title Patil plus "Wada", tagged `historic=monument`.
* `[withheld-residential-building-07]`, a family name only, tagged `historic=manor` and `access=permissive`.

The last two are the closest calls. Neither name states an individual's house, and the tags point to a monument and
to permitted access, so they were kept. Either may still be a family home (HYPOTHESIS).

The simulation changes 10 of 184 rows by one survivor each against the committed matrix. Six are the round 1 rows the
reviewer reported. The four new ones are LONAVALA-KHANDALA rows near `[withheld-residence-11]`: `RB-058`, `RB-064` and
`RB-065` lose one at their applied 20 km radius and at 30 km, and `RB-059` loses one at 30 km. No
`catalogue_alternatives_verdict` or `curated_pool_verdict` changes (SIMULATED). The matrix CSV was not rewritten.
`QUIET_ALTERNATIVE_AUDIT.md` records the difference.

After the edits, none of the four names appears in any file under `REPORT_ROOT`. The inventory has 14 rows withheld
and 14 flagged `private_residence_suspect`. The non-shortlist `owner_decision` counts are 5,136 / 178 / 14 (sum
5,328).

**Files changed.**

* `01-catalogue/EXISTING_DESTINATION_INVENTORY.csv`: four rows (name, name_en, quality_flags).
* `07-enrichment/ENRICHMENT_REQUIREMENTS.csv`: four rows (name, owner_decision).
* `01-catalogue/DATA_COMPLETENESS_REPORT.md`: withheld count (10 to 14) in the opening section, and in section 4 a
  round 2 list with the scan scope (all 33 categories, word list), the four records and the records read and kept.
* `01-catalogue/CATALOGUE_FINDINGS.json`: CAT-09 summary and evidence (the four refs, 14 withheld, the scan scope).
* `07-enrichment/DESTINATION_CONTENT_REQUIREMENTS.md`: unpublished split 5,140 / 178 / 10 to 5,136 / 178 / 14.
* `06-recommendations/QUIET_ALTERNATIVE_AUDIT.md`: the round 2 records and the measured simulation difference.

**Remaining disagreement and limits.** None with the reviewer on the three named records. The fourth record,
`[withheld-residence-06]`, was withheld on this round's own judgement and the reviewer has not seen it. The scan is
word-based. A private home whose name has no residence word, such as a bare family name, is found only by reading
the record, and the 2,528 parks were not read row by row beyond the scan hits. The limits recorded in round 1 still
apply. The withheld rows keep six-decimal coordinates, the names remain in branch history, and nothing was checked on
the ground.

## Files not edited

`INDEPENDENT_REVIEW.md`, `DISPUTED_FINDINGS.json`, `REVIEW_VERDICT.md` and `review-gate.json` are unchanged.
`agent-x/first_user_sim.txt` and other git-ignored scratch outputs outside `REPORT_ROOT` were left unchanged.
