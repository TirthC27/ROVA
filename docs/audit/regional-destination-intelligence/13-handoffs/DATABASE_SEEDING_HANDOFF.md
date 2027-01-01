# Database seeding handoff

From the regional destination intelligence audit (Agent K). Self-contained. No credentials are included. Nothing was
inserted, changed or migrated, and no provider was called.

## 0. Context

* Base: `main` at `63bcb0e`, audit date 2026-12-31 (sandbox clock). Seeding means **curating existing records**, not
  creating a catalogue: 4,231 Maharashtra and 1,130 Bengaluru-city records already exist, with 0 descriptions, 0 photos,
  no BestTime id (VERIFIED).
* Companion files in `09-seeding/`: `DESTINATION_IMPORT_TEMPLATE.csv` (54 wave A rows, 53 columns),
  `DESTINATION_SCHEMA_MAPPING.md` (column by column), `REGIONAL_LAUNCH_MATRIX.csv` (184 rows with blockers).
* Never import data this audit did not verify; empty template cells mean "leave unchanged".

## 1. Required destination records (wave A)

51 updates to existing records and 3 new records (owner approval, sourced coordinates, duplicate search). Current
readiness: 0 ready; 38 need enrichment; 16 need geographic validation first.

| Id | Stored or proposed name | Cluster | Category | `destinations.id` (empty = new record) | OSM ref | Boundary | Work before publishing |
|---|---|---|---|---|---|---|---|
| RB-001 | Bandra Fort | MUM-BANDRA-JUHU | park | `d1bd45cd-4a7b-463b-99b1-9b6885fa238e` | way/39490158 | polygon | resolve duplicate; confirm parent/sub-feature; duplicate id `827915fc-e93a-4e57-a4e3-b440073903a8` |
| RB-002 | Bandra Talao | MUM-BANDRA-JUHU | lake | `ad96f494-7d87-4090-8293-0a373c4cd329` | way/107295488 | polygon |  |
| RB-003 | Bandstand promenade | MUM-BANDRA-JUHU | viewpoint | `5beb4b06-0c63-46b7-8a4c-173ee68677b5` | node/14359780501 | point only |  |
| RB-004 | Carter Road Beach | MUM-BANDRA-JUHU | beach | `cff42acc-5366-49b7-befa-36843b9808ee` | way/554805309 | polygon |  |
| RB-005 | ISKCON Juhu Temple | MUM-BANDRA-JUHU | religious_site | `4fc0f225-dde6-4b08-97ce-39ae2b0b9d3a` | way/1282468105 | polygon | publish religious site (sensitive; no first-party crowd contribution) |
| RB-006 | Jio World Drive | MUM-BANDRA-JUHU | shopping_mall | `b7813770-5169-4fe4-93a9-b65d49d1fe39` | way/923192619 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-007 | Juhu Beach | MUM-BANDRA-JUHU | beach | `9828d4bf-a459-4e5a-acd9-8db97aa274af` | way/151253238 | polygon | resolve duplicate; duplicate id `8cbcf38d-98d2-4aa5-82c8-66b167895bb2` |
| RB-008 | Maharashtra Nature Park | MUM-BANDRA-JUHU | park | `25cb0dfa-bd05-4915-a4a8-39346b867c85` | way/49682798 | polygon |  |
| RB-009 | Mount Mary Church | MUM-BANDRA-JUHU | religious_site | `0edfeb7d-8bf4-4be4-b3c1-958ce1bb61e0` | way/281241933 | polygon | publish religious site (sensitive; no first-party crowd contribution) |
| RB-010 | Nita Mukesh Ambani Cultural Centre | MUM-BANDRA-JUHU | cultural_attraction | `d6c72de1-afbd-4a2e-9d10-4ec64793370b` | way/1159113175 | polygon |  |
| RB-011 | Banganga Tank | MUM-SOUTH | lake | `0d028b42-9f7f-47b3-9230-86f36886e6af` | way/38718204 | polygon |  |
| RB-012 | Chhatrapati Shivaji Maharaj Terminus | MUM-SOUTH | heritage_site | `a94c0bf7-c933-4b39-a4d5-b8150a1cbc98` | way/107441516 | polygon | working rail station: crowd is commuter traffic |
| RB-013 | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya | MUM-SOUTH | museum | `5310c87d-80fe-4efd-9d8d-8b80170e8800` | way/206808196 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-014 | Crawford Market | MUM-SOUTH | market | `92ae96cf-fa63-446a-90c5-1055e36146c1` | way/49001325 | polygon |  |
| RB-015 | Dr. Bhau Daji Lad Museum | MUM-SOUTH | museum | `878b5c01-27d1-4710-8e4c-99d6f480cdea` | way/53369531 | polygon | resolve duplicate |
| RB-016 | Gateway of India - गेटवे ऑफ इंडिया | MUM-SOUTH | monument | `985cc0ba-0432-48f9-9f5f-de9e14843e97` | way/28845634 | polygon | remove mixed-script suffix from display name |
| RB-017 | Girgaum Chowpatty Beach | MUM-SOUTH | beach | `b1c7e8d5-13b5-45d2-b834-8d042c35afc2` | way/38718382 | polygon |  |
| RB-018 | Jehangir Art Gallery | MUM-SOUTH | art_gallery | `2f346c66-21a8-404e-b699-00a6e521710c` | way/206808197 | polygon |  |
| RB-019 | Kamala Nehru Park | MUM-SOUTH | park | `f1b28abf-9e64-4fd0-aac2-40f5aecd5ed9` | way/39181022 | polygon | resolve duplicate; OSM hours present but unreviewed: verify or clear; duplicate id `7c41a79b-f4c5-4ec7-9d8c-c80b12b381fe` |
| RB-020 | Marine Drive | MUM-SOUTH | tourist_attraction | `4e026600-6b13-4c0b-8bef-5c66181a2514` | node/4583583498 | point only |  |
| RB-021 | Nariman Point | MUM-SOUTH | tourist_attraction | `6a0efea3-5009-40ca-85c1-dc5433c50731` | node/4583583497 | point only | OSM hours present but unreviewed: verify or clear |
| RB-022 | Nehru Planetarium | MUM-SOUTH | cultural_attraction | `44b9c01f-dbbf-4d91-b4c9-3686cf7642ee` | way/38992576 | polygon | resolve duplicate |
| RB-023 | Nehru Science Centre | MUM-SOUTH | museum | `176b2efe-8b7f-4de9-9005-ebf849864a54` | way/979386029 | polygon | resolve duplicate; duplicate id `3857a6c0-d0a5-4344-a3cc-8010a41ac30f` |
| RB-024 | Pherozeshah Mehta Gardens (Hanging Gardens) | MUM-SOUTH | park | `239f8e6e-93b5-47fc-9626-d2aad5433e34` | way/38883141 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-025 | Shivaji Park | MUM-SOUTH | park | `8738e7d7-abf9-4d5f-b679-ff3567bf8937` | way/113711205 | polygon | resolve duplicate; duplicate id `1bf168fe-f597-45aa-a574-e16c32521fc2` |
| RB-026 | Veermata Jijabai Bhosale Zoo & Botanical Garden | MUM-SOUTH | zoo | `67d35ff4-8d44-4ceb-9594-dc7fc34c4022` | way/112796885 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-027 | नॅशनल गॅलरी ऑफ मॉडर्न आर्ट | MUM-SOUTH | museum | `c1fde51d-2de2-4f14-b9c9-17cbe451e96f` | node/1973436453 | point only | set reviewed English display name (National Gallery of Modern Art) |
| RB-028 | हाजी अली दर्गा | MUM-SOUTH | religious_site | `21cf5b88-e3f1-4ece-b22c-7885bdc6a114` | node/674769829 | point only | confirm parent/sub-feature; set reviewed English display name (Haji Ali Dargah); publish religious site (sensitive; no first-party crowd contribution) |
| RB-029 | Colaba Causeway | MUM-SOUTH | shopping_district |  |  | no record | New candidate: owner approval, sourced coordinates and a duplicate search needed before import |
| RB-030 | Bangalore Palace | BLR-CENTRAL | castle | `fd6ef903-93a8-4f06-a1f1-dc9a9af709e3` | way/143384387 | polygon |  |
| RB-031 | Cubbon Park | BLR-CENTRAL | park | `5af48f30-323e-4953-8bb7-cd4489cf9b62` | way/22895320 | polygon | resolve duplicate; confirm parent/sub-feature; duplicate id `560cc360-2ae1-47e3-8562-3dd42d16219c` |
| RB-032 | Garuda Mall | BLR-CENTRAL | shopping_mall | `b21b444c-265c-43ae-a3a7-4bce813e57df` | way/111997549 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-033 | Jawaharlal Nehru Planetarium | BLR-CENTRAL | cultural_attraction | `8ea57f4a-373b-41dd-b169-8e04aada8b45` | way/38871248 | polygon |  |
| RB-034 | Karnataka Government Museum | BLR-CENTRAL | museum | `730a4c62-f62a-49da-911b-0020d0e14dd6` | way/52032467 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-035 | Krishna Rajendra City Market | BLR-CENTRAL | shopping_district | `ae9bfe83-f8b5-4b68-9921-f2d379e1900f` | way/36885140 | polygon | resolve duplicate; duplicate id `42fdd320-d077-4d09-b63f-0bdf25025d1d` |
| RB-036 | Museum of Art and Photography | BLR-CENTRAL | museum | `0f94d21b-68d9-4581-9cde-9572e5fc1793` | way/1124083558 | polygon |  |
| RB-037 | National Gallery of Modern Art | BLR-CENTRAL | museum | `828fe3d7-3b70-4125-9a82-3b3193f51306` | way/121883110 | polygon | resolve duplicate; OSM hours present but unreviewed: verify or clear; duplicate id `66e65fe6-d6a2-4d30-82aa-10dd8ea22c03` |
| RB-038 | One M G Road | BLR-CENTRAL | shopping_mall | `c71eb67c-708d-46ab-bd2a-04b2ce88ce9c` | way/147558632 | polygon | resolve duplicate; duplicate id `3735c44d-fa17-43b8-ba25-a1d560ff11d4` |
| RB-039 | Russel Market | BLR-CENTRAL | market | `c1185960-8a82-4c35-8c01-f8a12d0f0406` | way/36913441 | polygon |  |
| RB-040 | Saint Mark's Cathedral | BLR-CENTRAL | religious_site | `eeefe263-0247-41c9-a369-996f8e1c877c` | way/38773816 | polygon | publish religious site (sensitive; no first-party crowd contribution) |
| RB-041 | UB City | BLR-CENTRAL | shopping_mall | `dddc4600-bcb2-4c3a-b0b8-dcd78d8fa102` | way/38773290 | polygon |  |
| RB-042 | Vidhana Soudha | BLR-CENTRAL | heritage_site | `7d239ede-8e92-4ac0-b5f4-08d6a30dfb63` | relation/5284317 | polygon |  |
| RB-043 | Visvesvaraya Industrial and Technology Museum | BLR-CENTRAL | museum | `7bafe5ad-54d0-4076-81e9-cd05d19c9b18` | way/327551780 | polygon | OSM hours present but unreviewed: verify or clear |
| RB-044 | Church Street | BLR-CENTRAL | shopping_district |  |  | no record | New candidate: owner approval, sourced coordinates and a duplicate search needed before import |
| RB-045 | MG Road and Brigade Road | BLR-CENTRAL | shopping_district |  |  | no record | New candidate: owner approval, sourced coordinates and a duplicate search needed before import |
| RB-046 | Bangalore Fort | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | fort | `05c38251-7fc1-4d1c-8194-db2692251e6a` | way/38751029 | polygon |  |
| RB-047 | Bugle Rock Park | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | park | `8f62744f-86c2-4710-a666-cddfaac2baee` | way/299877333 | polygon |  |
| RB-048 | Lalbagh Botanical Gardens | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | park | `9cc71a22-f989-4429-87a5-b12b89a3f5d2` | way/15802464 | polygon |  |
| RB-049 | Lalbagh Glasshouse | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | tourist_attraction | `c7f8f531-c557-4bd6-abdb-3bac6fa9b1bb` | node/347241683 | point only | confirm parent/sub-feature |
| RB-050 | Ramakrishna Math | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | religious_site | `9f3e228c-204f-4b14-b7c6-ff6e00b13a35` | way/411052969 | polygon | publish religious site (sensitive; no first-party crowd contribution) |
| RB-051 | Shri Doddabasavanna Temple | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | religious_site | `6bb6fa75-d4c8-4b36-8f9b-384c6e1df66f` | way/299877334 | polygon | publish religious site (sensitive; no first-party crowd contribution) |
| RB-052 | Sri Gavigangadhareshwara Swamy Temple | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | religious_site | `d57fe127-84aa-4745-a1b6-bef0d3bec411` | way/1307949932 | polygon | publish religious site (sensitive; no first-party crowd contribution); OSM hours present but unreviewed: verify or clear |
| RB-053 | Tippu's Summer Palace | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | castle | `0541c343-ba8f-48a8-98b3-fd4ea291aaf8` | way/38751028 | polygon |  |
| RB-054 | V. V. Puram Food Street | BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR | tourist_attraction | `69c9485e-c5fa-4b92-bc1c-5e890ed4c9ca` | node/11708776949 | point only |  |

