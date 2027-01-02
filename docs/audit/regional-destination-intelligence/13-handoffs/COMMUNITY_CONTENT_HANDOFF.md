# Handoff to the community content workflow

From the regional destination intelligence audit (Agent K). Self-contained. No credentials are included.

## 0. Context

* Base: `main` at `63bcb0e`, audit date 2026-12-31 (sandbox clock). Nothing was inserted or changed.
* The destination catalogue is an unreviewed OpenStreetMap extract: 4,231 Maharashtra and 1,130 Bengaluru-city records,
  0 descriptions, 0 photos, no curation state (VERIFIED). No curated list was found. The list below is this audit's
  proposal (selection HYPOTHESIS); the product owner has not approved it.
* About 100 initial profiles were planned by your workflow. Wave A has 54 destinations.

## 1. Recommended launch destinations (wave A)

Wave A: South Mumbai (19), Bandra-Juhu (10), Central Bengaluru (16), Lalbagh-Basavanagudi-Jayanagar (9). 51 are existing
records; `RB-029`, `RB-044` and `RB-045` are new street records awaiting owner approval and have no id yet. "Point only"
records have no mapped polygon. Religious sites need an owner decision to publish.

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

Wave B (later, behind gates) adds 59: Pune (18), Lonavala-Khandala (11), Malleshwaram-Sankey (8), Indiranagar-Ulsoor (7),
Mumbai suburbs (5), more in Bandra-Juhu, South Mumbai, Lalbagh and Central Bengaluru, and the Elephanta day trip. Full
rows: `02-geography/PROPOSED_DESTINATION_SHORTLIST.csv`. Bengaluru excursions (11 rows) are outside the confirmed
geography and are not to receive content without separate approval.

## 2. Stable destination identity requirements

1. Reference `destinations.id` (the UUID above) of **published** records only. Never reference a name, a list position,
   or an OSM name. The import team publishes the final id list after publication (step 12 of the seeding plan); build
   against that list.
2. Ids are stable only in databases loaded from the canonical dump. A fresh OpenStreetMap import changes every id.
3. New street records get their id at import. Do not invent placeholder ids that would need remapping.
4. One record per place. Do not attach content to a duplicate or sub-feature (ids listed in the table). Juhu Beach has
   two records; use `9828d4bf-a459-4e5a-acd9-8db97aa274af` only after the curator confirms it.
5. Secondary key for checks: `osm_type`/`osm_id`.
6. A record set to inactive (closure) returns 404 on `GET /destinations/{id}`, including for users who saved it. Handle
   posts that point at it.

## 3. Geographic content distribution

| Cluster | Wave A destinations | Notes |
|---|---:|---|
| South Mumbai | 19 | Museums, heritage, seafront; few like-for-like beaches |
| Bandra-Juhu | 10 | Beaches, malls; no shortlisted record has 3 same-type alternatives within 5 km |
| Central Bengaluru | 16 | Museums, malls, Cubbon Park |
| Lalbagh-Basavanagudi-Jayanagar | 9 | Garden, temples, heritage |

About 100 profiles against 54 destinations means either the owner launches waves A and B (113), or profiles for later
waves stay unpublished. Do not spread content to clusters that are not published. Per-destination counts of profiles or
posts have no evidence behind them; the owner sets them. A reasonable ordering rule (HYPOTHESIS): every published
destination before any second item, then those with no compatible alternative (Bandstand promenade, ISKCON Juhu, Jio
World Drive, Mount Mary Church, NMACC, Crawford Market, Byculla Zoo, Haji Ali, KR City Market, Russel Market).

## 4. Destination tagging requirements

Posts and profiles should carry the destination id; the destination side holds these attributes, so do not duplicate them:

