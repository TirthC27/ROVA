# ROVA — Approved Offline Maps UI references

Flow: empty library → search destination → select area → download progress → downloaded library.

Use the original PNGs as visual references, not app assets or static UI screenshots. Keep navigation consistent with Explore, Quiet Nearby and Group. Default to standard 2D; advanced 3D is Plus. Search must not assume a location or request GPS by default. Use real map tiles, geographical boundaries, provider attribution and calculated storage values. Example map artwork, distances, storage and download progress in mockups are illustrative. Remove the example search distance unless actual user location is available and permitted. Animate responsive organic map clipping without remounting the map.

## Offline Map Viewer

Design 02 (middle) from the final Offline Map Viewer brief is the approved reference for OfflineViewerRoute. It supersedes all earlier viewer designs, including Designs 01 and 03. Use the same geometry for Mountain and Beach. The viewer uses OfflineViewer.kt with RovaMap, the brand lockup and the compact Plus dialog. See [verification and limitations](../../docs/android/offline-viewer-verification.md).
