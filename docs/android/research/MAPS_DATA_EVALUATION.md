# Map data sources for ROVA offline maps (evaluation)

Owner: Kiro Local, Lane D. Date: 2026-12-17. Scope: basemap tiles for offline 2D packages, elevation data (DEM) for the Plus 3D terrain feature, and what the backend needs to decide (B-09, B-10, B-11). Every statement below cites the page it comes from. Pages were read on 2026-12-17 with `web_fetch`; terms change, so the owner must re-check them before production use.

This is not legal advice. Licences marked "owner decision" need the owner's approval before any production use.

## Summary

| Source | Use in ROVA | Licence / terms | Offline redistribution | Verdict |
|---|---|---|---|---|
| Protomaps basemap daily build + `pmtiles extract` | 2D vector packages (PMTiles v3), dev and demo extracts | Tiles: ODbL "Produced Work" of OpenStreetMap, attribution required [P1] | Yes, as copies on our own storage; hotlinking discouraged [P1] | **Recommended** for B-10 |
| OpenFreeMap public instance | Not for package building | Free service with ToS; automated collection forbidden except bounded per-user offline downloads [O1] | Only user-started downloads ≤ 3,000 tiles and ≤ 50 MB each [O1][O2] | **Do not use** for server-built packages |
| OpenFreeMap self-hosted / planet download | Possible alternative | Software MIT; data OSM (ODbL), OpenMapTiles schema, attribution "OpenFreeMap © OpenMapTiles Data from OpenStreetMap" [O2] | Yes, from our own copy | Fallback only (different schema from the ROVA style) |
| AWS Terrain Tiles (Mapzen/Tilezen Terrarium) | DEM candidate | Mixed sources, attribution list required [T1][T2] | Allowed with the per-source attribution | Possible, attribution is long and mixed |
| Copernicus DEM GLO-30 | DEM candidate | Free licence; mandatory notice "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved" (plus "produced using" when modified) [C1] | Allowed with the notice [C1] | **Recommended** for B-11 (owner decision) |
| SRTM (USGS) | DEM candidate / gap fill | Public domain in the US; USGS asks for credit "SRTM data courtesy of the U.S. Geological Survey" [T2] | Yes | Acceptable; older, voids in steep terrain |
| Mapterhorn | Ready-made Terrarium PMTiles | Aggregates several DEM sources; per-source attribution page is rendered by script and could not be read [M1][M2] | `pmtiles extract` documented [M2] | Promising; licence check outstanding |

## Basemap tiles

### Protomaps basemap

- The Protomaps Basemap is "derived from OpenStreetMap", available as one PMTiles archive, and "distributed as an Open Database License Produced Work (OpenStreetMap attribution required)" [P1].
- "URLs may change and hotlinking to these downloads are discouraged. Instead, you should copy the tileset to your own Cloud Storage." [P1]
- **Is `pmtiles extract` from published builds permitted?** Yes. The same page says: "To download a cutout of a specific region, rather than the entire world map, see the CLI's extract command", and recommends `--maxzoom` to limit size [P1]. The CLI documentation describes `pmtiles extract https://example.com/INPUT.pmtiles OUTPUT.pmtiles --maxzoom=MAXZOOM` with a remote source, `--region`, `--bbox` and `--download-threads` [P2]. ROVA's use (extract once, store the copy on ROVA storage, serve from there) matches both requirements: it is a documented partial download, and the app never hotlinks `build.protomaps.com`.
- `pmtiles serve` does not serve raw `.pmtiles` files or Range requests ("requests for the raw file … are not supported. A standard web server … can serve those") [P2]. ROVA packages are raw archives downloaded with Range, so a plain static/object store is the right host.
- Builds: the v4 daily channel is "compatible with @protomaps/basemaps style v4.0.0 and newer"; BLAKE3 hashes are published; the bucket keeps "all builds for the past week" and "the latest build for each patch version" [P1]. The dev stack pins a build date (`extract.ps1 -Build 20261217`) and records SHA-256 of every output.
- Attribution in the app: OSM requires (1) credit to OpenStreetMap and its contributors and (2) making clear the data is available under the ODbL, for example by linking to the copyright page [OSM1]. ROVA shows "Protomaps © OpenStreetMap contributors" permanently on every map (RovaMap overlay) and the manifest carries `license_name: ODbL-1.0` and `license_url: https://www.openstreetmap.org/copyright`.
- Share-alike: "If you alter or build upon our data, you may distribute the result only under the same license" [OSM1]. Extracts are a Produced Work; if ROVA ever ships modified OSM data, that derived database must be offered under the ODbL.