Also required:

* Review rows marked "resolve duplicate" even where no duplicate id is listed (for example `RB-015`, `RB-022`: see
  `01-catalogue/DUPLICATION_AUDIT.md` and the inventory column `duplicate_candidate_group`). Juhu Beach (`RB-007`) is a
  duplicate the automated tiers missed.
* Deactivate private-home and non-visitor records before any public use (CAT-09 in
  `01-catalogue/CATALOGUE_FINDINGS.json`). Fourteen names are withheld by rule; identify them by OSM ref, do not republish
  the names.
* Do not run the Wikidata job (`POST /admin/ingestion/wikidata`) on this catalogue: it creates second records.

## 2. Import sequence

| Step | Content | Exit check |
|---:|---|---|
| 0 | Empty database; restore the canonical dump | Checksums identical |
| 1 | Register data sources `rova-editorial`, `rova-editorial-hours`, `rova-photography` | Three rows, `is_simulated = false` |
| 2 | Regions: Maharashtra, Bengaluru city (five corporation polygons); excursions marked apart | Owner confirms boundary rule |
| 3 | The 4 wave A clusters with centre or polygon and search aliases | Each row has one `cluster_code` |
| 4 | Confirm or override categories | No unreviewed category |
| 5 | Publication list, new records, duplicate and parent decisions | One published id per real place |
| 6 | Pin and boundary check; boundary class A to D | Checklist section B |
| 7 | Photos (needs hosting) | Licence proof and all attribution fields |
| 8 | Descriptions | Source recorded |
| 9 | Hours and season rules: verify, or clear to unknown | No unreviewed value labelled verified |
| 10 | BestTime identity (only after approval) | Each recorded as mapped, unmapped, unsupported or not tested |
| 11 | Crowd information | Nothing seeded; the cache fills on demand |
| 12 | Publish, one whole cluster at a time | Section 7 checks |
| 13 | Community associations | Posts reference published ids only |

