# OpenStreetMap licensing and attribution (venue catalogue)

Not legal advice. The owner should confirm these points before the live launch (BLOCKERS B-31).

## Source and licence

* Data: OpenStreetMap, © OpenStreetMap contributors, licensed under the Open Database License 1.0 (ODbL).
  <https://www.openstreetmap.org/copyright>, <https://opendatacommons.org/licenses/odbl/1-0/>.
* Distributor: Geofabrik GmbH regional extracts (<https://download.geofabrik.de/>), which redistribute the same
  OSM data under the ODbL. Downloads use an identifying User-Agent. Bulk data never comes from public Overpass
  or Nominatim instances. The validation script fetches 12 objects from the OSM API at 1 request per second.
* Licence fee: none. Costs are compute, storage and bandwidth only (see SPRINT1_REPORT.md).
* Timezone polygons: [timezone-boundary-builder](https://github.com/evansiroky/timezone-boundary-builder)
  (release `2026f`, `timezones.geojson.zip`), ODbL 1.0, derived from OpenStreetMap. Attribution: "Timezone
  boundaries: timezone-boundary-builder, © OpenStreetMap contributors (ODbL)". Free, downloaded once per release
  from GitHub. Stored in `timezone_areas` and used **only internally** to compute one IANA timezone id per venue
  (`destinations.timezone`). The polygons themselves are never served by the API.

## What ROVA must do

| Obligation | How it is met |
|---|---|
| **Attribution** wherever OSM-derived venue data or boundaries are shown | Every venue detail has `provenance` with `source_name: OpenStreetMap`, `text: "© OpenStreetMap contributors"`, licence name and URL, and a link to the OSM object. The boundary endpoint returns the same `attribution`. **Android must display it** on venue details, boundary overlays and map views (same rule as for map tiles, DATA_PROVIDERS.md) |
| The venue catalogue is a **Derivative Database** (OSM data filtered, normalized, merged and combined with ROVA ids) | If ROVA *publicly uses* a Produced Work from it (the app showing venues), ODbL §4.6 requires offering the derivative database, or a file of the changes and the method used to make it, under the ODbL. The method is fully in this repository (`venue_rules.yaml`, `countries.yaml`, pipeline code). The owner must decide how to offer the derived data on request, e.g. an export of the OSM-derived columns of `destinations` + `destination_osm_refs` |
| **Collective Database** | Data from other sources (Wikidata CC0, ROVA crowd aggregates, user content) kept in separate columns/tables is not subject to share-alike, provided it is not derived from OSM. Fields copied from OSM onto a Wikidata destination (boundary, alt names, OSM refs) are OSM-derived |
| No technical restrictions on the offered data | Any export must be in an open format (e.g. GeoJSON/CSV/PBF), not DRM-protected |
| Keep the licence notice | `data_sources` rows `osm-destinations` and `osm-boundaries` store licence name, URL, attribution text and terms URL |
| Timezone polygons (ODbL, derived from OSM) | Used internally only; the API returns just the IANA id (a fact such as `Europe/Vienna`), not the polygons. The id is computed from OSM-derived data, so treat `destinations.timezone` of OSM venues as part of the OSM-derived columns when offering the derivative database. The release tag is stored in `timezone_areas.release`. There is no `data_sources` row for this dataset |

## Notes

* OSM tags such as `opening_hours` are stored raw (`opening_hours_raw`, unverified). They reach `opening_hours`
  only through the strict parser, with `hours_source_id = osm-destinations`.
* Names in other languages (`name:hi` etc.) come from OSM contributors and carry the same licence.
* Photos are not taken from OSM. Licensed photos come only from Wikimedia Commons, as before.
