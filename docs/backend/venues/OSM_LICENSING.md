# OpenStreetMap licensing (venue catalogue, places, timezones)

Authoritative licensing analysis for ROVA's use of OpenStreetMap (OSM) data. BLOCKERS B-31.

> **Status: technical requirements implemented in the backend; not legally confirmed.** No lawyer has been
> appointed. Nothing in this document is legal advice, and ROVA must not describe its OSM use as legally
> compliant until a qualified lawyer has reviewed it (open item 2). Publication of ROVA-OpenData is waiting for
> founder approval (open item 1).

Founder decisions (binding): **Option A**, publish the OSM-derived venue database under the ODbL in a separate
public GitHub repository `ROVA-OpenData`; keep the main ROVA repository, pipeline code, rule files, scoring,
BestTime data, user data and crowd intelligence private.

## 1. Sources read (official texts, all read on 2026-12-25)

| Source | URL | What applies to ROVA |
|---|---|---|
| ODbL 1.0 full text | <https://opendatacommons.org/licenses/odbl/1-0/> (plain text <https://opendatacommons.org/licenses/odbl/odbl-10.txt>, SHA-256 `607680718977f6f6c9607972afd98f208573f19251315ed1362a8589b51beaf5`) | Definitions (Derivative Database, Collective Database, Produced Work, Publicly, Substantial); §4.2 notices; §4.3 notice for Produced Works; §4.4 share-alike; §4.5 limits (collective databases, produced works, internal use); §4.6 access to derivative databases; §4.7 no technological restrictions, parallel distribution, authentication allowed |
| OSMF Licence page | <https://osmfoundation.org/wiki/Licence> | OSM data is licensed under ODbL 1.0 (since September 2012); links to the guidelines below |
| OSMF Attribution Guideline (adopted 2021-06-25) | <https://osmfoundation.org/wiki/Licence/Attribution_Guidelines> | Attribution text and placement: credit "OpenStreetMap", make clear the data is under the ODbL (link to openstreetmap.org/copyright); "© OpenStreetMap contributors" is acceptable; interactive maps: credit in a corner, may collapse only after dismissal, interaction or 5 s, licence info must remain findable; databases: attribution and ODbL text or link in a readme or metadata; geocoders and applications that use them must credit OSM |
| OSMF Licence and Legal FAQ | <https://osmfoundation.org/wiki/Licence/Licence_and_Legal_FAQ> | Produced Works: recipients can ask for the data and any Derivative Database used; the OSMF cannot grant exceptions; Contributor Terms act as the contents licence; guidelines carry no formal legal weight; OSMF does not review individual setups (§1.13, §5) |
| Collective Database Guideline (endorsed 2016-06-17) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Collective_Database_Guideline_Guideline> | OSM and non-OSM data are independent (collective, no share-alike for the non-OSM part) when, per data type and regional cut, a property is all OSM or all non-OSM; references by database key are allowed; "complement a proprietary list with OSM, removing duplicates" is **not** covered |
| Produced Work Guideline (endorsed 2014-06-06) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Produced_Work_-_Guideline> | A result intended for extracting the original data is a database, not a Produced Work; publishing a Produced Work still requires publishing the underlying (derivative) database under §4.6 |
| Substantial Guideline (endorsed 2014-06-06) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Substantial_-_Guideline> | Insubstantial: < 100 features, non-systematic selections, or an area of up to 1,000 inhabitants; repeated small extractions count as one. ROVA's 1.18 M venues in 14 countries are systematic and substantial |
| Regional Cuts Guideline (endorsed 2014-06-06) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Regional_Cuts_-_Guideline> | For maps: a cut of at least a country, no holes, may come from OSM while other cuts come from other sources. ROVA uses OSM in every country it imports, so no regional-cut split applies |
| Horizontal Map Layers Guideline (endorsed 2014-06-06) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Horizontal_Map_Layers_-_Guideline> | Per feature type: if all data of a type is non-OSM, share-alike does not apply to it; adding non-OSM features of the same type "not already in OSM" makes them interact (must be shared) |
| Trivial Transformations Guideline (**proposal stage**, not endorsed) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Trivial_Transformations_-_Guideline> | Format conversion, filtering, simplification, reprojection and purely algorithmic augmentation using OSM data only add nothing that must be shared. Not relied on for any decision below because it is not adopted |
| Geocoding Guideline (endorsed 2017-08-24) | <https://osmfoundation.org/wiki/Licence/Community_Guidelines/Geocoding_-_Guideline> | Geocoders and applications using them must credit OSM. Geocoding with a **Derivative Database** (ROVA's `/search` runs on its derived catalogue) triggers share-alike on that database when publicly used |
| OSM copyright page | <https://www.openstreetmap.org/copyright> | Credit OpenStreetMap and make clear the data is under the ODbL (linking this page is enough); when distributing OSM in data form, name and link the licence directly |
| Database Contents License 1.0 | <https://opendatacommons.org/licenses/dbcl/1-0/> | Licence for individual contents, used together with the ODbL |
| timezone-boundary-builder | <https://github.com/evansiroky/timezone-boundary-builder> | Output data is ODbL ("almost completely comprised of OpenStreetMap data"); code MIT |
| Wikidata licensing | <https://www.wikidata.org/wiki/Wikidata:Licensing> | Structured data (items, labels, descriptions) is CC0 |
| GitHub file and repository limits | <https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-large-files-on-github>, <https://docs.github.com/en/get-started/using-git/troubleshooting-the-2-gb-push-limit> | Warning above 50 MiB, files above 100 MiB blocked; repositories ideally < 1 GB, < 5 GB strongly recommended; 2 GiB per push |
| GitHub Releases | <https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases> | Up to 1000 assets per release, each under 2 GiB, no limit on total release size or bandwidth |
| Git LFS billing | <https://docs.github.com/en/repositories/working-with-files/managing-large-files/about-storage-and-bandwidth-usage> | Free plans: 10 GiB LFS storage and 10 GiB bandwidth per month; downloads by others count against the owner |
| Geofabrik download server | <https://download.geofabrik.de/> | Free OSM extracts, normally updated daily, without user names, user ids and changeset ids |