Steps 7 to 9 can run in parallel by cluster. Stage it: a 10-record pilot across the four clusters in non-production, then
all of wave A in a closed test, then public.

The import command does not exist yet. It needs `--dry-run` (default, prints a diff and rolls back), `--apply` (writes a
pre-image and batch id), `--verify`, and `--rollback <batch>` (restores values; rows it created become inactive, never
deleted). Abort the whole batch if: an id is missing or its OSM ref or `expected_catalogue_name` disagrees; a category is
unknown; a point is outside its region; two publishable rows share a name within 300 m without a recorded decision; a
description has no source; hours have no source, date and evidence; a photo lacks author, licence, attribution or HTTPS
URL; a published row has no reviewer. Keep BestTime venue ids and personal data out of the file.

Safe-update facts: write only editorial columns; `name`, `category`, location, boundary and
`crowd_contribution_eligible` are rewritten on refresh. To keep hours cleared, set `opening_hours = NULL`,
`hours_verified_at = NULL` **and** `hours_source_id` = the editorial source; with a NULL source the next refresh restores
the OSM hours. Never `DELETE` a destination.

## 3. Missing schema prerequisites

| Item | Status |
|---|---|
| Publication record (`destination_publication`: status draft/published/hidden, wave, cluster, display name, category and locality overrides, boundary class, hours evidence, closure rule, reviewer, date) | Proposed; not built. Alternative without migration: set other records inactive after every refresh (disagreement D1, unresolved) |
| Publication filter on all read paths (discovery, search, related, Quiet Nearby, crowd list and heatmap, geofence cells, observation attribution) | Not built |
| Launch areas with centre or polygon and aliases | Not built; hill towns have no `places` record |
| `curated` boundary type for hand-drawn street corridors | Only if wanted; `boundary_type` allows `mapped`, `associated`, `none` |
| Search over alternative and local names | Not built |
| Migrations | `main` ends at `0013`; unmerged PRs #11 to #15 add `0014` to `0017`. Number new migrations after them |
| Columns for accessibility, fees, temporary closure | Not needed for launch |

