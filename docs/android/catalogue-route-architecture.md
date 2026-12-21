# Rewards and Route Preview decisions

The attached final Rewards Catalogue replaces earlier catalogue references. Route Preview Design 01 is final. Offline Map Viewer Design 02 remains approved.

## Map audit

Keep MapLibre Native Android 13.8.0, the installed Protomaps vector PMTiles packages, verified downloads and local point search. The existing online satellite hybrid remains separate. Raster imagery cannot be recolored by feature. Resolve theme paints on local vector styles without changing their sources, provider attribution, fonts or sprites. MapTiler would add a second provider and require separate usage and redistribution review. No provider switch is planned.

There is no road graph, turn guidance service or elevation raster in the installed regions. A small directed graph is an optional additional regional resource. It carries real street nodes, mode access and lengths. Route Preview computes paths locally and passes geometry to the existing native host. Show unavailable when data is missing. Guidance is limited to following a selected route on the GPS map. There is no voice or turn instruction engine. MapLibre's current terrain limitation and existing Plus check remain unchanged.

## Rewards audit

Keep the existing authenticated creators ledger, server-side footprint and referral rules, and billing entitlement evaluation. Add a catalogue, reservation and fulfilment API below creators. A negative ledger adjustment reserves the price, and a unique reversal returns it on failure. The reservation is already deducted from available points. Physical delivery and hotel bookings need explicit inventory and an authorized operator. Persist no photos without explicit confirmation. Preserve the existing rewards ledger endpoint.

Two migrations share revision 0004. Keep location authorization as 0004, give stickers its own successor and make the upgrade detect a database previously stamped by the sticker branch. Test fresh migrations on a dedicated database.

## Reference comparison

See the [screen captures](ui-verification/catalogue-route/) and [approved mapping](../../ROVA_UI/FINAL_CATALOGUE_ROUTE.md). These are emulator screenshots without the mockup phone frame. The Mountain catalogue preserves the footprint balance, earning rule, rising landscape, product order and four photo rows. Beach uses palms, waves and warmer accents. The illustrations are drawn in Compose and the four product images are individually generated illustrative assets. Confirm actual merchandise before treating them as product photography. The app retains the installed ROVA brand lockup. The hotel title wraps on narrow displays. A history control leads to the account ledger.

The catalogue capture reads a response exported from the isolated API test account. It shows 0 spendable points instead of the reference's example 240. The three manual rewards show unavailable until enabled by an operator. See [fulfilment controls](../backend/REWARD_FULFILMENT.md). The catalogue capture does not verify a live Android checkout.

The route keeps two fields with a swap action, synchronized travel modes, native map controls, a curved illustration and a bottom action. Street names, distance and time follow the selected points. The Manali preview uses Post Office Manali and Cottage Cold Corner. The route changes from about 3.8 km by car to 2.4 km on foot. Goa uses Margao and Mumbai uses Churchgate. These are local extracts, with fewer illustrated terrain details and labels than the design. The beach route uses a warm accent. The marker sizes and artwork differ from the reference. In the zoomed views endpoints can leave the viewport.

## Test results

The demo debug APK and instrumentation APK assembled successfully. Android ran 224 unit tests with no failures or skips across maps (80), data (61), network (48), session (25), offline maps (7) and footprints (3). The network suite checked the 0.4.0 API including the separate location authorization endpoint and enumerated sticker IDs. A legacy contribution grant cannot replace the current disclosure.

An isolated PostgreSQL database passed 34 tests covering the reward catalogue, billing and creators, maps and engagement. These include competing purchases, replay, price tampering, reservation reversal and Plus extension. The generated OpenAPI contract matched the pinned digest.

## Verification method

CatalogueRouteCaptureTest runs on an API 36 emulator in airplane mode. It uses local PMTiles, a Room entry per QA region and a street graph. Each case requires a non-null route in both modes, then zooms the map. It also exercises a swap, an unreachable destination and missing graph data. The harness mounts Compose screens directly and does not test every navigation entry point, GPS permission path or purchase. To repeat, stage catalogue.json and a directory per city containing tiles.pmtiles and routes.tsv under the demo app's files/design-qa directory. Manali also takes relief.geojson. Use the captureCatalogueRoutes instrumentation argument with value yes. The optional region argument selects one city. No sample accounts or QA maps ship in the APK.

Host GPU rendering with Vulkan enabled was used for the full run. Earlier emulator graphics crashes and a cold start ANR make physical-device checks, renderer teardown, memory and sustained frame-rate measurements outstanding.

## Sources and operating costs

* [Protomaps extracts](https://docs.protomaps.com/basemaps/downloads) provide local vector basemaps through zoom 15. Manali and Mumbai use the December 21 build and Goa the December 17 South Goa extract. Source coverage and glyphs determine which labels can render. The app preserves attribution and the existing satellite provider.
* [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) supply the road geometry under ODbL. Build routes.tsv with android/devtools/maps/build_routes.py from an authorized regional XML extract. QA used small areas from the OSM API. For distribution, use authorized extracts and comply with attribution and database sharing obligations.
* Manali relief uses [Terrain Tiles](https://registry.opendata.aws/terrain-tiles/) in Terrarium format at zoom 12. See the [Tilezen attribution requirements](https://github.com/tilezen/joerd/blob/master/docs/attribution.md) before publishing any region. Use build_relief.py in the same directory. Include applicable credits in the region manifest. Other QA cities use the base vector layers. A flat device map with contours does not provide 3D terrain.
* Measured test graphs occupy 216,341 bytes in Goa, 215,647 in Manali and 131,093 in Mumbai. The Manali and Mumbai vector extracts occupy 1,495,553 and 2,660,739 bytes respectively. Regional production files will vary considerably. The optional components use manifest checksums and download accounting. Existing packages without a graph require republishing before directions become available.
* No new per-route API fee applies to local calculation. For budgeting, 1,000 full downloads at 25 MB each transfer 25 GB. At an illustrative USD 0.09 per GB that costs USD 2.25. Storing 100 such regions at USD 0.02 per GB-month adds USD 0.05 per month. These assumptions exclude requests, generation compute, backups, updates, online maps and licensing. Use the deployment provider's actual rates.

Routing uses a directed street graph, basic mode restrictions and estimated speeds. It cannot guarantee closures, complete turn restrictions, accessibility or safe passage. Navigation follows GPS on the selected path without spoken maneuvers, traffic or automatic rerouting. No external commerce, shipping, printing or hotel integrations were verified. Deployment and the location disclosure version remain operator responsibilities.
