# Phase 1 map configuration

The destination screens reuse the native MapLibre host. No tile vendor was enabled for production. Private builds read MAPTILER_API_KEY and optionally MAPTILER_STYLE_URL from the build environment first and android/local.properties second. The latter file is ignored by Git. The style defaults to the following template.

```properties
MAPTILER_STYLE_URL=https://api.maptiler.com/maps/hybrid/style.json?key=YOUR_API_KEY
```

Set MAPTILER_API_KEY separately on the build machine, then rebuild :app:assembleDemoDebug. Keep the literal YOUR_API_KEY placeholder in the template. Do not put a real key in a URL in source control. Use a dedicated, restricted development key and monitor usage. BuildConfig values are recoverable from a compiled APK. Never distribute a keyed private APK. The existing maps HTTP client suppresses request URL logging. No backend API tokens are passed to the tile provider.

## Coverage

The private environment previously forced the style to null. Without an installed package covering the destination, the renderer substituted an empty style and drew geographic features over a solid background. These two screens opt out of that fallback. The full map prefers the configured style. The preview prefers an installed regional package. Regional downloads, their validation and local credits are independent of MapTiler. A failed online style can fall back to an installed package. The app does not download satellite tiles in bulk or turn them into offline packages.

## Operating cost

[MapTiler pricing](https://www.maptiler.com/cloud/pricing/) lists 100,000 API requests a month on Free and 500,000 on Flex at USD 30 a month, then USD 0.15 per additional 1,000 requests. At 600,000 metered requests a month the Flex estimate is USD 45 before taxes. Free is for eligible testing and development under the [cloud terms](https://www.maptiler.com/cloud/terms/). No subscription was purchased.

[MapTiler request accounting](https://docs.maptiler.com/guides/account/sessions-vs-requests/) applies to third-party renderers. A screen opening can fetch several tiles and zooming or panning can fetch more. A rendered 512-pixel raster tile counts as four requests. Actual costs depend on the mix of sources, cache hits and movement. Check the account dashboard before wider testing. Keep [required text and logo attribution](https://docs.maptiler.com/guides/map-design/attribution/add-attribution/) visible. Reassess current terms, traffic, credentials, caching rights and branding before production use.