PostGIS types and indexes are sufficient; no index change is needed.

## 4. Catalogue recovery requirements

Nothing has to be recovered: the catalogue is available.

| Item | Value |
|---|---|
| File | `rova_catalogue_2026-12-26.dump` (`pg_dump` custom format, data only, PostgreSQL 16) |
| SHA-256 | `6b9c2fa9b5979ae6e71f3c841dd10c9c626c75f57c63718f9ad74b7a1af79db5` |
| Where | Release `catalogue-2026-12-26` of the private repository `TirthC27/ROVA-DEV-DATA`, with `source_checksums.txt` and `verify_catalogue.sql` |
| Access | Read access to that repository; the token comes from the owner's environment or vault, never from a file in git |
| Restore | `backend/scripts/restore_catalogue.sh` into an empty PostgreSQL 16 + PostGIS database (it refuses a non-empty one); see `docs/backend/DATABASE_RESTORE.md` |
| Never | Re-import from Geofabrik to "reset": every venue UUID changes and BestTime mappings are lost |
| After restore | BestTime mappings and credit ledger are empty; check the account balance before any paid call |

If the owner holds a curated list outside GitHub, it takes precedence over the shortlist.

## 5. Boundary requirements

| Class | Definition | Use |
|---|---|---|
| A | Reviewed polygon whose core survives a 35 to 50 m inward shrink | Presence (if ever enabled), footprint by polygon |
| B | Polygon needing edits (duplicates, roads inside, wrong extent) | Edit, then as A; record the source of the edit |
| C | Point only, or too small to survive a 20 m shrink (Gateway of India) | Footprint radius only; claim no presence |
| D | Street or promenade without a polygon (Church Street, MG Road, Colaba Causeway, Marine Drive) | Point for discovery; corridor polygon only if wanted, with honest provenance |

