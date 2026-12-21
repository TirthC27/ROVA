# Quiet Nearby private review

The approved reference is [Quiet Nearby at Cola Beach](../../../ROVA_UI/main_screen/Quiet%20Nearby%20at%20Cola%20Beach-3.png). Its display runs from x 199 to 825 and y 85 to 1450. Measurements exclude the surrounding handset. The comparison crops only the mockup and scales the display to the emulator width. The emulator capture includes Android system bars.

| Element | Approved pixels | Target at 720 px wide |
| --- | --- | --- |
| Display | 626 × 1365 | 720 × 1570 |
| Header avatar | 68 × 68 | 78 × 78 |
| Title visible height | 52 | 60 |
| Search | Owner revision in former subtitle space | 672 × 70 |
| Hero including frame | 584 × 318 | 672 × 366 |
| Top left radius | 42 | 48 |
| Top dip below highest edge | 63 | 72 |
| Bottom right recess | 29 | 33 |
| Name visible height | 28 | 32 |
| Bookmark | 60 × 60 | 69 × 69 |
| Crowd panel | 177 × 100 | 204 × 115 |
| Pagination diameter and pitch | 13 and 31 | 15 and 36 |
| Action row | 84 | 97 |
| Directions diameter | 77 | 89 |
| Alternative | 564 × 150 | 649 × 173 |
| Alternative photo | 141 × 122 | 162 × 140 |
| Divider and map | 106 | 122 |
| Favourites heading row | 74 | 85 |
| Favourite card | 188 × 187 | 216 × 215 |
| Favourites gap | 10 | 12 |
| Bottom navigation | 584 × 116 | 672 × 133 |

The width determines the maximum hero size. On short displays, vertical dimensions contract together. The pager and favourites row scroll horizontally. The top-level navigation remains shared. The owner revisions retain the canonical centered wordmark, avatar, search and Crowd Insights action. They remove the bell, subtitle and environment labels. Only a verified lower level receives the Quieter Alternative label. A low crowd alone cannot justify that claim.

The design's photography, region, distances and crowd labels vary with the selected destination. The comparison still differs in the background illustration, typeface, button treatments, status and navigation bars, and decorative lines. No pixel-match certification is implied.

The private build uses the existing local demo endpoint. [Photo credits](../../../android/app/src/demo/assets/nearby/CREDITS.txt) cover the two additional Commons thumbnails. No live data or API contract was changed.


## Emulator checks

- The 720 × 1570 captures show [Cola Beach](low.png), [Butterfly Beach](high.png) and [Agonda Beach](moderate.png). Swiping selected Butterfly and tapping the third dot selected Agonda. All three showed photographs, a distance and an alternative. The low page shows another low destination without a comparative claim.
- [The end of the favourites row](last.png) shows the remaining destinations. [Crowd Insights](crowd.png) followed Agonda. [Search](search.png) opened the area picker. The [compact viewport](compact.png) retained all sections at 720 × 1280.
- The [Google Maps handoff](handoff.png) was captured before the final low-crowd fallback change. Maps requested first-run setup. No external account was connected or route started.
- All 20 feature unit tests passed. Installed APK SHA-256 is c8cb758b7a5c556b359677972944df70677097cb7298718f9dbdcc9360791ec5.
