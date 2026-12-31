# Stage A: Goa validation (2026-12-24)

Source: Geofabrik `asia/india` extract, replication sequence 5006 (2026-12-23T21:21Z), 1,726 MB, MD5 verified.
Command: `scripts/venue_ingest.py run --region goa` (a dry run first), then
`scripts/venue_validate.py --region goa` (machine-readable output: `goa_validation.json`). There was no artificial
limit: every object that passes the rule set and lies in the OSM `Goa` state boundary (with 1 km coastal
tolerance) was imported.

> The Geofabrik *western-zone* sub-extract (225 MB) was tried first. It cuts the national and Goa state boundary
> relations, which then cannot be assembled, so regions use their country extract.

## Results (final rules, run 12)

| Measure | Value |
|---|---:|
| Imported venues | **550** |
| Mapped boundaries (Type A) | 375 (68.2 %) |
| Associated boundaries (Type B) | 0 |
| Point-only (Type C) | 175 |
| Duplicates merged | 5 (Fort Aguada: two relations; Cabo de Rama: node into the fort polygon; Colva and Varca beaches: node into the beach polygon; Arambol viewpoint: two nodes 60 m apart) |
| Rejected candidates in Goa | 2,274: not notable 1,995 (mostly ordinary places of worship, unnamed hills, lakes and ruins), no name 261, business names 8, private access 4, accommodation 2, private residence 2, commercial shop 1, industrial 1 |
| Rejected for invalid geometry (whole India extract, same run) | 26 relations without assemblable geometry |
| Database storage | 452 KB of venue rows (822 bytes/row); 375 boundaries |
| Import time | 304 s, of which 192 s filter pass over the full India extract, 32 s geometry pass, 31 s validation, 41 s attribution, 2 s dedup, 1 s write |
| Peak memory (RSS) | 2.6 GB |
| Re-import of the same data with the same rules (run 11 after run 10) | 0 inserted, 0 updated, 566 unchanged: idempotent |
| With subcategory / alt names / localized names / website / verified hours | 83 / 30 / 61 / 16 / 23 |
| Not eligible for automatic crowd contribution (religious sites, memorials) | 66 |

Query performance was measured on the full 1.18 M-venue database (COVERAGE_REPORT.md), not on Goa alone.

## Rule changes made from Goa evidence

| Observation | Change |
|---|---|
| Major temples (e.g. Shri Mahalasa Narayani Devalaya, 43,700 m²) had no wikidata/tourism tag and were dropped | `notability_by_area_m2: religious_site: 2000`. A mapped footprint ≥ 2,000 m² counts as a notability signal |
| "Cabo de Rama" (node) and "Cabo de Rama fort" (polygon) stayed separate | Weak name keys without category nouns, same category only |
| 21 resorts and hotels came in as beaches or attractions (`leisure=beach_resort`, `tourism=attraction` on a resort) | Exclusions `accommodation`, `food_and_drink`, `commercial_shop`; `business_name` words for attractions. The 26 previously imported rows were deactivated (`source_removed`), not deleted |
| `tourism=hotel` counted as a notability signal | Notability now needs attraction-type `tourism` values |
| Agonda Beach lies seaward of the Goa land boundary | 1 km coastal tolerance for region and district attribution as well |

## Spot checks (20 well-known places)

All 20 were found. 15 by exact name. 5 by another OSM name: "Arambol Beach" → *Arambol Beach Mountain*
(viewpoint; the beach itself is not a named `natural=beach` feature), "Cabo de Rama" → *Cabo de Rama fort*,
"Mollem National Park" → *Bhagwan Mahaveer National Park* (105 km² polygon), "Netravali" → *Netravali WLS ESZ*
(eco-sensitive-zone polygon), "Dona Paula" → *Dona Paula Pier*. Calangute Beach, which the earlier Wikidata+OSM
import missed, is now present as a mapped relation (167,208 m²).

Representative examples:

| Type | Venue | Category / sub | Boundary | OSM |
|---|---|---|---|---|
| Beach | Baga Beach | beach | mapped, high, 123,270 m² | relation/6423947 |
| Beach | Palolem Beach | beach | mapped, medium (2 parts), 68,900 m² | relation/8111859 |
| Fort | Chapora Fort | fort / fortress | mapped, high, 36,341 m² | relation/15959326 |
| Fort | Fort Aguada | fort | mapped, high, 18,339 m²; second relation merged | relation/6411419 (+6411420) |
| Attraction | Dona Paula Pier | tourist_attraction | mapped, 3,741 m², locality Panaji | way/976607776 |
| Religious | Basilica of Bom Jesus | religious_site / church | mapped, 4,610 m² | relation/3569663 |
| Religious | Shri Manguesh Temple | religious_site / temple | mapped, 727 m² | way/614843591 |
| Park | Bhagwan Mahaveer National Park | national_park | mapped, 105 km² | relation/19153509 |
| Point-only | Dudhsagar Falls | waterfall | none (OSM maps it as a node) | node/1241285499 |

## Geometry comparison against current OSM

For 12 randomly chosen stored mapped boundaries (beaches, parks, markets, temples, chapels, a wetland), the
current object was fetched from the OSM API (`/api/0.6/<ref>/full`) and rebuilt in PostGIS. All 12: same version,
area difference 0.000 %, Hausdorff distance 0 m, symmetric difference 0 m². Stored geometry equals the mapped
geometry. That does not make it a verified real-world boundary.

## Limitations seen in Goa

* No Type B associations in Goa. Point venues there either have their own polygon or sit in buildings with
  unrelated names. India-wide there are 110, mostly malls in unnamed `building=retail` outlines.
* Waterfalls (15), viewpoints (35) and most museums are mapped as nodes, so they stay point-only.
* `locality` is resolved for 102 of 550 (Goa has only two admin_level 8 boundaries: Panaji, Mapusa).
* `tourist_attraction` still contains small, low-value entries mapped by individuals (e.g. "cilantro-agonda").
  They are kept because nothing in the tags identifies them as businesses.
