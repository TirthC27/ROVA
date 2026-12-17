# 3D terrain renderer for ROVA Plus (Task 25 research)

Owner: Kiro Local, Lane D. Date: 2026-12-17. Status: research only. Task 25 is **not implemented**.

## Question

Does MapLibre Native Android 13.8.0 (the version pinned in `android/gradle/libs.versions.toml`) render 3D terrain from a `raster-dem` source? If not, what should ROVA use for the Plus "advanced 3D terrain" view?

## Verdict: MapLibre Native Android 13.8.0 has no 3D terrain

Evidence from three independent checks:

1. **Style specification support table.** For the root `terrain` property ("source", "exaggeration") the MapLibre Style Spec lists MapLibre GL JS 2.2.0 and marks MapLibre Native Android and iOS as "❌ (#252)" [S1].
2. **Issue #252 "Terrain3D"** in maplibre/maplibre-native is open (created 2022-03-10, last updated 2026-11-20, label `js-parity`) [S2].
3. **Release notes.** The Android changelog entries for 13.8.0 and 13.8.1 add `fill-rounded-corner-distance`, public `LocationIndicatorLayer`, render-error messages, hillshade/color-relief performance work and Vulkan fixes; no terrain [S3]. Earlier entries mention `raster-dem` only for hillshade and color-relief.
4. **Compile-level check of the AAR** (`org.maplibre.gl:android-sdk:13.8.0` from the Gradle cache, inspected with `javap` and a string scan of `jni/x86_64/libmaplibre.so`, 2026-12-17):
   - `classes.jar`: no class or member mentions `terrain` (0 of all classes). `org.maplibre.android.maps.Style` has `getLight()` but no terrain setter; `MapLibreMap` has no terrain API. Present: `RasterDemSource`, `HillshadeLayer`, `ColorReliefLayer`, `Light`.
   - `libmaplibre.so`: the only `terrain` string is a shader comment in the color-relief code ("Elevation stops are plain float values, not terrain-RGB encoded"). There is no `terrain` style-property parser.

What 13.8.0 *does* support and ROVA can use now: `raster-dem` sources (Terrarium or Mapbox encoding, defined in style JSON [S4]), `hillshade` and `color-relief` layers (2D shaded relief), a pitched camera over a flat map, and `fill-extrusion` buildings.

## PMTiles support (verified at the same time)

- MapLibre Android supports PMTiles since 11.7.0/11.8.0 ("Add PMTiles support (#2882)" in 11.8.0 [S3]). The official example documents `pmtiles://https://…` ("stream tiles from a remote file") and `pmtiles://file://…` ("read a file from device storage"), and says the prefix works "with any tile source type (e.g. vector, raster, raster-dem…)"; URLs inside `pmtiles://` must be fully specified [S5]. 13.7.1 adds `pmtiles://asset://…` with ranged asset reads [S3].
- AAR check: `libmaplibre.so` contains `PMTilesFileSource` and `pmtiles://`; `org.maplibre.android.module.http.HttpRequestImpl` sends a `Range` header (constant pool: `Range`, `If-None-Match`, `If-Modified-Since`). Remote PMTiles therefore go through MapLibre's OkHttp client as HTTP range requests.
- `org.maplibre.android.module.http.HttpRequestUtil.setOkHttpClient(okhttp3.Call.Factory)` exists in 13.8.0 (javap). ROVA uses it to route all MapLibre HTTP through the maps OkHttpClient with the environment interceptors (ADR-A304).

## Options for real 3D terrain