Dev stack status: real extracts from build 20261217 at max zoom 15 are in the gitignored `android/devtools/maps/data/tiles/`: South Goa 4.83 MB (4,825,884 bytes, SHA-256 `21818dc0…dde3`) and Tirthan Valley 2.29 MB (SHA-256 `412d966e…d934`). They render with the original ROVA style for the Protomaps v4 schema (`core/maps/src/main/assets/rova-map/style-light.template.json`).

### OpenFreeMap

- Terms of Service, last updated 24 November 2026 [O1]: users must not "collect data from the service in automated ways, except for offline downloads as described below". Offline downloads are allowed only if each download is "at most 3,000 tiles and at most 50 MB", uses "at most 4 parallel requests" and sends "a unique User-Agent identifying your app"; larger areas must be "several separate downloads, each started by the user". Anything else needs contact with OpenFreeMap.
- The home page repeats the same limits and states: "Attribution is required … OpenFreeMap © OpenMapTiles Data from OpenStreetMap", "The license of this project is MIT. Map data is from OpenStreetMap", and the schema "is unmodified OpenMapTiles" [O2].
- **Conclusion:** there is no bulk use of the public instance. Building ROVA packages on a server from the public instance would be automated collection and is not allowed. Bounded per-user downloads are allowed, but they do not fit ROVA's architecture (one verified PMTiles package per region from ROVA storage, ADR-B010). Note: the brief for this task said "no offline use of the public instance"; the current terms are slightly more permissive (bounded user-started downloads), which does not change the recommendation.
- Self-hosting OpenFreeMap or using its planet downloads is possible [O2], but the OpenMapTiles schema would need a second ROVA style. Kept as a fallback only.

## Elevation data (DEM) for Plus 3D terrain

The contract already models terrain packages: `GET /api/v1/maps/terrain/manifest` returns a `PackageManifest` with `kind: terrain_3d`, `tile_type` png/webp and `tile_encoding` terrarium or mapbox, gated by Plus (`entitlement_check: offline_entitlement_proof`) (contracts/openapi.yaml 0.2.0; docs/backend/OFFLINE_ENTITLEMENTS.md).

### AWS Terrain Tiles (Terrarium)

- Registry entry: "A global dataset providing bare-earth terrain heights, tiled for easy usage and provided on S3"; the licence field links to the Tilezen attribution document [T1].
- The attribution document lists required credits per source, including "Europe terrain data produced using Copernicus data and information funded by the European Union - EU-DEM layers", "United States 3DEP (formerly NED) and global GMTED2010 and SRTM terrain data courtesy of the U.S. Geological Survey", "Global ETOPO1 terrain data U.S. National Oceanic and Atmospheric Administration", and national datasets (Australia CC BY 4.0, Austria CC BY 3.0 AT, Canada OGL, NZ CC BY 3.0 NZ, Norway CC BY 4.0, UK OGL v3, Mexico INEGI) [T2].
- Attribution "needs to appear in a place that is reasonable to the medium" [T2]. For India (Goa, Tirthan Valley) the contributing sources are the global ones (SRTM, GMTED2010, ETOPO1), so the in-app credit for those regions is short, but a global product must carry the full list.
- Redistribution: allowed under the listed licences with attribution. The tiles are 256 px PNG Terrarium; ROVA would re-package extracts into PMTiles.

### Copernicus DEM GLO-30

- GLO-30 is a Digital Surface Model (includes buildings and vegetation) at 30 m, "available worldwide with a free license" [C1]; on AWS, "GLO-30 Public and GLO-90 are available on a free basis for the general public" under the Copernicus licence [C2].
- User obligation when distributing GLO-30: inform the public with "© DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved"; when adapted or modified (Terrarium tiles are a modification), use "produced using Copernicus WorldDEM-30 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018 provided under COPERNICUS by the European Union and ESA; all rights reserved." [C1]
- "GLO-30 Public provides limited worldwide coverage at 30 meters because a small subset of tiles covering specific countries are not yet released" [C2]. Coverage of the Goa and Kullu tiles was **not verified** here; the backend must check the bucket's `tileList.txt` [C2] for each region (GLO-90 is the documented fallback with worldwide coverage).
- Offline redistribution inside an app is distribution to the public, so the notice above must be shown with the terrain view and in the licences screen.

### SRTM