44 of the 54 have a polygon, 7 are point only, 3 have no record. Every published record needs a checked point; beaches,
parks, lakes, forts and streets need a polygon or an entrance note. Radii are 200 or 400 m importer defaults; review them
for the launch set. Nearby discovery needs only a correct point, so do not block discovery on polygons.

## 6. Data enrichment requirements

| Field | Requirement |
|---|---|
| Display name | Reviewed English name (three wave A names are Devanagari or mixed script) |
| Alternative names | Common names, for example "Bull Temple" for Shri Doddabasavanna Temple |
| Category | Human-checked; override where OSM is wrong |
| Area | Name a visitor recognises; assign clusters by id list, not `locality` (null on 2,091 Maharashtra records) |
| Description | 1 to 3 original sentences, 160 to 300 characters, source recorded, `description_source_id` set |
| Photos | At least 1, 3 preferred; 3:2, at least 1,600 px wide, 1,280 px thumbnail, licence, author, attribution, EXIF and GPS removed; immutable URL |
| Hours | Verified with source and date, or unknown. 10 wave A records carry unreviewed OSM hours currently served as "verified" |
| Closures | Monsoon, festival, police and permit rules with a named owner who switches the record off and on |

## 7. Verification requirements

Publication gate per record (`07-enrichment/DESTINATION_QUALITY_CHECKLIST.md`): A identity and safety (on the list, public
place, one record, reviewed name and category), B geography, D no unreviewed hours claim; C (description and photo)
required for wave A; E records the BestTime state.

