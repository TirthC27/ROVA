# Demo and live modes (Android)

Owner: Kiro Local. Decision record: ADR-A013 and ADR-A014 in `docs/ARCHITECTURE_DECISIONS.md`.

ROVA Android builds in two strictly separated environments.

| | DEMO (default) | LIVE |
|---|---|---|
| Purpose | Owner product testing with coherent, simulated Goa data | Real backend, authentication, payments and notifications |
| Variant | `demoDebug` only. `demoStaging` and `demoRelease` do not exist. | `liveDebug`, `liveStaging`, `liveRelease` |
| Application ID | `com.rova.app.demo.debug` (label "ROVA Demo") | `com.rova.app` (`.debug`, `.staging` suffixes) |
| API | In-app demo backend (`:core:demo`) on the reserved host `https://demo.rova.invalid`. It serves the same contract 0.2.0. | `rova.api.baseUrl.*` from configuration. Not configured means honest unavailable states. |
| Sign-in | Demo test accounts. They use the same `POST /api/v1/auth/google` path with a demo token that only the demo backend accepts. | Google sign-in through Credential Manager only |
| Purchases | Simulated, labelled "Simulated purchase. No payment is taken." Verified through `POST /api/v1/billing/verify` on the demo backend. | Google Play Billing, verified by the backend |
| Crowd data | Simulated by a deterministic engine and labelled as demo data | Backend data only. Never fabricated, with no demo fallback. |
| Location | A simulated Goa location (switchable to device GPS in Settings → Demo) | Device location only |
| Offline maps | Real PMTiles extracts (OSM/Protomaps, ODbL) bundled in the demo APK and served with HTTP Range by the demo backend. Downloader, checksum, install and offline rendering are the real code paths. | Backend manifests and signed download URLs |
| Databases | Separate Android sandbox: app cache, preferences, tokens, offline packages and the seeded `rova-demo-backend.db` | Separate Android sandbox: no demo database exists |
| Visibility | A permanent "DEMO · simulated data" ribbon on every screen | None |

## Launch the complete demo environment

```powershell
cd android
./scripts/demo.ps1 -StartEmulator     # boots Medium_Phone_API_36.0 if needed, builds demoDebug, installs, launches
```

No credentials, backend or network services are needed. To download demo map packages over the network instead of from the bundled extracts, run the dev map server (`android/devtools/maps/README.md`) and set `rova.demo.mapServerUrl=http://10.0.2.2:8090` in `config.local.properties`.

## Reset demo data

```powershell
./scripts/demo-reset.ps1 -Launch      # adb shell pm clear com.rova.app.demo.debug, then relaunch
```

On the next launch, the demo backend reseeds deterministically from the bundled Goa dataset. You can also reset in the app: **Settings → Demo → Reset demo data**. The reset never touches the live app.

## Build the demo APK

```powershell
./scripts/gw.ps1 :app:assembleDemoDebug
# APK: %LOCALAPPDATA%\rova-android-build\<checkout-hash>\app\outputs\apk\demo\debug\app-demo-debug.apk
```

## Switch to the live environment

Live-mode testing is **not authorized yet**. Do not run it until the owner says so. When authorized:

```powershell
./scripts/gw.ps1 :app:assembleLiveDebug      # or :app:installLiveDebug
```

The live app installs side by side with the demo app because the application IDs differ. Data never crosses between them.

## Configure live service credentials

Copy `android/config.template.properties` to `android/config.local.properties` (gitignored). You can also use `-Prova.<key>` or `ROVA_<KEY>` environment variables. Set these values:

| Key | Purpose | Backend counterpart |
|---|---|---|
| `rova.api.baseUrl.debug` / `.staging` / `.release` | Backend base URL (scheme and host; paths are `/api/v1/...`) | Deployment (B-07) |
| `rova.auth.googleWebClientId` | OAuth **web** client ID used as the Credential Manager server client ID | B-01 |
| `rova.billing.channel=play` | Enables Google Play Billing. Products come from `GET /plans`. | B-02 |
| `rova.push.provider=fcm` + `app/google-services.json` | Push delivery | B-04 |
| `rova.maps.styleUrl`, `rova.maps.terrainSourceUrl` | Basemap style and terrain | B-10, B-11 |
| `rova.contact.*` | Not needed. Contacts come from `GET /support/contact`. | B-06 |