## 2. How the ODbL applies to ROVA

* **ROVA holds a Derivative Database.** The venue catalogue (`destinations` with `osm_type` set,
  `destination_osm_refs`), the OSM-imported `places` and the computed `destinations.timezone` are OSM data that
  ROVA filtered, classified, deduplicated, merged with Wikidata records, associated with building outlines and
  enriched with administrative names and timezone ids. That is "translation, adaptation, arrangement,
  modification" of a Substantial part (ODbL §1 "Derivative Database"; Substantial Guideline).
* **ROVA publicly uses it.** The app and API show venue names, locations, boundaries and categories to users who
  are not under ROVA's control (§1 "Publicly"). Whether each API response is a Produced Work or itself a database
  extract is not decisive (open item 3a): either way §4.4 (share-alike) and §4.6 (offer the database) apply,
  because a Derivative Database is publicly used when a Produced Work from it is publicly used (§4.4c). The
  Geocoding Guideline says the same for `/search`.
* **Development and staging databases are internal** (§4.5c) as long as only ROVA and its contractors access them.

### Obligations

| # | Requirement | Source | ROVA implementation | Status |
|---|---|---|---|---|
| 1 | Notice with every publicly used Produced Work: content obtained from the database, available under the ODbL | ODbL §4.3; Attribution Guideline | API 0.6.0: `attributions[]` on `DestinationPage`, `ExploreResponse`, `SearchResponse`, `DestinationDetail`; `provenance` and boundary `attribution` gain `attribution_url` (copyright page), `license_notice` (§4.3 text), `database_url`. Android displays them (section 5) | Backend done. **Android pending** |
| 2 | Credit "OpenStreetMap" visibly, link to openstreetmap.org/copyright, legible, near the work | Attribution Guideline; openstreetmap.org/copyright | `text` = "© OpenStreetMap contributors", `attribution_url` = <https://www.openstreetmap.org/copyright>. Android requirements in section 5 | Backend done. **Android pending** |
| 3 | Interactive maps: credit in a map corner; collapse only after dismissal, interaction or 5 s; licence info findable | Attribution Guideline, "Interactive maps" | MapLibre attribution control with the map manifest's `attribution.text` (`© OpenStreetMap contributors · Protomaps`, MAPS_PIPELINE.md) | **Android pending** |
| 4 | Derivative Database that is publicly used must be licensed only under the ODbL | ODbL §4.4a, §4.4b | ROVA-OpenData is published under ODbL 1.0 (LICENSE carries the full text) | Prepared; **publication pending founder approval** |
| 5 | Offer the entire Derivative Database (or the alteration file / method) in machine-readable form, free of charge over the internet, to recipients of the Produced Work | ODbL §4.6; Produced Work Guideline; FAQ 1.7 | Option §4.6a, the entire database: `scripts/venue_open_data_export.py` writes gzip GeoJSON Lines per country plus `manifest.json`; published as GitHub Release assets (free, no login). The app/API points to it via `ROVA_OPEN_DATA_URL` → `database_url` and the "Open data & licences" screen | Code done; **not run on the live database yet; not published** |
| 6 | Include the licence (or its URI) with the database and in relevant documentation; keep copyright and licence notices intact; put notices where users look (readme) | ODbL §4.2b-d; Attribution Guideline, "Databases" | Every release contains `LICENSE` (ODbL full text, hash-pinned), `ATTRIBUTION.md`, `README.md`, `SCHEMA.md`; `manifest.json` names the licence and attribution | Done in the export |
| 7 | No terms or technological measures that restrict the ODbL rights; access control allowed; restricted copies allowed only with an unrestricted parallel copy | ODbL §4.7a-c, §4.8 | ROVA-OpenData is the unrestricted copy (plain gzip, no login, no DRM). The authenticated API and app caches are then permitted (§4.7b, §4.7c). ROVA's terms of service must not claim restrictions on reuse of OSM-derived data beyond what §4.7b allows | Export done. **Terms of service wording to be checked (open item 3b)** |
| 8 | Contents added to the Derivative Database must be compatible with the ODbL | ODbL §4.4d | Only OSM data, Wikidata (CC0) values on Wikidata-linked records, and ROVA's own identifiers are exported | Done |
| 9 | Collective Database boundary: non-OSM datasets stay independent | ODbL §4.5a; Collective Database, Horizontal Layers guidelines | Section 3 | Design documented; **legal confirmation pending** |
| 10 | Timezone ids computed from ODbL timezone polygons | ODbL §1 "Derivative Database"; timezone-boundary-builder licence | `timezone` is part of the export; credited in ATTRIBUTION.md; release listed in `manifest.json` | Done |
| 11 | Keep the offered copy current with the data in public use | ODbL §4.6 (offer to recipients of the Produced Work) | Release after the scheduled refreshes, at least every 7 days (section 6) | Process documented; **operations pending** |
| 12 | Source etiquette: Geofabrik usage, no bulk Overpass/Nominatim | Geofabrik; OSMF usage policies | Unchanged: Geofabrik extracts, identifying User-Agent; credited in ATTRIBUTION.md | Done |

