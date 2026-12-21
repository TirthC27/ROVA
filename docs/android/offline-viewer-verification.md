# Offline Map Viewer verification

Design 02 (middle) is the final approved reference. The implementation is partially verified. The source for the comparison was the image supplied in the brief. The APK contains no reference artwork.

## Results

The demo debug APK was installed over the existing app on an Android API 36 emulator at 300 dpi. Android airplane mode was enabled before starting the app and remained on through the viewer checks. The library already held Goa and South Goa. The search captures use Goa. The other captures use South Goa, with a GPS fix supplied to Android through the emulator. The viewer uses the device location provider. A physical satellite fix was not tested.

| Check | Result |
| --- | --- |
| Automated verification | 79 core maps and 7 offline feature unit tests passed, none skipped. Includes the local South Goa archive and truncated archive tests. Both debug and instrumentation APKs built. |
| Offline open and interactions | Opened both packages after restart. Roads, water, geographic labels, buildings, POIs and attribution rendered. Pan and zoom changed the camera. Two-finger rotation and compass reset still need a device check. |
| Search and selection | Local search for Margao showed town and POI results. A nonsense suffix returned the no-match message. Selecting Margao and Margao Market centered the camera and showed the selected marker. Tapping the handle cleared the destination. |
| GPS | Exercised the permission prompt, one-time grant, centering and calculated straight-line distance. The figure is independent of route availability. |
| Directions | Observed the offline routing unavailable message. No route graph, supported local engine or route preview entry point was found. No route or ETA was produced. |
| 3D | The installed Plus account reached the unsupported renderer message. MapLibre Native Android 13.8.0 in this project has no DEM terrain implementation. See [renderer investigation](research/TERRAIN_RENDERER.md). No 3D render is claimed. |
| Failures | Missing downloads and style errors use existing recovery screens. The package manager retains its free-space checks. No destructive corruption or disk-fill tests were performed on the emulator. |

One navigation attempt after resizing the emulator and leaving search caused Android to report an unresponsive app. The main thread was waiting in MapLibre MapRenderer::reset during MapLibreMapHost.onDestroy. Two TextureView renderer threads were busy. After restarting, repeating the resize, search, return to library and profile transition succeeded. The trigger and a reliable SDK fix remain unconfirmed.

## Comparison with Design 02

The viewer covers the screen behind a two-row floating panel. The back control, brand separator, status and search stay above the map at both heights. The right-hand controls use 48 dp targets. During text entry they hide to keep the results clear, and attribution moves above the keyboard. The curved, patterned sheet keeps attribution above the sheet and the action above the gesture inset. An initial comparison prompted changes to the ivory surface, logo size, zoom capsule width, marker color and sheet curve.

Differences remain. The app uses its approved R symbol and custom wordmark. The device dot follows the active palette. The downloaded Protomaps light style supplies the same geography in both themes. The Goa package does not reproduce the relief or contours of the Manali illustration. At wide zoom levels the edges of the downloaded coverage can expose empty tiles. Screen comparison was visual.

Local search builds an in-memory index of point features from the maximum zoom level of a PMTiles v3 vector archive with uncompressed or gzip data. Searchable fields depend on the downloaded layers. It cannot reconstruct addresses absent from the tiles or find polygon-only features. Very large regions and other tile schemas require further testing.

## Captures

| Theme | Viewport | 2D | Results | No destination | Plus tap |
| --- | --- | --- | --- | --- | --- |
| Mountain | 720 × 1570 | [selected](ui-verification/offline-viewer/Mountain-1570-selected.png) | [search](ui-verification/offline-viewer/Mountain-1570-search.png) | [collapsed](ui-verification/offline-viewer/Mountain-1570-collapsed.png) | [3d-unavailable](ui-verification/offline-viewer/Mountain-1570-3d-unavailable.png) |
| Mountain | 720 × 1280 | [selected](ui-verification/offline-viewer/Mountain-1280-selected.png) | [search](ui-verification/offline-viewer/Mountain-1280-search.png) | [collapsed](ui-verification/offline-viewer/Mountain-1280-collapsed.png) | [3d-unavailable](ui-verification/offline-viewer/Mountain-1280-3d-unavailable.png) |
| Beach | 720 × 1570 | [selected](ui-verification/offline-viewer/Beach-1570-selected.png) | [search](ui-verification/offline-viewer/Beach-1570-search.png) | [collapsed](ui-verification/offline-viewer/Beach-1570-collapsed.png) | [3d-unavailable](ui-verification/offline-viewer/Beach-1570-3d-unavailable.png) |
| Beach | 720 × 1280 | [selected](ui-verification/offline-viewer/Beach-1280-selected.png) | [search](ui-verification/offline-viewer/Beach-1280-search.png) | [collapsed](ui-verification/offline-viewer/Beach-1280-collapsed.png) | [3d-unavailable](ui-verification/offline-viewer/Beach-1280-3d-unavailable.png) |

The free-user popup uses the existing PlusUpgradeRoute for TERRAIN_3D. The opt-in Android test opens that destination directly over the map to inspect the dialog at [720 × 1570](ui-verification/offline-viewer/Plus-1570.png) and [720 × 1280](ui-verification/offline-viewer/Plus-1280.png). It does not validate a free account or modify an entitlement.

## Files touched

- App shell and instrumentation in `android/app` — `RovaAppShell.kt`, `OfflineViewerDialogCaptureTest.kt`
- Map integration in `android/core/maps` — `MapControls.kt`, `MapLibreMapHost.kt`, `RovaMap.kt`, `LocalPlaces.kt`, `LocalPlacesTest.kt`
- Viewer in `android/feature/offlinemaps` — `build.gradle.kts`, `OfflineMapsFeatureEntry.kt`, `OfflineMapsScreens.kt`, `OfflineMapsViewModels.kt`, `OfflineViewer.kt`
- Reference and inventory — `ROVA_UI/Offline_Maps/README.md`, `docs/android/SCREEN_INVENTORY.md`, `docs/android/screen-specs/offline-maps.md`, this report and the accompanying captures