- "SRTM is a public domain dataset … now distributed by USGS"; USGS asks for credit "SRTM data courtesy of the U.S. Geological Survey" [T2].
- Free to redistribute offline. Quality: older (2000) and voids in steep Himalayan terrain; Copernicus is better for Tirthan Valley.

### Mapterhorn

- Protomaps points to Mapterhorn for terrain: "Terrarium-encoded RGB tiles aggregated from multiple global data sources in PMTiles format", with `pmtiles extract` for partial downloads [P1].
- The data access page documents `pmtiles extract --bbox=… https://download.mapterhorn.com/planet.pmtiles` for z0–z12 and per-area archives for z13–z17, as 512 px lossless WebP [M2].
- The attribution page is rendered by script and showed no text when fetched [M1]. **The per-source licence list has not been verified**, so Mapterhorn cannot be recommended until someone reads it in a browser (A-MAP-04).

## Recommendation

1. **Basemap (B-10):** Protomaps daily build, extracted per region with `pmtiles extract --region <boundary> --maxzoom 15`, verified with `pmtiles verify`, published as a PMTiles v3 `basemap_2d` package on ROVA storage (local or S3/R2 presigned, ADR-B010). Attribution text "Protomaps © OpenStreetMap contributors", licence ODbL-1.0 with the OSM copyright URL. This is exactly what `android/devtools/maps/extract.ps1` does locally, so the backend can reuse the procedure.
2. **Terrain DEM (B-11), owner decision:** Copernicus GLO-30 converted to Terrarium-encoded WebP/PNG PMTiles (z0–z12 is enough for an overview terrain view), with the "produced using Copernicus WorldDEM-30 …" notice. SRTM is the public-domain fallback. AWS Terrain Tiles are acceptable if the full attribution list is shown. Mapterhorn could save the build step once its licence list is verified.
3. **Never** build packages from the OpenFreeMap public instance, `tile.openstreetmap.org` or any other public tile server for offline use.
4. **Attribution in the app:** always-visible text on the map (implemented in RovaMap) plus a licences screen listing ODbL, the DEM notice, Noto Sans (SIL OFL 1.1) and the sprite icons (MIT) (A-MAP-05, for the settings/licences screen owner).

## Backend blockers

- **B-09 (region boundaries):** the dev stack publishes bounds only. The South Goa district relation in OSM (relation 1997194) spans 15.136–15.539 N and no longer contains Canacona/Cola Beach, which OSM now maps in Kushavati district (relation 20712447), checked against Overpass on 2026-12-17 (`android/devtools/maps/regions.json`). Tirthan Valley is a river valley, not an administrative unit. The owner must choose between OSM (ODbL) and geoBoundaries (CC BY 4.0) and define the product regions; until then the contract's `boundary_quality: bbox_only` and a rectangle are the honest choice.
- **B-10 (basemap pipeline and hosting):** recommendation 1 above. Android is ready: the downloader, checksum, atomic install and offline rendering consume contract 0.2.0 manifests (ADR-A300 to ADR-A303). Hosting is B-07.
- **B-11 (DEM source):** recommendation 2 above. Android cannot render 3D terrain natively today (docs/android/research/TERRAIN_RENDERER.md), so terrain packages are not downloaded yet.

## Sources

- [P1] Protomaps, "Basemap Downloads", https://docs.protomaps.com/basemaps/downloads
- [P2] Protomaps, "pmtiles CLI", https://docs.protomaps.com/pmtiles/cli
- [O1] OpenFreeMap Terms of Service (last updated 24 November 2026), https://openfreemap.org/tos/
- [O2] OpenFreeMap home page (FAQ, attribution, licence), https://openfreemap.org/
- [OSM1] OpenStreetMap, "Copyright and License", https://www.openstreetmap.org/copyright
- [T1] Registry of Open Data on AWS, "Terrain Tiles", https://registry.opendata.aws/terrain-tiles/
- [T2] Tilezen joerd, "Attribution", https://github.com/tilezen/joerd/blob/master/docs/attribution.md
- [C1] Copernicus Data Space Ecosystem, "Copernicus DEM" (licensing and user obligations), https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM
- [C2] Registry of Open Data on AWS, "Copernicus Digital Elevation Model (DEM)", https://registry.opendata.aws/copernicus-dem/ and readme https://copernicus-dem-30m.s3.amazonaws.com/readme.html
- [M1] Mapterhorn, "Attribution", https://mapterhorn.com/attribution/ (content not readable without a browser)
- [M2] Mapterhorn, "Data Access", https://mapterhorn.com/data-access/
