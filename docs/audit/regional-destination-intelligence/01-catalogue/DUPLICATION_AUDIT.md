# Duplication audit

Agent A. Candidates are computed from actual records (VERIFIED that the records and their names and geometry exist).
Whether two records are the same real place was **not** verified on the ground; the groups are review candidates.

## 1. What already prevents duplicates

| Mechanism | When | Evidence |
|---|---|---|
| Shared name key plus compatible category, with relation membership, 80 % polygon overlap, point inside polygon, or points within 100 m | import | `backend/app/domains/discovery/venues/staging.py:479-598`, `config/venue_rules.yaml` `dedup` |
| Stable ids through `destination_osm_refs` | re-import | `venues/upsert.py:58-142` |
| `UNIQUE(source_id, source_ref)` | database | `models.py:119` |
| Name-based suppression in API lists or Quiet Nearby | **none** on `main` or `perf-batch3` | search of `crowds/quiet.py`, `discovery/service.py`, `discovery/router.py` |

India run 5 merged 513 duplicates (91 points, 80 polygons, 335 points in polygons, 7 relation members; VERIFIED
from the run record).

## 2. Method

All pairs of records within 5 km in MH, BLR and BLR-out (5,491 records). Name keys use the importer's algorithm
on `name`, `alt_names` and every localized name, so cross-script matches are found. Pairs where both names are
generic words only are ignored. Script: `agent-a/analyze.py`.

| Tier | Rule |
|---|---|
| Likely | Same name key, compatible category, within 300 m (100 m for common names such as `BBMP Park`); same name key, other category, within 100 m; polygons overlapping at least 80 % with related names; similar spelling (ratio ≥ 0.85, same digits) within 100 m |
| Review | Same name, 300 m to 1 km; same name without the category word within 1 km; similar spelling 100 to 300 m |
| Parent and child | Point inside another record's polygon with a related name |

## 3. Results

| Scope | Likely groups | Records in them | Surplus records | Records in review only | Records with a parent-child candidate |
|---|---|---|---|---|---|
| MH | 66 | 133 | 67 | 117 | 51 |
| BLR | 24 | 58 | 34 | 39 | 12 |
| BLR-out | 2 | 4 | 2 | 0 | 0 |

Also: 42 pairs of records lie within 5 m of each other (any name), and 178 pairs share a name 1 to 5 km apart or
with unrelated categories (132 MH, 46 BLR). The latter are mostly different places, but a list shows identical
labels.

The likely surplus is about 1.6 % of MH and 3 % of BLR records. Columns `duplicate_candidate_group` and
`quality_flags` in the inventory CSV identify the records; `agent-a/pairs.csv` holds the pairs.

## 4. Why the importer kept them

| Pattern | Examples (OSM refs) |
|---|---|
| Same site, categories not in one compatible set | Shri Gondeshwar Temple religious_site `way/410830577` and park `way/1184821494`; Freedom Park park `way/36884560` and tourist_attraction `node/665067315`; Bandra Fort fort `way/654567861` and park `way/39490158`; Lohgad mountain_peak `node/810377785` and लोहगड fort `node/9197072319` |
| Adjacent polygons with one name (no polygon adjacency rule) | several `Laxman Rao Park` ways (BLR), `Trees` ways |
| Spelling variants | Yeshwantpur/Yeshwanthpur Market `node/6796355254`, `way/249906113`; National Gallery of Modern Art(s) `way/121883110`, `way/121883114` |
| Different category noun | August Kranti Maidan/Garden `way/40748778`, `way/481156374`; Amanora Town Centre/Mall `way/224711847`, `way/224711846` |
| Sub-features as separate destinations | Bandra Fort Amphitheatre `node/346611983` inside `way/39490158`; 124 numbered caves and stones |

## 5. Duplicate risk from planned enrichment (STATICALLY VERIFIED)

`ingest_bbox` upserts only on `(wikidata source, QID)` and never looks for an existing OSM venue
(`backend/app/domains/discovery/ingestion.py:282-307`). OSM venues do not store their QID. The importer links a
Wikidata destination to an OSM object only when the Wikidata row **already exists** at import time
(`venues/upsert.py:85-95`), and objects already in `destination_osm_refs` resolve to their OSM destination first
(`upsert.py:61-74`). Running the Wikidata job against the loaded catalogue would therefore create a second record
for places already present, and a later refresh would not merge them. The job is disabled by default. It was not
run here.

## 6. Effect on users

FINDING-3501 (integration audit: duplicate records offered as separate quieter alternatives) is consistent with
this data. No read path suppresses same-name neighbours, so it remains possible on `main` and `perf-batch3`
(STATICALLY VERIFIED; the Quiet Nearby behaviour itself was not re-run).

In the simulated first-20 nearby lists, Jayanagar had 8 records in likely groups and 6 repeated names, Lonavala 4
and 1, Vashi 2 and 1; the other nine origins had no likely-group record.

## 7. Recommendation for launch (no code change required to start)

1. Choose the launch destination list first. Review duplicates only inside it.
2. Deactivate surplus records through `PATCH /admin/destinations/{id}`; deactivation survives re-imports.
3. Do not run the Wikidata job on the loaded catalogue without a match-before-insert step.
4. Later, if duplicates keep appearing in alternatives, suppress same-name neighbours at read time (a backend
   change for the implementation phase).