| Option | Licence / cost | Offline with ROVA packages | Fit | Effort | Risk |
|---|---|---|---|---|---|
| **A. MapLibre GL JS in a WebView, local assets** | BSD-3-Clause [S6]; no account, no fees | Yes: bundle `maplibre-gl.js` and `pmtiles` JS in the APK, serve them and the installed terrain/basemap PMTiles through `WebViewAssetLoader` path handlers [S7] with Range support | Same style spec and same Protomaps style as the native map; terrain + sky + hillshade are documented [S8] | Medium: a `TerrainView` composable, a JS bridge for camera/selection, a Range-capable path handler | WebView memory on low-end devices; two renderers to keep in sync |
| B. CesiumJS in a WebView | Apache-2.0 [S9] | Possible with self-hosted terrain, but CesiumJS's native formats (quantized-mesh, 3D Tiles) differ from the contract's raster-dem PMTiles | Globe-oriented; would need a separate style for the basemap | High | Large bundle; ROVA style not reusable |
| C. Mapbox Maps SDK v11 | Proprietary: "licensed under the Mapbox TOS for use only with the relevant Mapbox product(s)", needs an active Mapbox account; the SDK "sends limited de-identified location and usage data" [S10] | Offline only through Mapbox's own offline system and data | Terrain supported since Android SDK 10.0.0 [S11] | Medium | **Needs owner approval** (paid, proprietary, telemetry, vendor data instead of ROVA packages) |
| D. ArcGIS Maps SDK for Kotlin | Proprietary; production use requires a licence level (Lite/Basic/Standard/Advanced); unlicensed apps are watermarked "Licensed For Developer Use Only" [S12] | Via Esri formats and services | 3D scene view supported | High | **Needs owner approval** (paid, proprietary) |
| E. Custom OpenGL ES terrain renderer | Own code | Yes, reads Terrarium tiles from the PMTiles package | Full control | Very high (tiling, LOD, labels, picking, attribution) | High; not justified for one Plus view |
| F. Interim: native hillshade + color-relief at pitch | Included in MapLibre Native (already a dependency) | Yes, the same `raster-dem` PMTiles package | 2.5D shaded relief, not true 3D | Low | Must not be marketed as "3D terrain" |

## Recommendation

**Option A** (MapLibre GL JS in a WebView with local assets) for Task 25, behind the existing Plus gate, with **Option F** as the fallback on devices where the WebView path fails or for users who switch off 3D.

Reasons: it is the only option that is open source, needs no account or owner-paid licence, reads the contract's `terrain_3d` PMTiles package offline, and reuses ROVA's style for the Protomaps schema. Mapbox and ArcGIS need owner approval because they are paid, proprietary and bring their own data; they are not recommended.

Implementation notes for Task 25 (not done):
- `feature/terrain` hosts the WebView; `core/maps` provides a `WebViewAssetLoader.PathHandler` that serves `files/offline_maps/<region>/<version>/` with HTTP Range (pmtiles JS reads byte ranges).
- No remote JavaScript: GL JS and the pmtiles library are bundled assets with pinned versions and licences in the licences screen.
- The DEM attribution (for example the Copernicus notice, see MAPS_DATA_EVALUATION.md) must be visible in the terrain view.
- The Plus offline proof (ADR-B009) decides whether a downloaded terrain package may be shown offline.
- Re-check MapLibre Native issue #252 before starting; if native terrain ships, prefer it and drop the WebView.

## Sources

- [S1] MapLibre Style Spec, "Terrain" (SDK support table), https://maplibre.org/maplibre-style-spec/terrain/
- [S2] maplibre/maplibre-native issue #252 "Terrain3D", https://github.com/maplibre/maplibre-native/issues/252 (state read via https://api.github.com/repos/maplibre/maplibre-native/issues/252)
- [S3] MapLibre Native Android changelog, https://raw.githubusercontent.com/maplibre/maplibre-native/main/platform/android/CHANGELOG.md
- [S4] MapLibre Android example "PMTiles" (raster-dem encoding must be set in style JSON), https://maplibre.org/maplibre-native/android/examples/data/PMTiles/
- [S5] Same page: `pmtiles://https://`, `pmtiles://file://`, `pmtiles://asset://`
- [S6] MapLibre GL JS licence (BSD-3-Clause), https://raw.githubusercontent.com/maplibre/maplibre-gl-js/main/LICENSE.txt
- [S7] Android Developers, "Load in-app content" (`WebViewAssetLoader`), https://developer.android.com/develop/ui/views/layout/webapps/load-local-content
- [S8] MapLibre GL JS example "3D Terrain", https://maplibre.org/maplibre-gl-js/docs/examples/3d-terrain/
- [S9] CesiumJS licence (Apache-2.0), https://raw.githubusercontent.com/CesiumGS/cesium/main/LICENSE.md
- [S10] Mapbox Maps SDK for Android licence, https://raw.githubusercontent.com/mapbox/mapbox-maps-android/main/LICENSE.md
- [S11] Mapbox Style Spec, "Terrain" (Android SDK ≥ 10.0.0), https://docs.mapbox.com/style-spec/reference/terrain/
- [S12] Esri, "License and deployment | ArcGIS Maps SDK for Kotlin", https://developers.arcgis.com/kotlin/license-and-deployment/
