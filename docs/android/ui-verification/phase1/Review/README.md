# ROVA private Android review · Phase 1

The attached Crowd Map and Destination Details boards in ROVA_UI/Updations required UI are the comparison sources. All eight Screens PNGs are actual emulator captures from the private build series, at 300 dpi. The four comparison sheets retain phone frames and aspect ratios. The final input-handling changes concern hit testing and preview links. No pixel identity is claimed.

| Viewport | Crowd Map | Destination Details |
| --- | --- | --- |
| 720 × 1570 | [Both themes](Comparisons/Map-1570.jpg) | [Both themes](Comparisons/Details-1570.jpg) |
| 720 × 1280 | [Both themes](Comparisons/Map-1280.jpg) | [Both themes](Comparisons/Details-1280.jpg) |

## Implementation

- App build configuration and AppConfigModule resolve a private MapTiler Hybrid style. The live variant keeps its own setting. [Setup, attribution and costs](PROVIDER.md).
- MapDiscoveryScreen retains the existing destination repository, marker and navigation contracts. The pager synchronizes with selection. A foreground refresh uses batches of up to 100 crowd estimates at five-minute intervals. No regional density is inferred.
- DestinationScreen and DestinationVisuals use native Compose shapes, a photo pager, compact credits, editorial information, a segmented meter, fixed-size related cards and a theme-based missing-image treatment. DestinationViewModel shares the installed package lookup. The feature now depends directly on the existing brand module.
- MapLayerData, MapLibreMapHost and RovaMap provide opt-in point halos, labels, attribution insets, hit handling and style failure callbacks. The renderer keeps the existing texture-backed MapLibre implementation and regional package system. The preview uses a second small map and prefers local tiles. It is not a static image cache.
- RovaMapLayoutTest covers renderer reuse, failure and recovery. Destination strings and the official MapTiler attribution vector are included. No backend, Quiet Nearby, Offline Maps feature, payment, access rule or unrelated screen implementation was changed in this phase.

## Checks

| Check | Result |
| --- | --- |
| Map and details at both requested sizes | Inspected full-screen captures in Beach and Mountain. Compact spacing was corrected after the crowd indicators initially fell below the viewport. |
| Geography | Coast, roads, place labels, credits and the selected coordinate rendered from downloaded OpenStreetMap and Protomaps data. The preview and full map use the same selected point. |
| Marker and swipe | Panned with markers anchored, changed selection and swiped the carousel. The card and camera followed the selected destination. |
| Return navigation | Opened the map from Palolem Beach and opened a different destination from the card. Back returned to the map. |
| Destination actions | Bookmark changed to filled and back to unfilled. Crowd Insights opened. Leave a footprint opened without submission. Patnem Beach opened from the related row. Navigate launched Google Maps. No route was started. |
| Incomplete data | Firefly beach preserves the related image area. Honeymoon Beach showed a themed hero fallback. Agonda rock sunset view showed Unknown. |
| Failure pathways | Automated tests cover style failure, missing style and switching to available offline coverage. No authenticated service outage was induced. |
| Scope | Explore, profile and settings were used to navigate and switch themes. No full regression or pixel comparison of unrelated screens was performed. |

## Open differences and verification limits

1. The build machine did not have a configured MapTiler key. Satellite imagery, online attribution appearance, provider billing, real network outage and online recovery remain unverified. The online tile error handler tolerates occasional missing tiles. Partial package coverage can still leave a grey offshore area. Panning beyond downloaded coverage cannot create new geography.
2. The real backend reports High, Estimated for Palolem Beach in these captures. It supplies the region, factual description, related order and photos. These differ from the artwork. The missing Firefly beach photo is intentionally represented by a themed fallback.
3. Point markers have local translucent halos. Map font, collision handling, camera extent, label backgrounds and the density pattern differ from the satellite concept. Unknown levels add a fourth legend entry. No unsupported continuous heatmap is drawn.
4. The canonical brand, back action, provider attribution and photo information button take space in the composition. The simplified top corners follow the requested modification. Exact type metrics, contours, artwork crops, system insets and compact aspect ratios differ from the references.
5. The installed preview and regular screens were checked at default font scale. Very long names, larger system text and additional details may require scrolling. Two-finger pinch, the timed refresh interval, production entitlements and live data were not independently exercised.


## Final build

The private APK was installed on emulator-5554. Its SHA-256 matches the delivered file.

    89BFA2DA8CDD681985F0B5F9251EBFCB7448567E7F1E25278F6E28727A9C94E3

Gradle :app:assembleDemoDebug, :feature:destination:testDebugUnitTest and :core:maps:testDebugUnitTest succeeded. The XML reports total 7 destination tests and 77 map tests, with no failures or skips. The final build was used to recheck the mini-map link and the 720 × 1570 Mountain pair. At the same touch coordinates that had previously selected a neighbouring destination, the final APK correctly selected Agonda rock sunset view. The Checks directory includes this result and additional captures from intermediate builds.
