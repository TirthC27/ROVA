# Demo and live modes (Android)

Owner: Kiro Local. Decision records: ADR-A013 (separated modes), ADR-A415 (demo flavour uses Kiro Cloud's demo backend) and ADR-A416 (demo-only cleartext config), all in `docs/ARCHITECTURE_DECISIONS.md`. Backend side: `docs/HANDOVER_KIRO_LOCAL.md`.

| | DEMO (default) | LIVE |
|---|---|---|
| Purpose | Owner product testing against Kiro Cloud's **demo backend**: real Goa places, simulated crowds, simulated payments | Real backend, Google sign-in, Play Billing and FCM. Not authorised yet. |
| Variant | `demoDebug` only. `demoStaging` and `demoRelease` do not exist. | `liveDebug`, `liveStaging`, `liveRelease` |
| Application ID | `com.rova.app.demo.debug`, label "ROVA Demo" | `com.rova.app` (`.debug`, `.staging`) |
| API | `rova.api.baseUrl.demo`, default `http://127.0.0.1:8000` (adb reverse). Same contract 0.3.0. | `rova.api.baseUrl.*`. If unset, the app shows honest not-configured states. |
| Sign-in | Demo account picker: accounts from `GET /environment`, sign-in through `POST /auth/demo` | Google through Credential Manager |
| Purchases | Simulated (`provider: demo`). The dialog says "Simulated purchase. No payment is taken." and has a "Simulate declined payment" option. Verified by `POST /billing/verify`. | Google Play Billing, verified by the backend |
| Crowd data | The backend's simulated crowds (`basis: simulated`), labelled in the UI | Backend data only |
| Location | Simulated Palolem Beach fix (switchable to device GPS in Settings → Demo), labelled | Device location only |
| Offline maps | Real PMTiles packages for Goa, North Goa, South Goa and Kushavati, from backend manifests with signed Range URLs | Same code path with live manifests |
| Network | Cleartext HTTP only to `127.0.0.1`, `localhost`, `10.0.2.2` and the configured demo host (generated demo-only network security config) | HTTPS only, system CAs |
| Visibility | A permanent "DEMO · simulated data" ribbon | None |

The earlier **in-app demo backend** (`:core:demo` with seed data, contract 0.2.0) was retired on 2026-12-18 so that only Kiro Cloud's demo backend exists (ADR-A415). It is preserved at git tag `android/embedded-demo-backend-0.2.0`. `:core:demo` now holds only demo-only providers: the account directory, the simulated billing channel, the simulated location and the demo controls.

## Launch the complete demo environment

1. **Start Kiro Cloud's demo backend** on the laptop by following `docs/HANDOVER_KIRO_LOCAL.md` §2: PostgreSQL 16+ with PostGIS, `uv`, then `seed --reset --with-maps` and `uvicorn` on port 8000. Set `ROVA_API_BASE_URL` to the same address the app uses.
2. **Connect the device**:
   - Phone over USB, or the emulator: `adb reverse tcp:8000 tcp:8000`. The default app URL `http://127.0.0.1:8000` then works on both.
   - Phone over Wi-Fi: set `rova.api.baseUrl.demo=http://<laptop-LAN-IP>:8000` in `android/config.local.properties`, and set `ROVA_API_BASE_URL` to the same value.
3. **Build and install**: `cd android`, then `./scripts/gw.ps1 :app:assembleDemoDebug`, then `adb install -r <apk>`. The APK is at `%LOCALAPPDATA%\rova-android-build\<checkout-hash>\app\outputs\apk\demo\debug\app-demo-debug.apk`.

## Demo accounts (from the backend)

| Key | Use it to test |
|---|---|
| `traveller` | Free tier: Explore, Quiet Nearby, wishlist, footprints, crowd alerts, Plus gates, simulated purchases |
| `plus` | ROVA Plus: Hidden Gems, crowd predictions, 3D terrain manifest, offline proof |
| `creator` | Approved creator with complimentary Plus, referrals and points |
| `newcomer` | First run: name, theme and permission setup |

The `admin` account is a moderator tool and is never shown in the app.

## Reset demo data

- **Backend:** `uv run python -m app.demo.seed --reset` (see the handover). This recreates all users, so existing app sessions become invalid. The app then returns to demo sign-in (`401 session_revoked` / `invalid_token`).
- **App:** Settings → Demo → Reset demo data, or `adb shell pm clear com.rova.app.demo.debug`. This clears only the demo app's local data.

## Simulated purchases

The app builds the token `demo:<billing_account_id>:<product_id>:<quantity>:<nonce>`, using the `demo` product IDs and the `billing_account_id` from `GET /plans`. It then calls `POST /billing/verify` with `provider: demo`. Trip Pass quantity is the number of days, and anything below 3 is rejected with `422 trip_pass_duration_invalid`. "Simulate declined payment" sends a nonce that starts with `fail`. Plus unlocks only from the server's entitlements.

## Switch to the live environment

Live testing is **not authorised yet**. When it is:

```powershell
./scripts/gw.ps1 :app:assembleLiveDebug
```

The live app installs next to the demo app, and their data never mixes. Configure `config.local.properties` with these keys:

| Key | Purpose |
|---|---|
| `rova.api.baseUrl.debug` / `.staging` / `.release` | Backend base URL |
| `rova.auth.googleWebClientId` | OAuth web client ID (B-01) |
| `rova.billing.channel=play` | Google Play Billing (B-02) |
| `rova.push.provider=fcm` and `app/google-services.json` | Push (B-04) |

## Verify that no demo code reaches live

```powershell
./scripts/verify-no-demo.ps1
```

The script checks that:
- no demo staging or release variant exists
- `:core:demo` is absent from all live runtime classpaths
- live APKs contain no demo classes

The structural guards that back this up:
- The module-graph rule restricts `:core:demo` to the app's demo flavour.
- `AppConfigModule` refuses demo mode in non-debug builds.
- `SessionRepository.signInWithDemoAccount` returns NotConfigured unless `AppConfig.isDemo`.
- A live backend refuses `/auth/demo` and `provider: demo`.
