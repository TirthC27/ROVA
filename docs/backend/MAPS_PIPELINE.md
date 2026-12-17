# Offline maps and 3D terrain pipeline

## Sources (evaluated 2026-12-17)

| Layer | Source | Licence / terms | Offline redistribution | Decision |
|---|---|---|---|---|
| Region boundaries | OpenStreetMap admin relations via Nominatim `lookup` | ODbL 1.0, "© OpenStreetMap contributors" | Allowed with attribution (share-alike for derived databases) | **Adopted** (`app/domains/maps/osm_regions.py`) |
| 2D vector basemap | Protomaps daily planet build (`build.protomaps.com/<YYYYMMDD>.pmtiles`, Protomaps Basemap v4.15.2, max z15) | ODbL Produced Work from OSM and Natural Earth; attribution required | Allowed. Self-hosted PMTiles; no public tile server is used | **Adopted for evaluation and demo** |
| Style | `@protomaps/basemaps` 5.7.2 → `backend/maps/styles/protomaps-{light,dark}.json` | BSD-3 (code), CC0 (style design) | Yes | Adopted |
| Fonts | `protomaps/basemaps-assets@028c18f` (Noto Sans Regular/Medium/Italic, 768 PBF ranges) | SIL OFL 1.1 (OFL.txt shipped in `glyphs.zip`) | Yes | Adopted |
| Sprites | same repo, `sprites/v4` light + dark | MIT-derived (tangrams/icons) | Yes | Adopted |
| 3D terrain (Plus) | Mapterhorn planet PMTiles (`download.mapterhorn.com/planet.pmtiles`, terrarium-encoded WebP, 512 px, max z12). For India the underlying DEM is **Copernicus GLO-30** | Mapterhorn adds no licence. Copernicus GLO-30 "full, free and open" licence with mandatory credit. Mapterhorn's FAQ states offline storage is allowed and recommends `pmtiles extract` for bulk use | Yes, with Copernicus credit | **Adopted for evaluation and demo**. A self-built alternative from Copernicus GLO-30 COGs (AWS Open Data) and rio-rgbify remains possible if the owner prefers ROVA-built tiles |

Attribution shown in the app (from the manifest): `© OpenStreetMap contributors · Protomaps`. For terrain:
`© Mapterhorn · Copernicus GLO-30: DLR e.V. 2010-2014, Airbus Defence and Space GmbH 2014-2018, provided under
COPERNICUS by the European Union and ESA`.

## Build

```bash
PMTILES_BIN=$(which pmtiles) uv run python scripts/build_region_maps.py --region goa --build-date 20261216
```

For each region (state and districts), the build:

1. Clips the basemap with `pmtiles extract <protomaps build> --region=<OSM boundary> --maxzoom=15`.
2. Clips the terrain with `pmtiles extract <mapterhorn planet> --region=<OSM boundary> --maxzoom=12`.
3. Writes shared assets once per assets commit: two style JSON files, `glyphs.zip`, `sprites.zip`.
4. Computes size and SHA-256 for every asset and registers published packages: 2D `free`, terrain `plus`.

Pin `--build-date` to a build that exists. Protomaps keeps recent daily builds only; the dates are listed at
`https://build-metadata.protomaps.dev/builds.json`. Rebuilding with a new date and `--version 2` publishes an
update. Clients see the higher `version` in `GET /maps/regions` and keep using v1 until they replace it.

## Measured packages (Protomaps build 20261216, Mapterhorn planet as of 2026-12-17)

| Region | 2D tiles (z0-15) | Terrain (z0-12) | Shared assets (once per device) |
|---|---|---|---|
| Goa (state) | 13.0 MiB | 9.5 MiB | styles 0.13 MiB + glyphs 5.9 MiB + sprites 0.09 MiB |
| North Goa | 8.3 MiB | 5.7 MiB | (same) |
| South Goa | 4.3 MiB | 3.5 MiB | (same) |
| Kushavati | 3.7 MiB | 5.9 MiB | (same) |

A full-Goa 2D download is therefore about 19 MiB, plus 9.5 MiB for Plus terrain. Extraction took about 5-6 s
per archive from the sandbox, with about 5 % over-fetch.

## Verified end to end

`scripts/verify_offline_download.py --region "South Goa" --account plus` simulates the Android flow against
the demo API. It signs in, searches the region, fetches the manifest and terrain manifest, then downloads
every asset in 1 MiB HTTP Range chunks. All 6 assets matched their published SHA-256.

`scripts/render_offline_map.mjs` then renders from the downloaded files only, in headless Chromium with
MapLibre GL JS 6.22 and the pmtiles protocol. Every non-local request is blocked. Results:

| View | Result |
|---|---|
| Goa overview z8.6 | 429 rendered features (earth, water, landuse, roads, places, boundaries) |
| Panaji z14 | 816 features including buildings and POIs (full-Goa package) |
| Palolem z15 | 107 features (full-Goa package) |
| Western Ghats 3D | terrain + hillshade, pitch 70°, 271 features |

Blocked external requests: **0**. Map errors: **0**. Screenshot:
[`assets/goa-offline-render.png`](assets/goa-offline-render.png).

This verifies the data and style with MapLibre **GL JS**. Rendering on Android uses MapLibre **Native**
(PMTiles is supported from Android 11.8, which reads `pmtiles://file://…`). Kiro Local must confirm on a device
(INTEGRATION_MATRIX).

## Android integration (offline)

1. Download each asset from the manifest using Range requests. On `download_link_expired`, re-fetch the manifest
   and resume at the same byte offset. Verify SHA-256 before activating the package.
2. Unzip `glyphs.zip` → `<dir>/glyphs/` and `sprites.zip` → `<dir>/sprites/`.
3. Load `style-light.json` or `style-dark.json` (matching the app appearance) and replace the placeholders:
   `{ROVA_TILES}` → `pmtiles://file://<dir>/basemap.pmtiles`,
   `{ROVA_GLYPHS}` → `file://<dir>/glyphs/{fontstack}/{range}.pbf`,
   `{ROVA_SPRITE}` → `file://<dir>/sprites/light` (or `dark`).
4. Plus terrain: add source `{"type":"raster-dem","url":"pmtiles://file://<dir>/terrain.pmtiles","encoding":"terrarium","tileSize":512}`,
   call `setTerrain`, and optionally add a hillshade layer. Show terrain only while the offline entitlement proof
   is valid (OFFLINE_ENTITLEMENTS.md).
5. Offline GPS uses the device location provider only. No routing data is included (`offline_routing: false`).

## Limits and open items

* Real-device rendering with MapLibre Native has not been verified yet (Kiro Local).
* Region boundary geometry in the API is simplified (0.0005°) for previews. Packages are clipped with the full
  OSM geometry.
* Storage today is the local filesystem. The S3/R2 presign path is implemented and signature-tested but has not
  been run against a real bucket. **User photo uploads are local-filesystem only**; S3 storage for media is not
  implemented.
