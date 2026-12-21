# Approved Android designs

| Surface | Final reference supplied on 21 December 2026 | Android implementation |
| --- | --- | --- |
| Rewards | Rewards Catalogue, approved four-row composition | Profile → Rewards, RewardCatalogue.kt and RewardViewModel.kt in feature/footprints |
| Route preview | Design 01, finalized | Offline map → select destination → Directions, RoutePreview.kt in feature/offlinemaps |
| Offline map | Design 02, retained | OfflineViewer.kt and the shared OfflineMapSurface |

Use the [render comparison and verification notes](../docs/android/catalogue-route-architecture.md) and [captured Android screens](../docs/android/ui-verification/catalogue-route/). The references define layout and hierarchy. The signed-in account, reward availability and local street geometry supply the values.

AtlasArtwork.kt in core/ui draws the paper, mountain, hill, forest and coastal elements. Product photographs are separate illustration assets in feature/footprints/src/main/res/drawable-nodpi. The installed brand components draw the logos. Alpine and Coastal paints live in core/maps/src/main/assets/rova-map. The map renderer uses geographic vector data.