| Attribute | Values | Today |
|---|---|---|
| Category | OSM category, human-checked (parks are over-used; Lalbagh is stored as `park`, Bandra Fort as `park`) | Stored, needs review |
| Cluster code | `MUM-SOUTH`, `MUM-BANDRA-JUHU`, `BLR-CENTRAL`, `BLR-LALBAGH-BASAVANAGUDI-JAYANAGAR` | Proposed |
| Experience type | coast, island, green, lake, mall, street shopping, indoor culture, heritage, religious, scenic, waterfall, hill walk, generic attraction, family entertainment, wild nature | Proposed |
| Non-substitutable | pilgrimage sites and flagship monuments | Proposed, owner decision |
| Season or closure note | monsoon, festival, police restriction | Proposed |
| Theme | only `beach` and `mountain` exist; Bengaluru has no record with either | Existing |

The contract has no free tags, ratings, price or visitor counts. Do not write content that states crowd levels, opening
hours, prices or ratings unless sourced and dated; crowd claims come only from the app.

## 5. Image requirements

| Item | Requirement |
|---|---|
| Count | At least 1 per published destination, 3 preferred, 5 at most (54 to 162 images for wave A) |
| Format | 3:2 landscape, subject in the central 60 %, original at least 1,600 x 1,067 (target 2,048 long edge), 1,280 px thumbnail, WebP or JPEG |
| Weight | thumbnail 120 to 300 KB, original 300 to 700 KB (ESTIMATED) |
| Licence | Own, written permission naming ROVA, or per-file open licence with author, licence name and URL, credit text. No scraping; public visibility is not permission |
| Privacy | Strip EXIF and GPS; no identifiable people as subject; blur prominent faces and number plates |
| Content | The labelled place itself; no composites or added crowds |
| Credit | Lists and Quiet Nearby do not show credits today. Use own or credit-free images there, or wait for the UI fix |
| Venue rules | ASI monuments: handheld photography allowed, stands and lights need permission; confirm commercial use. Malls, museums and zoos: written operator permission. Religious sites: ask; no sanctums or worshippers |

Contributor or footprint photos must not become destination covers under the app's general content licence. They need a
separate opt-in that covers cover use, cropping, credit name and withdrawal. The terms draft is on `android/initial`, not
on `main`.

## 6. Initial content density requirements

| Content | Minimum at publication | Basis |
|---|---|---|
| Editorial description | 1 to 3 original sentences (about 160 to 300 characters); first sentence stands alone | UI clamps to 2 or 3 lines |
| Photo | 1 (3 preferred); publish a whole cluster at once | Partial coverage changes which place Quiet Nearby features |
| Community posts, footprints, local awareness | No evidence-based minimum. Both community surfaces are empty at launch by construction | `10-experience/EMPTY_STATE_MATRIX.md` |

Ten records of real content should be produced first and timed before the rest is planned (0.5 to 2 hours a destination,
ESTIMATED).

## 7. Community content dependencies

| Dependency | Effect on you |
|---|---|
| Publication filter (not built) | Until it exists, unpublished records stay reachable; do not link content to them |
| Import path (not built) | Only the admin's status and Hidden Gem flags can be changed today |
| "Nearby Favourites" counts distinct accounts that saved or posted (3 or more) | Seeded accounts would manufacture that signal. Do not let seeded accounts save or post as community members, or have the backend exclude them (owner decision) |
| Community footprints need a location-verified check-in | Seeded content cannot honestly pass it; label editorial content as editorial |
| Footprint check uses a 200 or 400 m radius from one point | Real visitors inside large parks can be rejected (Cubbon Park, Lalbagh) |
| Google sign-in precedes all content | Profiles are seen by signed-in users only |
| Photo hosting (not chosen) | No editorial upload path exists |
| Sensitive categories | Religious sites never take first-party crowd contribution |
| Hidden Gems | Deferred; do not create content that depends on it |

## 8. Unresolved

D1 (how publication is implemented) and D4/D5 (severity calls) do not change the content list. Temple crowd coverage (D2)
is unknown until a BestTime validation; do not promise crowd data in temple content.
