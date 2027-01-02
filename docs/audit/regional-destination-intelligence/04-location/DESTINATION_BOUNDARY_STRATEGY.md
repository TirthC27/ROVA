# Destination boundary strategy

Agent D, 2026-12-31. Proposal only; no schema, data or code was changed. Figures come from `GEOFENCING_ACCURACY_AUDIT.md`.

## 1. Options

| Strategy | Supported today | Use it for | Limitation |
|---|---|---|---|
| Fixed circular radius | Yes (200/400 m defaults for footprints) | Nearby lists only | Covers roads and neighbours of small venues; misses most of large ones |
| Destination-specific radius | Column exists, `geofence_radius_m` 25 to 3,000 (`discovery/models.py:135`); values are category defaults | Footprint check for curated point-only places | A circle is not evidence of presence; keep it out of crowd counting, as the code does now |
| Polygon | Yes, presence | Primary strategy for presence | 34 % of records have none; OSM outlines are not verified perimeters |
| Multipolygon and holes | Yes | Split beaches; exclusion zones authored as holes | |
| Entrance areas | No | Not needed for launch | Would add authoring and maintenance work for little gain |
| Exclusion zones | Only as polygon holes | Roads or water inside a venue | Manual authoring |
| Overlaps | Smallest polygon, 1.5 ratio | Keep | Parent/child relation is not modelled (Agent A scope) |
| GPS uncertainty buffer | Inward buffer equal to accuracy | Keep for large venues | Removes most small venues (section 2 of the accuracy audit) |

## 2. Recommendation

Keep polygon-first evaluation on the device with circles only as wake-up signals. It minimises collected data and already exists. Do not replace it with radius-only presence.

Treat boundaries as a **per-destination attribute of the curated launch list**, with four classes:

| Class | Definition | Presence | Footprint | Work |
|---|---|---|---|---|
| A | Reviewed polygon, large enough that its core survives a 35 to 50 m shrink | On | Polygon or distance to polygon | Visual review against a map |
| B | Polygon that needs editing: duplicates, roads inside, wrong extent | On after edit | Same | Merge or redraw; record the edit's source |
| C | Point-only, or too small to survive a 20 m shrink (for example Gateway of India) | Off; do not claim presence | Radius | None, or draw a surrounding precinct where one honestly exists |
| D | Street or promenade with no record (Church Street, MG Road, Linking Road, Colaba Causeway, Marine Drive) | On only with a curated corridor polygon | Same | New records and hand-drawn or OSM-way-derived corridors |

Trade-off for class D: `boundary_type` allows only `mapped`, `associated`, `none` (`discovery/models.py:121-129`), and eligibility requires `mapped` or an enabled `associated` (`geofences.py:31-36`). A curated boundary therefore needs either a schema change (a `curated` type, honest provenance) or editing OSM upstream and re-importing (no code change, slower, subject to OSM rules). Labelling hand-drawn shapes `mapped` would misstate provenance and a re-import would overwrite them. This is a decision for the product owner and the database plan.

## 3. Changes worth considering (product decisions, not made)

1. **Footprint verification uses the polygon when one exists** (distance to boundary no more than accuracy). Users would stop being rejected inside large parks. Cost: a small server change.
2. **Confirmation rule for large isolated venues**: accept two consistent inside fixes even when the edge distance is below accuracy. Recall rises; roadside false positives rise too. Measure on devices before choosing; keep today's rule until then.
3. **Recheck while still inside a large circle** (for venues with circles over about 500 m), for example on a further region or activity signal. Adds fixes and battery use (LOC-004).
4. **Merge duplicate records** (two Juhu Beach records) before any crowd display, or counts split across ids and each stays below 10.

## 4. Launch preconditions per destination

- A stable id and one record per real place.
- A boundary class A to D, recorded.
- For A, B, D: eligible under the server predicate, monitoring circle at most 2,500 m.
- At least one device walk-through before any presence-derived statement is shown (Local Kiro, `PHYSICAL_DEVICE_CHECKLIST.md`).

Nearby discovery needs only a correct representative point. Do not block launch on polygons for discovery.
