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

Lane Demo maintains the table below. Every row is simulated demo content and is labelled as such in the app.

| Area | Seeded content | Status |
|---|---|---|
| Accounts | Free traveller, ROVA Plus subscriber, approved creator (fictional) | IN_PROGRESS |
| Destinations | Goa beaches, heritage sites, falls and markets, with real coordinates and licensed Wikimedia Commons photos | IN_PROGRESS |
| Crowd conditions / Quiet Nearby / predictions | Deterministic time-of-day simulation, labelled | IN_PROGRESS |
| Local Awareness | Community tips per the canonical model (ADR-B011), marked as demo content | IN_PROGRESS |
| Footprints, wishlist, notifications, creator progress | Seeded per account | IN_PROGRESS |
| Plans, simulated purchases, entitlements | Server catalogue prices (INR 499, USD 5, Trip Pass INR 100/day, minimum 3) | IN_PROGRESS |
| Offline maps | South Goa (4.8 MB) and North Goa, from real PMTiles extracts | IN_PROGRESS |