| Check after import | Expected |
|---|---|
| Catalogue checksums before editorial writes | Identical to baseline |
| Published count per cluster | Equals the file |
| Active unpublished records served in launch clusters | 0 |
| `scripts/verify_no_demo_data.py` | `clean: true` |
| `GET /explore`, `GET /destinations` from each cluster centre | Only published ids |
| Search by display name and alias; area search for "Bangalore", "Bombay", "Bengaluru", "Mumbai" | Published record or supported area first |
| `GET /destinations/{id}` | Description, credited photo, hours reviewed or `unknown` |
| Crowd fields with BestTime disabled | `unavailable`, never a level |
| Geofence cells over clusters | No unpublished venue |

Run API checks with BestTime disabled and `fetch=cache`. Take a backup before every batch in shared or production
databases; never restore over user data.

## 8. Controlled provider validation requirements (not executed; approval required)

Preconditions: written approval of 36 forecast credits and the free balance reads; rotated keys confirmed active with at
least 100 forecast credits; plan tier known (no live calls if Basic); a disposable local database restored from the dump;
`ROVA_BESTTIME_FORECAST_DAILY_LIMIT`, `..._MONTHLY_LIMIT` and `ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT` = 36, query limits 0,
proactive live off; keys only in that process's environment, never printed; a decision on keeping the resulting venue
ids.

| Batch | Record | `destinations.id` |
|---|---|---|
| A | Phoenix Market City (Bengaluru) | `55e1daa1-d282-4cb0-851e-be0ddf9b1157` |
| A | Cubbon Park | `5af48f30-323e-4953-8bb7-cd4489cf9b62` |
| A | Chhatrapati Shivaji Maharaj Vastu Sangrahalaya | `5310c87d-80fe-4efd-9d8d-8b80170e8800` |
| A | Juhu Beach (larger record) | `9828d4bf-a459-4e5a-acd9-8db97aa274af` |
| B | ISKCON Sri Radha Krishna-Chandra Temple | `c14f6955-f03c-4136-978c-cfc87004fd3e` |
| B | Bangalore Palace | `fd6ef903-93a8-4f06-a1f1-dc9a9af709e3` |
| B | Gateway of India | `985cc0ba-0432-48f9-9f5f-de9e14843e97` |
| B | Shaniwar Wada | `47091f24-f546-491f-ae4f-9baa56e77b4f` |
| C | Lalbagh Botanical Gardens | `9cc71a22-f989-4429-87a5-b12b89a3f5d2` |
| C | Visvesvaraya Industrial and Technology Museum | `7bafe5ad-54d0-4076-81e9-cd05d19c9b18` |
| C | Palladium (Mumbai) | `3709a023-1289-4ab4-85c9-1826079b6081` |
| C | Sinhagad Fort | `d5adca13-dcbd-44dd-b165-fb783737dea5` |

At most 12 new forecasts (24 credits) and 12 live calls (12 credits), 0 query credits; use
`backend/scripts/besttime_coverage.py` with a cumulative `--max-forecast` (12, 24, 36) and `--live-max 4` per batch, output
to `03-besttime/validation_batch_*.json`, never to `docs/backend/besttime/coverage_sample.json`. Run batch A on a weekday
11:00 to 13:00 IST. Stop and ask on: failed balance read; any 401, 403 or 429; two timeouts or server errors or any
unknown outcome; balance moving more than 2 credits from the ledger; a matched provider point that is not the place or is
more than 300 m outside its boundary; 0 of 4 matched in batch A; ledger cap reached; any key, venue id or payload in a log
or file. Full plan: `03-besttime/CONTROLLED_VALIDATION_PLAN.md`.

A match shows coverage on one day only. Whether BestTime permits storing venue ids and forecasts is unanswered.