Never commit secrets. The APK holds no secrets: OAuth client IDs and product IDs are public identifiers.

## Verify that no demo data leaks into live mode

```powershell
./scripts/verify-no-demo.ps1
```

The script checks that:
1. No `demoStaging` or `demoRelease` variant exists.
2. `:core:demo` is absent from the `liveDebug`, `liveStaging` and `liveRelease` runtime classpaths.
3. Every built live APK contains no `assets/demo/` and no `com.rova.core.demo` classes, and that no R8 mapping lists demo classes.

Structural guarantees:
- The module-graph rule allows `:core:demo` only in `:app` demo-flavour configurations.
- `AppConfigModule` refuses DEMO mode in non-debug builds.
- The demo host uses the reserved `.invalid` TLD, which can never resolve, so demo requests cannot reach real servers.
- Live bindings (Credential Manager, Play Billing, device location) are in `app/src/live`. Demo bindings are only in `:core:demo`.

Last run: 2026-12-17. Result: `PASS`. All three live classpaths and the variant check passed, and `app-live-debug.apk` was scanned.

## Demo dataset coverage

Lane Demo maintains this section. Everything below is simulated demo content, labelled as such in the app (ribbon) and in every contract field that carries provenance. Status values: IMPLEMENTED = built in `:core:demo` and covered by its unit tests (`./scripts/gw.ps1 :core:demo:testDebugUnitTest`). Nothing here is integrated with the app UI yet; that belongs to the feature lanes.

| Area | Seeded content | Status |
|---|---|---|
| Accounts | Free traveller, ROVA Plus monthly subscriber, approved creator with complimentary Plus (fictional people, `.invalid` emails) | IMPLEMENTED |
| Destinations | 30 real Goa places: 26 Wikidata items (P625 coordinates, CC0) and 4 OpenStreetMap objects where no Wikidata item exists; 18 licensed Wikimedia Commons P18 photos | IMPLEMENTED |
| Crowd conditions / Quiet Nearby / heatmap / predictions | Deterministic simulation (popularity × IST hour × weekday × season), labelled `reason = demo_simulation`; Plus forecast `method = demo_simulation_v1` with a demo disclaimer | IMPLEMENTED |
| Local Awareness | 20 Transport / Expenses / Food tips from 12 fictional "(demo)" contributors (ADR-B011 model) | IMPLEMENTED |
| Footprints | 37 anonymous community footprints, plus per-account footprints that are approved, pending review and rejected (not location-verified) | IMPLEMENTED |
| Wishlist | Per account, including a removal tombstone for `since` sync | IMPLEMENTED |
| Notifications | Crowd alert, footprint approval, creator status update and Plus receipt, with allow-listed deep links | IMPLEMENTED |
| Creator progress | Code `ROVA-MEERA`: 46 attributions, 37 verified referrals (10 points each), 3 reversed, 6 pending, 29 active paying subscribers of 2,500 | IMPLEMENTED |
| Plans, simulated purchases, entitlements | Server catalogue (INR 499 / USD 5 monthly, Trip Pass INR 100/day, minimum 3, no maximum), simulated store, `POST /billing/verify`, Ed25519 offline proof | IMPLEMENTED |
| Offline maps | South Goa (4,825,884 bytes) and North Goa (7,341,151 bytes) real PMTiles extracts, Range downloads, online demo style | IMPLEMENTED |
| 3D terrain | No licensed DEM: honest `availability = unavailable` (B-11) | IMPLEMENTED (unavailable by design) |

## Demo backend (`:core:demo`)

`DemoBackendInterceptor` is an OkHttp application interceptor contributed with `@Binds @IntoSet @EnvironmentInterceptors`. It answers every request to `demo.rova.invalid` in-process, never touching the network, and passes every other host through. A router maps each request to one handler per contract tag. Handlers read and write the seeded Room database `rova-demo-backend.db`.

Contract behaviour reproduced from the backend: methods, path and query parameters, request validation (422 `validation_failed` with `field_errors`), status codes, the error envelope `{code, message, request_id, field_errors}`, `X-Request-ID` echo, opaque cursor pagination (`cursor` / `next_cursor`), freshness metadata, `Idempotency-Key` replay (`Idempotent-Replayed: true`, 422 `idempotency_key_reused`, 400 `invalid_idempotency_key`), bearer auth with `unauthorized`, `invalid_token`, `token_expired`, `session_revoked`, `invalid_refresh_token` and `refresh_token_reused`, and 403 `plus_required` on Plus operations. API calls get a deterministic 80–250 ms latency (`DemoBackendConfig`); static assets and map files get none, and tests switch it off.