## 3. Collective Database boundary (what stays private and why)

The rule applied (Collective Database Guideline): a dataset stays independent of the OSM data when, for each
property of a primary feature, its values come either entirely from OSM or entirely from elsewhere within the
regional cut, and the datasets are joined only by a key. ROVA joins its private datasets to venues by the ROVA
id (`destinations.id`), which is allowed ("a reference ... by a database key").

| Data | OSM data inside? | Decision | Reason |
|---|---|---|---|
| Crowd observations, aggregates, predictions (`crowd_*` tables) | No | **Private** (not exported) | Values are ROVA contributor counts and models; OSM only supplies the venue they are attached to (by id) and the geofence match. A non-OSM property added by reference (Guideline bullets 3 and 4) |
| BestTime visit-time data | No | **Private** | Third-party data under its own terms; attached by id |
| User data (accounts, wishlists, footprints, photos, Local Awareness, votes, counts) | No | **Private** | Personal data; joined by id |
| ROVA ids | No (assigned by ROVA) | **Exported** | Needed to make the database usable: stable across OSM edits, renames and merges, so releases can be compared and places linked (`place_id`). Exposing them reveals nothing private; they are already public through the API |
| `is_hidden_gem` | No | **Private** | Editorial selection by ROVA administrators (`PATCH /internal/admin/destinations/{id}`); no OSM value is used for this property |
| `geofence_radius_m` | Derived: a fixed default from the category (200 m; 400 m for beaches and nature reserves) | **Private** | A ROVA product setting for crowd matching, not a description of the place. Contains no OSM value; it is a function of the exported `category`. If counsel considers it part of the Derivative Database, publishing that one-line rule satisfies §4.6b (open item 3c) |
| `crowd_contribution_eligible` | Derived from OSM tags (religious sites, memorials) | **Private** | A ROVA privacy policy flag for the crowd feature. Same reasoning and fallback as the geofence (open item 3c) |
| Wikidata descriptions | No (Wikidata, CC0) | Not exported | Not OSM, so not required; could be added freely (CC0) |
| Photos (Wikimedia Commons) | No | Not exported | Each photo has its own licence and author; not part of the database |
| `content_hash`, run ids, `last_import_run_id`, ingestion `stats` | Processing metadata | Not exported | Internal; no information beyond the exported fields |
| Wikidata-linked destinations (Wikidata record enriched by an OSM object) | Yes (names, subcategory, boundary, region, timezone, website/hours where from OSM) | **Exported**, including the Wikidata name, category and location | The record is merged with OSM data (`record_source = wikidata`). Wikidata values are CC0 and compatible (§4.4d) |
| Pipeline code, `venue_rules.yaml`, `countries.yaml`, scoring | Software, not data | **Private** | The ODbL does not apply to computer programs (§2.3a). §4.6a (entire database) is used, so the method does not have to be published; SCHEMA.md describes the transformations in prose |
| `timezone_areas` (timezone-boundary-builder polygons, unmodified) | Yes | Not exported | Used internally, never served; it is the publisher's own public ODbL release (release id in `manifest.json`). The derived per-venue `timezone` is exported |
| `map_regions` boundaries and offline PMTiles | Yes | Out of scope here | Map packages are extracts of the public Protomaps build (a Produced Work, MAPS_PIPELINE.md); the region boundaries are the same OSM relations as the exported `places` (open item 3d) |

