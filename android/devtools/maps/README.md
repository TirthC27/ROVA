# ROVA development map stack (debug only)

Owner: Lane D. Open-data tools that produce **real** offline map packages and a local map server for development and the demo (ADR-A014, ADR-A309). Nothing here is production data, and nothing here is used by a release build.

Everything these scripts write goes to `android/devtools/maps/data/` and `android/devtools/maps/tools/`, both gitignored. They never write anywhere else; in particular they never touch `ROVA_UI/`, which is read-only.

## What you get

| Output | Path | Notes |
|---|---|---|
| go-pmtiles CLI 1.31.2 (BSD-3-Clause) | `tools/pmtiles.exe` | Official Windows release, SHA-256 pinned in `setup.ps1` |
| Noto Sans glyph PBFs (SIL OFL 1.1) and the Protomaps v4 "light" sprite (MIT, from tangrams/icons) | `data/fonts/`, `data/sprites/` | From `protomaps/basemaps-assets` at a pinned commit |
| APK glyph subset + sprite | `data/app-assets/rova-map/` | Bundled into **debug** builds of `:core:maps` (see `core/maps/build.gradle.kts`) for offline styles |
| Online dev style | `data/style/rova-dev.json` | Generated from `core/maps/src/main/assets/rova-map/style-light.template.json` |
| Combined dev extract | `data/tiles/rova-dev-combined.pmtiles` | Both regions, read by the online dev style with HTTP Range |
| Offline packages | `data/tiles/<slug>-<build>-z15.pmtiles` | South Goa 4,825,884 bytes, Tirthan Valley 2,291,956 bytes (build 20261217, z0–z15) |
| Contract-shaped API responses | `data/api/` | `RegionPage`, `MapRegionDetail`, `PackageManifest` (contract 0.2.0) |

Data licence: map data © OpenStreetMap contributors, ODbL 1.0; tiles are a Protomaps "Produced Work". Attribution "Protomaps © OpenStreetMap contributors" must stay visible wherever the tiles are shown (RovaMap does this). Details and sources: `docs/android/research/MAPS_DATA_EVALUATION.md`.

## Run it

Windows PowerShell 5.1, from `android/devtools/maps`:

```powershell
./setup.ps1                  # tools, fonts, sprite, dev style (idempotent)
./extract.ps1 -Build 20261217 # one remote extract of the dev area (HTTP range requests), then local per-region extracts
./boundaries.ps1             # real OSM boundaries for regions that name one (currently none: bounds only)
./manifest.ps1               # contract 0.2.0 responses with real sizes and SHA-256
./serve.ps1                  # http://127.0.0.1:8090, emulator: http://10.0.2.2:8090
```

`serve.ps1` uses `serve_range.py` when Python 3 is installed and a PowerShell fallback otherwise. It binds to 127.0.0.1 only and only reads `data/`.

| Route | Content |
|---|---|
| `GET /style/rova-dev.json` | Online dev style (`pmtiles://http://10.0.2.2:8090/tiles/rova-dev-combined.pmtiles`, glyphs and sprite on the same server) |
| `GET /api/v1/maps/regions` | `RegionPage` |
| `GET /api/v1/maps/regions/{id}` | `MapRegionDetail` (`boundary_quality: bbox_only`, `boundary: null`) |
| `GET /api/v1/maps/regions/{id}/manifest` | `PackageManifest`; every request gets fresh `url_expires_at` |
| `GET /api/v1/maps/files/{token}?expires=…` | Package file with `Range`; 403 after expiry |

Test switches: `./serve.ps1 -UrlTtlSeconds 60` (download URLs expire after a minute, to exercise the manifest refresh), `-ThrottleKbps 200` (slow transfers for pause, resume and cancel).

Verified on 2026-12-17 against `serve_range.py`: manifest 200 with `size_bytes` 4825884, `Range: bytes=100-199` → 206 `Content-Range: bytes 100-199/4825884`, expired URL → 403, style 200, glyph range 200, PMTiles magic bytes, unknown region manifest → 404.

## Use it from the app

The app never falls back to this server by itself (ADR-A306). Configure it explicitly in `android/config.local.properties`:

| Mode | Setting | Effect |
|---|---|---|
| LIVE debug | `rova.maps.styleUrl=http://10.0.2.2:8090/style/rova-dev.json` | Online map from the dev server. Without it LIVE shows "Map not configured". |
| DEMO | `rova.demo.mapServerUrl=http://10.0.2.2:8090` | Lane Demo's backend points demo manifests at this server, so package downloads cross the network |

Cleartext HTTP to `10.0.2.2` must be allowed by the debug network security config (app module, Lane A). Offline packages downloaded from this server go through exactly the same downloader, SHA-256 check, atomic install and offline rendering as in production.

## Scripts

| Script | Writes | Network |
|---|---|---|
| `setup.ps1` | `tools/`, `data/fonts`, `data/sprites`, `data/app-assets`, `data/style`, `data/LICENSES` | GitHub release + one ZIP of `protomaps/basemaps-assets` (first run only) |
| `extract.ps1` | `data/tiles`, `data/build-info.json` | `build-metadata.protomaps.dev` and one ranged extract from `build.protomaps.com` (4 threads), skipped when present |
| `boundaries.ps1` | `data/boundaries` only | One Overpass query per region with a boundary, cached; none today |
| `manifest.ps1` | `data/api`, `data/packages` | None |
| `serve.ps1` / `serve_range.py` | Nothing | Serves 127.0.0.1 |