Not simulated: rate limits other than the Local Awareness daily post limit, Play obfuscated-account binding (a simulated purchase token binds to the first account that verifies it), FCM delivery (`PushProviderKind.DEMO_LOCAL` is for the shell), and crowd contributions changing the simulated levels (accepted observations are stored minimised but do not alter the simulation).

### Endpoint coverage

"Conformance-tested" means `ContractConformanceTest` sent at least one successful request and validated the response body against the operation's response schema (JSON Schema 2020-12, `$ref`s resolved in the contract), plus the error cases listed. The test fails if any app-facing operation lacks a handler or a successful validated request.

| Operation | Handler | Conformance-tested |
|---|---|---|
| `POST /api/v1/auth/google` | `AuthHandler` | yes (200, 401 `invalid_id_token`, 422) |
| `POST /api/v1/auth/refresh` | `AuthHandler` | yes (200, 401 `refresh_token_reused`, `invalid_refresh_token`) |
| `POST /api/v1/auth/logout` | `AuthHandler` | yes (204, then 401 `session_revoked`) |
| `GET /api/v1/me` | `ProfileHandler` | yes (200, 401 `unauthorized` / `invalid_token` / `token_expired` / `session_revoked`) |
| `PATCH /api/v1/me` | `ProfileHandler` | yes (200, 422) |
| `GET /api/v1/me/preferences` | `ProfileHandler` | yes |
| `PATCH /api/v1/me/preferences` | `ProfileHandler` | yes (200, 422) |
| `PUT /api/v1/me/consents/{purpose}` | `ProfileHandler` | yes (200, 422) |
| `GET /api/v1/me/export` | `ProfileHandler` | yes |
| `POST /api/v1/me/delete` | `ProfileHandler` | yes (200, 422) |
| `GET /api/v1/explore` | `ExploreHandler` | yes (no location, lat/lon, place, 404, 422) |
| `GET /api/v1/explore/hidden-gems` | `ExploreHandler` | yes (200 + cursor, 401, 403 `plus_required`, 422) |
| `GET /api/v1/destinations` | `ExploreHandler` | yes (pages, categories, 400 `invalid_cursor`, 422) |
| `GET /api/v1/destinations/{destination_id}` | `ExploreHandler` | yes (200, 404, 422) |
| `GET /api/v1/search` | `ExploreHandler` | yes (200 + cursor, 422) |
| `GET /api/v1/local-awareness` | `LocalAwarenessHandler` | yes (200 + cursor, place, categories, 422) |
| `POST /api/v1/local-awareness` | `LocalAwarenessHandler` | yes (201, idempotent replay, 422 `idempotency_key_reused` / `location_not_verified`) |
| `PUT /api/v1/local-awareness/{report_id}/vote` | `LocalAwarenessHandler` | yes (200, 403 `cannot_vote_own`, 422) |
| `DELETE /api/v1/local-awareness/{report_id}/vote` | `LocalAwarenessHandler` | yes |
| `POST /api/v1/local-awareness/{report_id}/flags` | `LocalAwarenessHandler` | yes (204) |
| `DELETE /api/v1/local-awareness/{report_id}` | `LocalAwarenessHandler` | yes (204, 404 for others' tips) |
| `POST /api/v1/crowds/observations` | `CrowdsHandler` | yes (200, 403 `consent_required`) |
| `GET /api/v1/crowds/conditions` | `CrowdsHandler` | yes (ids, bbox, 422) |
| `GET /api/v1/crowds/heatmap` | `CrowdsHandler` | yes (200, 422) |
| `GET /api/v1/crowds/predictions` | `CrowdsHandler` | yes (predicted, unavailable, 401, 403, 422) |
| `GET /api/v1/quiet-nearby` | `CrowdsHandler` | yes (destination, lat/lon, 422) |
| `GET /api/v1/crowd-alerts` | `CrowdsHandler` | yes |
| `POST /api/v1/crowd-alerts` | `CrowdsHandler` | yes (201, 422) |
| `DELETE /api/v1/crowd-alerts/{alert_id}` | `CrowdsHandler` | yes (204, 404) |
| `GET /api/v1/maps/regions` | `MapsHandler` | yes (list, q + cursor, bbox, 422) |
| `GET /api/v1/maps/regions/{region_id}` | `MapsHandler` | yes (200, 404) |
| `GET /api/v1/maps/regions/{region_id}/manifest` | `MapsHandler` | yes (200, 401) |
| `GET /api/v1/maps/terrain/manifest` | `MapsHandler` | yes (200 unavailable, 403) |
| `GET /api/v1/maps/files/{token}` | `MapsHandler` | yes (binary: 200, 206; 403 `invalid_download_token`; Range, 416 and expiry in `MapPackagesTest`) |
| `GET /api/v1/wishlist` | `WishlistFootprintsHandler` | yes (cursor, `since` with tombstones, 422) |
| `PUT /api/v1/wishlist/{destination_id}` | `WishlistFootprintsHandler` | yes (200, 404) |
| `DELETE /api/v1/wishlist/{destination_id}` | `WishlistFootprintsHandler` | yes (204) |
| `POST /api/v1/footprints` | `WishlistFootprintsHandler` | yes (201, idempotent replay, 422) |
| `GET /api/v1/footprints` | `WishlistFootprintsHandler` | yes |
| `PATCH /api/v1/footprints/{footprint_id}` | `WishlistFootprintsHandler` | yes (200, 404) |
| `DELETE /api/v1/footprints/{footprint_id}` | `WishlistFootprintsHandler` | yes (204) |
| `GET /api/v1/footprints/community` | `WishlistFootprintsHandler` | yes (recent + cursor, nearby, discoveries, destination, 422) |
| `GET /api/v1/footprints/community/summary` | `WishlistFootprintsHandler` | yes (visible and suppressed) |
| `PUT /api/v1/footprints/{footprint_id}/reactions/{kind}` | `WishlistFootprintsHandler` | yes (200, 403 `cannot_react_own`, 422) |
| `DELETE /api/v1/footprints/{footprint_id}/reactions/{kind}` | `WishlistFootprintsHandler` | yes |
| `GET /api/v1/notifications` | `NotificationsHandler` | yes (cursor, `unread_only`) |
| `POST /api/v1/notifications/{notification_id}/read` | `NotificationsHandler` | yes (204, 404) |
| `POST /api/v1/notifications/read-all` | `NotificationsHandler` | yes |
| `GET /api/v1/notifications/preferences` | `NotificationsHandler` | yes |
| `PATCH /api/v1/notifications/preferences` | `NotificationsHandler` | yes (200, 422) |
| `PUT /api/v1/devices/push-token` | `NotificationsHandler` | yes (204, 422) |
| `DELETE /api/v1/devices/push-token` | `NotificationsHandler` | yes |
| `GET /api/v1/support/contact` | `SupportHandler` | yes |
| `POST /api/v1/support` | `SupportHandler` | yes (201, 422) |
| `GET /api/v1/plans` | `BillingHandler` | yes (IN, INTL, 422) |
| `GET /api/v1/entitlements` | `BillingHandler` | yes (free, plus, 401) |
| `GET /api/v1/entitlements/keys` | `BillingHandler` | yes |
| `POST /api/v1/billing/verify` | `BillingHandler` | yes (granted, 409, 422 `unknown_product` / `product_kind_mismatch` / `purchase_not_found` / `trip_pass_duration_invalid`) |
| `GET /api/v1/creators/me` | `CreatorsHandler` | yes (pending, approved) |
| `POST /api/v1/creators/applications` | `CreatorsHandler` | yes (201, 409, 422) |
| `GET /api/v1/creators/applications` | `CreatorsHandler` | yes |
| `POST /api/v1/creators/applications/{application_id}/withdraw` | `CreatorsHandler` | yes (200, 404, 409) |
| `POST /api/v1/creators/referrals` | `CreatorsHandler` | yes (201, 404, 409, 422 `self_referral` / `referral_window_closed` / `already_subscribed`) |
| `GET /api/v1/creators/referrals` | `CreatorsHandler` | yes (cursor, 403 `not_a_creator`) |
| `GET /api/v1/creators/rewards` | `CreatorsHandler` | yes (cursor, creator and non-creator) |

Not implemented by design (not app-facing): `/api/v1/internal/**`, `POST /api/v1/billing/webhooks/{provider}`, `POST /api/v1/ingest/crowd-readings`. Static demo assets (not contract operations) are served by `DemoAssetsHandler` under `/demo-assets/` (map style, PMTiles, glyphs, sprites, attribution, demo creator terms page).

### Demo accounts

Sign-in uses the same `POST /api/v1/auth/google` contract. `DemoAccountDirectory.idTokenFor(id)` returns `demo-id-token:<id>`; only the demo backend accepts it, and no external credentials are needed. `GoogleIdTokenProvider` is bound to return `NotConfigured` in demo builds. Deleting a demo account and signing in again creates a new, empty account (`is_new_user = true`, `setup_required = true`), which exercises onboarding.

| Account id | Name | Tier | Seeded state |
|---|---|---|---|
| `demo-traveller-free` | Asha Naik | Free | Joined 3 days ago (inside the 14-day referral window); wishlist Cola, Butterfly, Dudhsagar plus a Basilica tombstone; footprints at Palolem (approved), Patnem (pending review), Agonda (rejected: not location-verified); crowd alert on Palolem; pending creator application |
| `demo-plus-subscriber` | Rohan Mehta | ROVA Plus monthly (India, simulated purchase 12 days ago) | Wishlist of five places plus a Baga tombstone; three footprints; alerts on Calangute (high) and Agonda (low); Plus receipt notification; an earlier rejected creator application |
| `demo-creator` | Meera Desai | Complimentary Plus (creator grant) | Approved creator 35 days ago, code `ROVA-MEERA`; six footprints (four approved, one pending review, one rejected; five location-verified); 375 points (40 × 10 referral points, 3 reversals of −10, 5 footprint points) |

### Dataset provenance

Coordinates come from Wikidata P625, read with the Wikidata API on 2026-12-17 (CC0). Where no Wikidata item exists, the OpenStreetMap object found with Nominatim is used (ODbL) and recorded. Photos are only the item's Wikidata P18 image; the Wikimedia Commons API (`imageinfo` + `extmetadata`) supplied the 1280 px and 500 px thumbnail URLs, size, licence and author. P18 was checked statement by statement (`wbgetclaims`) for 9 items and read through Wikidata PageImages, which reflects P18, for the rest. An item without a free-licensed P18 file with an author gets no photo. Descriptions are short factual texts written for this dataset; `description_attribution` labels them as demo content.

| Destination | Category | Source | Photo (licence, author) |
|---|---|---|---|
| Palolem Beach | beach | Q2048357 | CC BY-SA 4.0, Satyajit Nayak |
| Patnem Beach | beach | Q124657446 | CC BY 3.0, darkobajic |
| Agonda Beach | beach | Q142642346 | CC BY-SA 4.0, Mahabalaindia |
| Cola Beach | beach | Q107503405 | CC BY-SA 4.0, Timothy A. Gonsalves |
| Butterfly Beach | beach | OSM way/409238682 (no Wikidata item) | none |
| Talpona Beach | beach | OSM way/256543722 (no Wikidata item) | none |
| Galgibaga Beach | beach | Q29467358 | none (no P18) |
| Cabo de Rama Fort | fort | Q5015741 | CC BY-SA 2.0, Klaus Nahr |
| Betul | beach | Q4899041 (village item) | CC BY-SA 3.0, Pranay.rocking |
| Benaulim Beach | beach | Q2564851 (village item; the beach item Q25349782 has no P625) | none (no P18) |
| Colva Beach | beach | Q3440760 (village item) | none (P18 file has no author metadata) |
| Majorda Beach | beach | Q6738390 (village item) | CC BY-SA 3.0, Stacey2591 |
| Betalbatim Beach | beach | Q26793788 | none (no P18) |
| Varca Beach | beach | Q26795348 | CC BY-SA 2.0, Dinesh Valke |
| Calangute Beach | beach | Q861976 (census town item) | CC BY-SA 3.0, Uspn |
| Baga Beach | beach | Q26793786 | CC BY-SA 4.0, Gayatri Priyadarshini |
| Anjuna Beach | beach | Q4765908 (village item) | CC BY 4.0, Vyacheslav Argenberg |
| Vagator Beach | beach | Q3553247 | CC BY 4.0, Vyacheslav Argenberg |
| Morjim Beach | beach | Q6912471 (village item) | CC BY-SA 3.0, Ssr |
| Mandrem Beach | beach | Q25346136 | none (no P18) |
| Arambol Beach | beach | Q26794355 | none (no P18) |
| Querim Beach | beach | Q29467356 | CC BY 4.0, Vyacheslav Argenberg |
| Miramar Beach | beach | Q6872686 | none (no P18) |
| Fontainhas | heritage_site | Q5465121 | CC BY-SA 4.0, iMahesh |
| Basilica of Bom Jesus | religious_site | Q391123 | CC BY-SA 3.0, Sandeepsea |
| Dudhsagar Falls | waterfall | Q37545 | CC BY-SA 4.0, Hsp wiki |
| Netravali Wildlife Sanctuary | nature_reserve | Q16887542 | none (no P18) |
| Salim Ali Bird Sanctuary | nature_reserve | Q4806672 | CC0, Shyamal |
| Anjuna Flea Market | market | OSM way/1312974191 (no Wikidata item) | none |
| Ashwem Beach | beach | OSM node/1894927605 (Ashvem village node; no Wikidata item, no OSM beach object) | none |

Licence summary of the 18 photos: CC BY-SA 4.0 (6), CC BY-SA 3.0 (5), CC BY 4.0 (3), CC BY-SA 2.0 (2), CC BY 3.0 (1), CC0 (1). Every photo carries `author` and `attribution` (`<author> / <licence> / Wikimedia Commons`, with the Commons file page as `source_url`). Places for `place` and search: Goa (Q1171), Panaji (Q214681), Margao (Q515117), Canacona (Q5029212), Pernem (Q2736166), Quepem (Q2561452) and Sanguem (Q614055). Ashwem has no Wikidata item and no OSM beach object, so its coordinates are those of the OSM Ashvem village node rather than a point on the sand; its geofence is 1 km. Hidden Gems (demo curation): Cola, Butterfly, Talpona, Galgibaga, Cabo de Rama, Betalbatim and Querim. Opening hours are `unknown` for every place because no verified hours source exists.

### Crowd simulation

`CrowdSimulator` is deterministic: the same destination and instant always give the same result.

- `score = popularity × hourCurve(profile, IST hour) × dayFactor × season × holiday + noise`.
  - Profiles: `beach`, `nightlife` (Calangute, Baga, Anjuna, Vagator), `heritage`, `nature`, and `market` (the Anjuna market reports only on Wednesdays).
  - `dayFactor`: Saturday 1.30, Sunday 1.25, Friday 1.10, otherwise 1.0.
  - `season`: December–January 1.0, monsoon June–September 0.25–0.35, holiday boost ×1.15 from 20 December to 2 January.
  - `noise`: ±0.04, derived from a SHA-256 of destination, date and hour.
- Levels: score ≤ 0.30 `low`, ≤ 0.58 `moderate`, otherwise `high`.
- Confidence comes from the simulated sample size: popularity × hour × season ≥ 0.45 `high`, ≥ 0.20 `medium`, otherwise `low`. Below 0.06 the condition is `unavailable` with `insufficient_sample` (k-anonymity), so missing data is never shown as quiet. Netravali never reaches the threshold.
- Conditions are evaluated at the end of the latest 15-minute window and are valid for 60 minutes. They use `status = estimated`, `basis = rova_contributor_sample` and `estimated_visitors = null`, with `reason = demo_simulation` as the label.
- Quiet Nearby is the backend ranking ported unchanged (`verified_quieter`, `verified_low`, `unverified`; score 0.45 crowd + 0.25 proximity + 0.20 category + 0.10 theme, with the backend's reason texts). On a busy Saturday evening, Palolem is `high`, and Butterfly, Talpona, Galgibaga and Cola come back as `verified_quieter`.
- Plus predictions: hourly windows from 06:00 to 22:00 IST for today or tomorrow, from the same simulation (confidence capped at `medium`), and the longest run of the lowest level as `best_time`. The method is `demo_simulation_v1`, `holdout_accuracy` is null, and the disclaimer says "Simulated demo forecast".
- Heatmap: one aggregated cell per destination with current evidence. No individual points.

### Seed, reseed and reset

- Seed files: `core/demo/src/main/assets/demo/seed/` (`manifest.json` with `seed_version` 1, `places.json`, `destinations.json`, `accounts.json`, `community.json`, `creator.json`, `plans.json`).
  - Every row has a fixed UUID. Generated rows (the creator's anonymous referral history) are derived from their index.
  - Times are relative to the seeding moment ("days ago" + IST time), so the dataset stays coherent whenever it is seeded. Seeding twice with the same clock produces identical tables (`SeedAndResetTest`).
- Seeding happens on the first demo request. When the bundled `seed_version` differs from the one stored in the database, the backend clears all tables (including AUTOINCREMENT counters) and reseeds. **Bump `seed_version` whenever a seed file changes.**
- Reset: **Settings → Demo → Reset demo data** calls `DemoControls.resetDemoData()`, which runs `ActivityManager.clearApplicationUserData()`. Android wipes the demo app sandbox (backend database, session, caches, downloaded packages) and stops the app. The next launch reseeds. `./scripts/demo-reset.ps1` does the same with `pm clear`.

### Offline map packages

`prepareDemoMapAssets` (registered with `androidComponents.onVariants { it.sources.assets?.addGeneratedSourceDirectory(...) }`) copies the Goa extracts named in `core/demo/demo-maps/regions.json`, the Noto Sans glyph PBFs and the sprites from the gitignored `android/devtools/maps/data/` into generated assets under `demo/maps/`. It also writes `demo/maps/packages.json` with the real `size_bytes` and `sha256`, and renders `demo/maps/style.json` from `demo-maps/style-light.template.json`, with one vector source per package. If an extract is missing, the build fails with the exact `pmtiles extract` commands. Tiles are never committed.

| Region | Region id | File | Bytes | SHA-256 |
|---|---|---|---|---|
| South Goa | `2716479d-b724-4ea7-8f23-228bbd5480da` | `south-goa-20261217-z15.pmtiles` (bbox 73.85,14.85,74.25,15.35) | 4,825,884 | `21818dc0…adde3` |
| North Goa | `5c1f0a9e-3b7d-4e62-9a85-1d4f6b2c8e37` | `north-goa-20261217-z15.pmtiles` (bbox 73.70,15.45,74.00,15.80) | 7,341,151 | `4c128cf7…11ec` |

To produce North Goa (Lane D's CLI): `devtools/maps/tools/pmtiles.exe extract https://build.protomaps.com/20261217.pmtiles devtools/maps/data/tiles/north-goa-20261217-z15.pmtiles --bbox=73.70,15.45,74.00,15.80 --maxzoom=15 --download-threads=4`.

- `GET /maps/regions` and `/maps/regions/{id}` return the bounds with `boundary_quality = bbox_only` and `boundary = null`, because neither extent is an administrative unit (Lane D's finding for South Goa) and no boundary file exists. A `devtools/maps/data/boundaries/<region_id>.geojson` is published automatically if one is added.
- `/manifest` returns PMTiles v3, the size and SHA-256, the attribution "Protomaps © OpenStreetMap contributors (ODbL)", and a signed one-hour URL `https://demo.rova.invalid/api/v1/maps/files/<token>` that supports `Range` (206 with `Content-Range`, 416 with `bytes */size`, `If-Range` on the SHA-256 ETag).
- Online demo map: `https://demo.rova.invalid/demo-assets/maps/style.json`. Sources are `pmtiles://https://demo.rova.invalid/demo-assets/maps/tiles/<file>` and glyphs are `https://demo.rova.invalid/demo-assets/maps/fonts/{fontstack}/{range}.pbf`; both load through the interceptor.
- Network source: bind `@DemoMapServerUrl String` (for example `http://10.0.2.2:8090` from `rova.demo.mapServerUrl`). Manifests then point at `<url>/tiles/<file>` on the dev server and the download crosses the real network.

### What the app shell wires

- Sign-in: when `Optional<DemoAccountDirectory>` is present, show a demo account picker (three accounts, with descriptions) instead of the Google button. Send `directory.idTokenFor(id)` through `SessionRepository.signInWithGoogle(...)`.
- Settings → Demo (only when `Optional<DemoControls>` is present):
  - the dataset label (`datasetLabel`),
  - the simulated-location switch (`simulatedLocationEnabled` / `setSimulatedLocationEnabled`) with the label "Simulated location: Palolem Beach, Goa (demo)",
  - Reset demo data (`resetDemoData()`, after a confirmation, because the app closes).
- `app/src/demo`: `@Provides @DemoMapServerUrl fun url(): String = BuildConfig.DEMO_MAP_SERVER_URL` to enable the optional dev map server (blank means bundled).
- After `StorePurchaseEvent.Purchased`, call `POST /api/v1/billing/verify` with the purchase token. Only the server response unlocks Plus.