**Limits of the boundary.** It holds only while the private datasets add no OSM values. Examples that would
break it: copying OSM tags (e.g. `opening_hours`, `website`) into a crowd or BestTime table; adding venues from
another source only where OSM has none (Horizontal Layers Guideline); deduplicating a proprietary venue list
against OSM (Collective Database Guideline, third example). Any new venue source must be reviewed against this
section before import.

## 4. API attribution (contract 0.6.0, additive)

`Attribution` (used by `provenance`, `description_attribution`, photo and boundary `attribution`, and the new
lists) gains three optional fields:

| Field | OpenStreetMap value | Other sources |
|---|---|---|
| `attribution_url` | `https://www.openstreetmap.org/copyright` | `data_sources.terms_url` (Wikidata: `https://www.wikidata.org/wiki/Wikidata:Licensing`) |
| `license_notice` | `Contains information from OpenStreetMap, which is made available under the Open Database License (ODbL).` plus, once `ROVA_OPEN_DATA_URL` is set, ` ROVA's venue database derived from it is available under the ODbL at <url>.` | `null` |
| `database_url` | `ROVA_OPEN_DATA_URL`, `null` until set | `null` |

New `attributions: list[Attribution]` on `DestinationPage` (`GET /destinations`, `GET /explore/hidden-gems`),
`ExploreResponse` (`GET /explore`), `SearchResponse` (`GET /search`) and `DestinationDetail`
(`GET /destinations/{id}`): the distinct sources of the destinations and places in the response, sorted by name;
the two OSM source rows (`osm-destinations`, `osm-boundaries`) appear once; a destination from another source
with OSM identity adds OpenStreetMap; photos stay attributed per photo. Empty responses return `[]`.
`GET /destinations/{id}/boundary` now attributes the geometry to OpenStreetMap whenever the destination has OSM
identity (previously a Wikidata destination's OSM boundary was attributed to Wikidata).

`ROVA_OPEN_DATA_URL` stays unset until ROVA-OpenData is published: the API must not say the database is
available while it is not. **Publishing ROVA-OpenData and setting `ROVA_OPEN_DATA_URL` must happen before public
launch.** Until then `/internal/admin/diagnostics` lists `ROVA_OPEN_DATA_URL` under `missing_configuration.licensing`.

Not covered by 0.6.0: `GET /quiet-nearby` (crowds domain) returns destination names and locations without an
`attributions` field. Android shows the static OSM attribution on that screen (section 5) until the crowds owner
adds the same field.

## 5. Android requirements (Kiro Local)

Exact strings. Links open in the browser. Every string must stay readable (WCAG contrast; not hidden behind
other UI). Cached and offline content keeps its attribution: store `attributions` with the cached response and
use the constants below as a fallback.

| Where | What to show | Link |
|---|---|---|
| Every map view (explore map, destination map, offline maps, boundary overlays) | MapLibre attribution control, **visible** when the map opens, showing the map manifest `attribution.text` (`© OpenStreetMap contributors · Protomaps`). Do not disable it. It may collapse to the (i) button only after the user dismisses it, interacts with the map, or 5 seconds | `© OpenStreetMap contributors` → <https://www.openstreetmap.org/copyright> |
| Destination detail | Below the content: each `attributions[].text`, joined with ` · `, e.g. `© OpenStreetMap contributors · Data from Wikidata`. Photos keep their own `photo.attribution.text` on or under the photo | Each item → its `attribution_url` |
| Boundary overlay sheet / legend | `attribution.text` of `GET /destinations/{id}/boundary` (`© OpenStreetMap contributors`) next to the boundary type | `attribution.attribution_url` |
| Lists: nearby, map viewport results, explore sections, Hidden Gems, search results | Footer line: `attributions[].text` joined with ` · ` | Opens "Open data & licences" |
| Quiet nearby | Footer line: `attributions[].text` of `GET /quiet-nearby` (contract 0.7.0, origin and alternatives) and of the `/explore` feed it shows, OpenStreetMap once | Opens "Open data & licences" |
| Settings → About → **Open data & licences** (always reachable, also offline) | Text below | As listed |

"Open data & licences" screen text:

> **OpenStreetMap.** Venue, place and map data © OpenStreetMap contributors. OpenStreetMap data is available
> under the Open Database License (ODbL). → <https://www.openstreetmap.org/copyright>
>
> `<license_notice>` (from any OpenStreetMap entry of `attributions`; fallback: "Contains information from
> OpenStreetMap, which is made available under the Open Database License (ODbL).")
>
> **ROVA open data.** ROVA's venue database derived from OpenStreetMap is available under the ODbL at
> `<database_url>`. → `<database_url>` (show this paragraph only when `database_url` is not null)
>
> **Timezones.** Timezone boundaries: timezone-boundary-builder, © OpenStreetMap contributors (ODbL).
> → <https://github.com/evansiroky/timezone-boundary-builder>
>
> **Maps.** Map tiles: Protomaps, built from OpenStreetMap. → <https://protomaps.com>
>
> **Wikidata.** Some names and descriptions: Data from Wikidata (CC0). → <https://www.wikidata.org/wiki/Wikidata:Licensing>
>
> **Photos.** Photos are from Wikimedia Commons; author and licence are shown with each photo.

## 6. Export and update obligations

* **What is offered:** the entire Derivative Database (§4.6a): every destination with OSM identity, active and
  inactive, with the OSM-derived columns; every place imported from OSM boundaries. Field list: ROVA-OpenData
  `SCHEMA.md` (generated from `backend/app/domains/discovery/venues/open_data.py`). How to run and publish:
  [OPEN_DATA_EXPORT.md](OPEN_DATA_EXPORT.md).
* **Where:** public GitHub repository `ROVA-OpenData` (documents and `manifest.json` in git) with the data files
  as **GitHub Release assets** (free, no bandwidth limit, 2 GiB per file). Git LFS is not used: 10 GiB/month free
  bandwidth would block downloads.
* **When:** before public launch, then after the scheduled refreshes, **at least every 7 days** (India refreshes
  every 7 days, other countries every 14; `countries.yaml`). The ODbL sets no deadline (open item 3e); weekly
  keeps the offered copy within one refresh of the data in public use.
* **Retention:** keep every release; at minimum the latest release must stay available while the app is public.
* **Who approves:** the founder approves the first publication and any change to what is exported; routine weekly
  releases follow the checklist in ROVA-OpenData `PUBLISHING.md`.

## 7. Open items

1. **Founder approval to publish ROVA-OpenData.** Contents are staged in `/projects/sandbox/ROVA-OpenData/`
   (sandbox, not a git repository). Needs: approval, GitHub owner/account, the contact address for README.md,
   then the first export against the live database and `ROVA_OPEN_DATA_URL` in production.
2. **Formal legal review outstanding.** ROVA's ODbL compliance is **not legally confirmed**. A lawyer should
   review this document, the export contents, the LICENSE wording on contents (item 3f) and ROVA's terms of
   service.
3. **Unclear questions for the lawyer:**
   a. Are API responses (JSON lists with coordinates, retrievable per bounding box) Produced Works or a publicly
      used database extract? ROVA treats the catalogue as a publicly used Derivative Database either way.
   b. Terms of service: what wording keeps ROVA's API and app terms compatible with §4.7 (the unrestricted
      parallel copy is ROVA-OpenData)?
   c. Are `geofence_radius_m` and `crowd_contribution_eligible` (values computed from OSM-derived categories)
      part of the Derivative Database? Excluded now; adding them to the export is a small code change.
   d. Map packages and `map_regions`: confirm that offline PMTiles extracts of the public Protomaps build need no
      separate database offer, and that region boundaries are covered by the `places` export.
   e. How quickly must an updated derivative database be offered after it changes? The licence gives no period;
      ROVA proposes 7 days.
   f. Contents licence: the OSMF FAQ says OSM's Contributor Terms act as the contents licence. ROVA's LICENSE
      states DbCL 1.0 only for contents rights ROVA itself holds. Confirm this wording.
   g. Wikidata destinations that the pipeline did **not** link to OSM (none in the live database today; Wikidata
      ingestion is disabled, B-08): if both sources are used in one regional cut, deduplication against OSM may
      bring them under share-alike (Collective Database Guideline, third example). They are CC0, so including
      them in the export would be harmless; decide before enabling Wikidata ingestion in live.

## 8. Facts for reference

* Licence: OSM data © OpenStreetMap contributors, ODbL 1.0 (<https://www.openstreetmap.org/copyright>,
  <https://opendatacommons.org/licenses/odbl/1-0/>). Data sources `osm-destinations` and `osm-boundaries` store
  licence name, URL, attribution text and terms URL. No licence fee.
* Distributor: Geofabrik GmbH regional extracts with an identifying User-Agent; no bulk Overpass or Nominatim
  use. The Goa boundary import uses Nominatim `lookup` at 1 request/second (osm_regions.py).
* Timezone polygons: timezone-boundary-builder release `2026f`, loaded into `timezone_areas`, used only to compute
  `destinations.timezone`; the polygons are never served.
* OSM `opening_hours` is stored raw (`opening_hours_raw`) and reaches `opening_hours` only through the strict
  parser with `hours_source_id = osm-destinations`; the export includes parsed hours only from that source.
* Names in other languages (`name:hi` etc.) come from OSM contributors and carry the same licence.
* Photos are never taken from OSM; licensed photos come only from Wikimedia Commons.
