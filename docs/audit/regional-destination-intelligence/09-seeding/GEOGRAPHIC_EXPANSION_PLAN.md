# Geographic expansion plan

Agent I. Confirmed launch geography is Maharashtra and Bengaluru. Wave contents come from `R/02-geography/LAUNCH_SCENARIOS.md`; counts VERIFIED from the shortlist, selection HYPOTHESIS. International expansion is out of scope.

## 1. Waves

| Wave | Clusters | Destinations (cumulative) | Main risk |
|---|---|---:|---|
| A | South Mumbai, Bandra-Juhu, Central Bengaluru, Lalbagh-Basavanagudi-Jayanagar | 54 | Few like-for-like alternatives (Mumbai beaches) |
| B | Pune, Lonavala-Khandala, Mumbai suburbs, Elephanta, Indiranagar-Ulsoor, Malleshwaram-Sankey | 113 | Monsoon orders; boat access; two new areas with thin supply |
| C | Thane, Navi Mumbai, Alibaug, Mahabaleshwar-Panchgani, Matheran, Nashik, Chhatrapati Sambhajinagar, Koramangala, Whitefield | 184 (173 in region) | Thin alternatives; season-bound access; field checks |
| Hold | Bengaluru excursions (Nandi Hills, Bannerghatta, Wonderla and others) | 11 of the 184 | Outside the confirmed geography; owner approval |

Order within wave B: Pune first if early demand (searches and area choices, not location history) shows it; Lonavala only after a closure rule exists, and not newly between June and September. Koramangala moves up only if curated cafes are approved (`R/02-geography/BENGALURU_CLUSTER_PLAN.md` section 3).

## 2. Entry gate for a new cluster

| # | Gate |
|---|---|
| 1 | Previous wave still meets its acceptance criteria |
| 2 | Cluster has a defined centre or polygon, aliases and a picker result that ranks first |
| 3 | At least 5 publishable destinations, and each has 3 published neighbours within 5 km (urban) or an explicit "no similar place" state (threshold HYPOTHESIS) |
| 4 | Content hours measured on earlier waves and a reviewer available |
| 5 | BestTime validation for the cluster approved and recorded, or the owner accepts "no crowd data" |
| 6 | Season, ferry, train and permit rules written with an owner |
| 7 | For getaway clusters: at least one on-site check of pins |

## 3. Adding a cluster

1. Add the launch area (code, centre or polygon, aliases). Hill towns have no `places` record: no Lonavala, Mahabaleshwar, Panchgani, Matheran or Alibaug record was found (VERIFIED), so the area definition must carry its own geometry.
2. Add rows to the import file; dry run; apply; verify.
3. Set the area `supported`, only after its destinations are published.
4. Roll back by setting the area unsupported and its records to draft.

No new catalogue load is needed: the dump already holds the venues, and ids stay stable.

## 4. Keeping the catalogue current

* Refresh with the existing pipeline (`scripts/venue_ingest.py scheduled` or `venue_refresh.sh`), never by recreating the database.
* Run it first on a copy with `--dry-run`, then review changes to published records: name, category, point, boundary, deactivations.
* A published record can be deactivated by the source (`source_removed`, `merged`). Report that after each run; mass deactivation is already capped (`venues/upsert.py:36-37, 370`).
* New venues must arrive unpublished (curation table). With status toggling, a post-refresh step is mandatory.
* Editorial records are outside the OSM deactivation scope (`deactivate_missing` filters on the OSM source).

## 5. Future-proofing, without building it

* Keep area definitions data-driven so a third state needs rows, not code.
* Keep `country_code` and `timezone` per record (already present).
* The dump covers 14 countries. A publication allow-list also keeps those records hidden until wanted.
* Outside the brief's geography, do nothing now: no new provider, telecom integration or infrastructure.
