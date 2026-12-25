# Goa real-data validation (2026-12-17)

> Superseded for OpenStreetMap venues by the Sprint 1 pipeline: see [venues/GOA_VALIDATION.md](venues/GOA_VALIDATION.md)
> (550 venues, 375 mapped boundaries, 20/20 spot checks). The Wikidata/Commons findings below still apply.

Commands: `scripts/region_data.py import --region goa` (live Wikidata, Commons and Nominatim), then
`scripts/region_data.py verify --region goa`. The import ran against a scratch database. The resulting
snapshot (`backend/app/demo/data/goa_*.json`) seeds the demo environment reproducibly.

## Boundaries (OpenStreetMap)

| Region | OSM relation | Notes |
|---|---|---|
| Goa (state) | 11251493 | |
| North Goa | 1997193 | |
| South Goa | 1997194 | |
| Kushavati | 20712447 | **Goa's third district (created 2025).** OSM places Canacona, i.e. Palolem, Agonda and **Cola Beach**, in Kushavati, not South Goa |

> **Owner / Kiro Local attention:** the approved mockups label Cola Beach and the Local Awareness feed
> "South Goa". Under current OSM boundaries Cola Beach is in Kushavati. The API returns the district from the
> data (`place.name`). UI copy should not hard-code "South Goa". Recorded as BLOCKERS B-27.

## Destinations (Wikidata) and photos (Wikimedia Commons)

| Check | Result |
|---|---|
| Items returned for the Goa bbox (31 mapped classes) | 155 |
| Dropped as outside the Goa boundary (more than 1 km from the land boundary) | 30, mostly Karnataka and Maharashtra border areas |
| Imported destinations | **125**: North Goa 79, South Goa 28, Kushavati 18 |
| Categories | religious sites 44, forts 21, beaches 17, peaks 10, islands 8, rivers 8, museums 4, heritage 3, villages 3, lakes 2, bay/waterfall/nature reserve/pass/cave 1 each |
| With description (CC0) | 119 of 125 |
| Photos accepted | **71**, every one with author, licence, licence URL and Commons source page. 0 missing attribution |
| Photo licences | CC BY-SA 4.0: 26, CC BY-SA 3.0: 21, CC BY 3.0: 8, CC BY 4.0: 8, CC BY-SA 2.0: 4, Public domain: 2, CC BY 2.0: 2. Non-free files (e.g. fair use) are rejected by the importer |
| Coastal tolerance | Beaches and islets lie on or just past the OSM coastline boundary, so features within 1 km of it count as in Goa |

### Coordinate accuracy: independent spot checks against OpenStreetMap (Nominatim)

| Place | In ROVA | Distance Wikidata ↔ OSM | District |
|---|---|---|---|
| Cola Beach | yes | 106 m | Kushavati |
| Palolem Beach | yes | 163 m | Kushavati |
| Agonda Beach | yes | 175 m | Kushavati |
| Baga Beach | yes | 224 m | North Goa |
| Fort Aguada | yes | 12 m | North Goa |
| Chapora Fort | yes | 17 m | North Goa |
| Cabo de Rama | yes | 32 m | Kushavati |
| Basilica of Bom Jesus | yes | 23 m | North Goa |
| Dudhsagar Falls | yes | 317 m | Kushavati |
| Arambol Beach | yes | 901 m (long beach; the two points mark different stretches) | North Goa |
| Mollem National Park | yes, as "Bhagwan Mahaveer Sanctuary and Mollem National Park" | 4.7 km (large protected area; centroid difference) | Kushavati |
| Calangute Beach, Anjuna Beach, Butterfly Beach, Netravali | **no**. Wikidata has no matching item typed as one of the mapped classes with coordinates | — | — |

Point features agree within 250 m, except long beaches and large parks, where the two sources mark different
reference points.

**Coverage gap:** 4 of 15 well-known places are missing. Wikidata alone under-represents beaches, so an OSM
adapter (`natural=beach`, `tourism=viewpoint`, plus `opening_hours`, ODbL) is the recommended next data step.
This is recorded as a follow-up rather than filled with invented entries.

## Update: OpenStreetMap secondary source (merged into `backend/initial` 2026-12-17)

Source: Geofabrik `asia/india/western-zone-latest.osm.pbf` (225 MB, 2026-12-17, MD5 verified), processed with
the two-pass extractor in **5.2 s** (pass 1: tag filter, 61,450 tagged objects; pass 2: 26,085 way nodes).

| Check | Result |
|---|---|
| Named OSM features in the Goa bbox (10 mapped tags) | 225 |
| Outside Goa boundary (> 1 km) | 11 dropped |
| Merged into an existing Wikidata destination via `wikidata=` tag | 23 (opening hours added to these where parseable) |
| Duplicates of existing destinations (≤ 300 m with similar name, or ≤ 150 m with the same category) | 13 skipped |
| **New destinations** | **178**: beaches 64 more (81 in total), viewpoints, peaks, museums, waterfalls, forts, nature reserves, islands, caves, bays |
| Total | **303** (Wikidata 125 + OSM 178): North Goa 179, South Goa 65, Kushavati 59; 0 outside the boundary |
| Verified opening hours | 5 (only strict-subset OSM values are imported; others stay unknown) |
| Spot checks | **13/15** present (was 11). Anjuna Beach 43 m and Butterfly Beach 6 m from OSM. Still missing: Calangute Beach (not a named `natural=beach` feature in OSM) and Netravali |
| Cross-source near-duplicates (≤ 500 m, name similarity > 0.3) | 1: "Near Chapora Fort" (an OSM viewpoint, 474 m away). This is a distinct feature and was kept |
| Photos | Unchanged (71). OSM features carry no licensed photos |
