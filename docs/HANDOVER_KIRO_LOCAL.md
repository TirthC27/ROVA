# Backend → Android handover (Kiro Cloud → Kiro Local)

_Published 2026-12-17 on branch `backend/initial`; updated the same day after merging the OpenStreetMap secondary
destination source (contract unchanged). Owner-approved scope: **demo environment only**. No live
mode, no production deployment. PR #1 stays a draft._

## 0. Notice to Kiro Local: contract 0.4.0 is available (2026-12-17, BREAKING)

Owner requirement: **one disclosed location permission** now drives anonymised crowd contribution. The
separate crowd-contribution consent is gone. Android must:

1. **Remove** any use of consent purpose `location_contribution` (`PUT /me/consents/location_contribution` now
   returns 422, and `Me.consents` no longer lists it). Show **no** crowd-contribution screen, toggle or approval.
2. On the approved permission screen (Setup 3 of 3), show the location disclosure whose version is
   `GET /api/v1/me/location-authorization` → `required_disclosure_version`. Then request the Android permission.
3. Report the result once: `PUT /api/v1/me/location-authorization {"granted": true|false, "disclosure_version": "<shown version>"}`.
   Report it again whenever the OS permission changes (check on app start/resume). A grant with another version
   gives `422 disclosure_version_outdated`.
4. While `status == "granted"` (`crowd_contribution_active: true`), send foreground fixes to
   `POST /api/v1/crowds/observations` automatically. Statuses `not_granted`, `revoked` or
   `reauthorization_required` → send nothing. The server would return `403 location_authorization_required`
   (previously `consent_required`). For `reauthorization_required`, show the new disclosure again.
5. `Me` has a new required field `location_authorization` (same `LocationAuthorization` model).
6. Nearby discovery keeps working without location (manual place selection); keep that path available.

Demo: the disclosure version is `DEMO-LOCATION-DISCLOSURE-v1`. `traveller`, `plus`, `creator` and `admin` are
already `granted`; `newcomer` is `not_granted`, so it exercises the flow. In the emulator, a fixed test
coordinate (e.g. Cola Beach `15.0469, 73.9750`, accuracy ≤ 100 m, `observed_at` within 10 min) is enough. No live
tracking is needed. Draft disclosure text: `docs/LOCATION_DISCLOSURE_DRAFT.md` (not approved for live).

## 1. Contract

| Item | Value |
|---|---|
| File | `contracts/openapi.yaml` (OpenAPI **3.1.0**, generated from backend code; do not edit by hand) |
| Version | **0.4.0** (`info.version`), breaking vs 0.3.0, see §0 |
| SHA-256 | `fc58bc96f37c4d34250c0cffc08fec62705ed995556732abf967309b3f491c4a` (also in `contracts/openapi.sha256`) |
| Previous | 0.3.0 `58e4fbb9e2fb529d346fead6433705bb73dec74d23f7c2dcb64ad2db2e625b62` (superseded) |
| Size | 88 paths, all under `/api/v1` |
| Human-readable | `docs/backend/API_ROUTES.md` (access level, rate limit, error codes, deep links per route) |
| Live copy | `GET /api/v1/openapi.json` on a running backend, which should be identical |

Verify your pinned copy:

```bash
sha256sum contracts/openapi.yaml    # must print fc58bc96…1c4a
```

Notes for typed-client generation:

* Nullable fields are expressed as `anyOf: [<type>, {type: null}]` (OpenAPI 3.1). Check that your generator
  handles this, or pre-process the file. Every field marked nullable can really be `null`.
* 0.4.0: `ConsentPurpose` is now `community_sharing | crowd_alerts | push_notifications`; new
  `LocationAuthorization.status` enum `granted | not_granted | revoked | reauthorization_required`.
* Enums that grew in 0.3.0 and must be accepted: `CrowdCondition.basis` += `simulated`; payment `provider` +=
  `demo`; flag `reason` += `inappropriate_photo`. Treat unknown enum values defensively.
* Errors always have `{code, message, request_id, field_errors}`. Branch on `code`, not on `message`.

Contract changes are announced in `docs/INTEGRATION_MATRIX.md` (breaking-change log) before merge. Report
contract problems as entries in `docs/BLOCKERS.md` (`A-*`), and Kiro Cloud will fix them.

## 2. Start the demo backend

Prerequisites: Python 3.12 + [uv](https://docs.astral.sh/uv/), PostgreSQL 16 + PostGIS 3.4, internet access for
the first map build, and the `pmtiles` CLI ([go-pmtiles v1.31.2](https://github.com/protomaps/go-pmtiles/releases)).

### Option A: without Docker (verified in the Kiro Cloud sandbox)

```bash
cd backend
uv sync

# Database initialisation (once)
createdb rova_demo                       # PostGIS + pg_trgm are created by the first migration
export ROVA_MODE=demo
export ROVA_DATABASE_URL=postgresql+asyncpg://<user>:<pass>@localhost:5432/rova_demo
export ROVA_JWT_SIGNING_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
export ROVA_CONTRIBUTOR_HASH_SECRET=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
export ROVA_DOWNLOAD_SIGNING_KEY=$(python -c "import secrets;print(secrets.token_urlsafe(48))")
export ROVA_ENTITLEMENT_SIGNING_KEY_PEM="$(openssl genpkey -algorithm ed25519)"   # offline Plus proof
export ROVA_LOCAL_STORAGE_DIR=$PWD/var/storage
export ROVA_MEDIA_AUTO_APPROVE=true
export ROVA_LOCATION_DISCLOSURE_VERSION=DEMO-LOCATION-DISCLOSURE-v1   # demo default if unset
export ROVA_API_BASE_URL=http://127.0.0.1:8000     # see section 5
export PMTILES_BIN=/path/to/pmtiles
uv run alembic upgrade head

# Seed (and later: reset) - real Goa data + simulated activity + real map packages
uv run python -m app.demo.seed --reset --with-maps          # about 30 s once maps exist; prints a JSON summary
# summary: destinations 303, photos 71, simulated_crowd_destinations 136, prediction_models ready 136

# Run (two terminals)
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000
uv run python -m app.workers.run                             # moves simulated crowds every 5 min
```

Keep the secrets stable between restarts. Changing `ROVA_JWT_SIGNING_KEY` signs everyone out, and changing
`ROVA_DOWNLOAD_SIGNING_KEY` invalidates outstanding download links.

### Option B: Docker Compose (written, not yet run: Docker is unavailable in the Kiro Cloud sandbox)

```bash
cd backend
cp .env.demo.example .env.demo     # fill the 3 secrets; set ROVA_API_BASE_URL (section 5)
docker compose up -d db            # creates databases rova_demo and rova_live
docker compose run --rm migrate-demo
docker compose run --rm seed-demo  # = seed --reset --with-maps
docker compose up api-demo worker-demo
```

### One-command smoke test (over real HTTP)

```bash
scripts/smoke_demo_http.sh     # same env vars as above; starts uvicorn itself unless SMOKE_BASE_URL is set
# ok readyz mode / environment simulated / served contract == contracts/openapi.yaml / demo sign-in /
# demo traveller location authorized / crowd observation accepted /
# trip pass 0 and 2 days rejected / trip pass 14 days granted / ranged map download    -> exit 0
```

Verified on 2026-12-17 against the seeded `rova_demo` database (10/10 checks, including the location
authorization status and an accepted crowd observation).

### Health checks

```bash
curl http://127.0.0.1:8000/readyz                  # {"status":"ready","migration":"0003","mode":"demo"}
curl http://127.0.0.1:8000/api/v1/environment      # "mode":"demo","simulated_data":true, demo_accounts[...]
```

### Demo/live isolation check

```bash
DEMO_URL=…/rova_demo LIVE_URL=…/rova_live scripts/verify_isolation.sh   # 8 checks; LIVE_URL = empty migrated DB
```

### Reset demo data

```bash
uv run python -m app.demo.seed --reset [--with-maps]    # Docker: docker compose run --rm seed-demo
```

The reset re-creates an identical dataset. **All users are re-created, so existing sessions become invalid.**
The app must handle `401 session_revoked` / `invalid_token` by returning to demo sign-in. Map files already in
storage are reused.

## 3. Test accounts

There are no passwords and no Google account is needed. Pick an account and call:

```http
POST /api/v1/auth/demo
Content-Type: application/json

{"account": "traveller"}
```

The response is the normal `SignInResponse` (`access_token` 15 min, `refresh_token` single use, `user`).
`GET /api/v1/environment` lists the accounts for a picker screen.

| `account` | Use it to test |
|---|---|
| `traveller` | Free tier: Explore, Quiet Nearby, wishlist (6 saved), footprints (5), 2 crowd alerts, unread notifications, Plus gates (403 `plus_required`), simulated Trip Pass / monthly purchase |
| `plus` | Plus via simulated monthly subscription: Hidden Gems, crowd predictions + best time, 3D terrain manifest, offline proof |
| `creator` | Approved creator: complimentary Plus, referral code, 40 joined / 26 paid monthly referrals (4 Trip Pass, not counted), points |
| `newcomer` | Fresh user: `setup_required: true`, onboarding not complete, no consents, location `not_granted` (name, theme and unified location permission flow) |
| `admin` | Moderator: `/api/v1/internal/admin/*` (5 pending creator applications, media moderation). Not part of the Android app |

### Simulated checkout (demo APK only)

1. `GET /api/v1/plans?market=IN` returns `provider_products[].provider == "demo"` and `billing_account_id`.
2. Build the token `demo:<billing_account_id>:<product_id>:<quantity>:<nonce>`. The nonce is 6-64 characters
   from `[A-Za-z0-9_-]`. Use a new nonce per purchase.
   * Monthly: `product_id = demo.plus_monthly_in`, `quantity = 1`.
   * Trip Pass: `product_id = demo.trip_pass_in_day`, `quantity = days`. **Customisable: any value from 3 to 999
     in demo.** Values below 3 give `422 trip_pass_duration_invalid`.
   * A nonce starting with `fail` simulates a declined payment (`422 purchase_not_found`, the approved "Payment
     unsuccessful" popup). A nonce starting with `pending` simulates a pending payment (`result: "pending"`).
3. `POST /api/v1/billing/verify {"provider":"demo","kind":"subscription"|"trip_pass","product_id":…,"purchase_token":…}`
   with an `Idempotency-Key` header.
4. Show the granted period from `entitlements.plus_until` / `entitlements[]`, not from the stepper.
   `entitlements.simulated` is `true`.

Never compile this flow into a release or live flavour. A live backend rejects it anyway
(`403 demo_provider_disabled`).

## 4. Offline map and terrain packages

The app never uses server file paths. Everything is discovered through the API:

```
GET /api/v1/maps/regions?q=goa                → regions + published package summaries (size, version)
GET /api/v1/maps/regions/{id}                  → simplified boundary GeoJSON for the selection preview
GET /api/v1/maps/regions/{id}/manifest         → 2D package: signed asset URLs + size + sha256   (user)
GET /api/v1/maps/terrain/manifest?region_id=…  → 3D terrain package                                (Plus)
GET <asset url>                                → file bytes; supports Range (resumable)
```

Published packages after `seed --with-maps` (version 1, Protomaps build 20261216):

| Region slug | Name | 2D tiles (z0-15) | Terrain (z0-12, Plus) |
|---|---|---|---|
| `goa` | Goa (state) | 13.0 MiB | 9.5 MiB |
| `north-goa` | North Goa | 8.3 MiB | 5.7 MiB |
| `south-goa` | South Goa | 4.3 MiB | 3.5 MiB |
| `kushavati` | Kushavati (Canacona, Cola/Palolem/Agonda) | 3.7 MiB | 5.9 MiB |

Every 2D manifest also lists shared assets: `style-light.json`, `style-dark.json`, `glyphs.zip` (5.9 MiB) and
`sprites.zip`. They are identical for all regions (same SHA-256), so download them once and reuse them.

Server-side storage layout, for debugging only (`$ROVA_LOCAL_STORAGE_DIR`):

```
maps/<slug>/v1/basemap.pmtiles
maps/<slug>/v1/terrain.pmtiles
maps/_shared/028c18f713ba/{style-light.json,style-dark.json,glyphs.zip,sprites.zip}
media/YYYY/MM/<uuid>.jpg            (user photos)
```

Device integration, detailed in `docs/backend/MAPS_PIPELINE.md` §Android integration:

1. Download with Range and verify SHA-256. Signed URLs expire after **1 hour**. On `403 download_link_expired`,
   fetch the manifest again and resume at the same offset.
2. Unzip glyphs and sprites. In the style, replace `{ROVA_TILES}` with `pmtiles://file://<dir>/basemap.pmtiles`,
   `{ROVA_GLYPHS}` with `file://<dir>/glyphs/{fontstack}/{range}.pbf`, and `{ROVA_SPRITE}` with
   `file://<dir>/sprites/light` (or `dark`).
3. Terrain: add source `raster-dem`, `encoding: terrarium`, `tileSize: 512`, then `setTerrain`. Show it only while
   the offline Plus proof is valid (`docs/backend/OFFLINE_ENTITLEMENTS.md`).
4. Show the manifest `attribution.text` on the map.
5. MapLibre Android 11.8 or later is required for `pmtiles://`.

Reference check: `backend/scripts/verify_offline_download.py` performs exactly this flow against the API. It
downloads everything and renders offline (`docs/backend/assets/goa-offline-render.png`).

## 5. API configuration: emulator and physical devices

The backend builds download and photo URLs from **`ROVA_API_BASE_URL`**, so the app's base URL and this value
must be the same address.

| Setup | App base URL | `ROVA_API_BASE_URL` | Notes |
|---|---|---|---|
| **Recommended for both**: `adb reverse` | `http://127.0.0.1:8000` | `http://127.0.0.1:8000` | Run `adb reverse tcp:8000 tcp:8000` once per device/emulator connection. Works for USB devices and emulators at the same time |
| Emulator without adb reverse | `http://10.0.2.2:8000` | `http://10.0.2.2:8000` | `10.0.2.2` is the host loopback seen from the emulator |
| Physical device over Wi-Fi | `http://<host-LAN-IP>:8000` | `http://<host-LAN-IP>:8000` | Same network; open firewall port 8000; uvicorn must bind `0.0.0.0` |

Android requirements for the demo flavour:

* Cleartext HTTP to these hosts only, through a **demo-only** `network_security_config` (`127.0.0.1`,
  `10.0.2.2`, or the LAN IP). Never in release or live.
* Call `GET /api/v1/environment` at start-up and show a persistent "Demo – simulated data" label while
  `simulated_data` is true. Every response also carries `X-ROVA-Mode: demo`.
* Send `X-Request-ID` if you like. It is echoed back and appears in error bodies, which helps when reporting issues.

Useful coordinates for testing (no assumed location, so pass them explicitly): Cola Beach `15.0469, 73.9750`;
Panaji `15.4989, 73.8278`; Margao `15.2736, 73.9580`.

## 6. Known integration limitations

| Area | Limitation | What Android should do |
|---|---|---|
| Docker | Compose files have not been executed (no Docker in the backend sandbox) | Prefer Option A; report any Compose issue |
| Map rendering | Verified with MapLibre **GL JS** (Chromium), not yet with MapLibre **Native** on a device | First on-device test; report style/protocol issues |
| Map rebuild | `--with-maps` downloads from Protomaps build `20261216`. Protomaps keeps only recent daily builds, so a fresh machine may need `--build-date <date from build-metadata.protomaps.dev/builds.json>` | Reuse the already-built storage directory where possible |
| Download links | Expire after 1 h | Re-fetch the manifest and resume |
| Sessions | Access token 15 min; refresh tokens are **single use** (parallel refresh → `refresh_token_reused` → session revoked) | Serialise refresh; on other 401s go to sign-in |
| Demo reset | Re-creates users; old tokens fail | Handle 401 → demo sign-in |
| Crowds | Simulated (`basis: simulated`); they change only while the worker runs; about 30 % of places are deliberately `unavailable` | Render unavailable states; never show "quiet" for unavailable |
| Predictions | `day=today` or `tomorrow` only; Plus | Show `unavailable` with its `reason` |
| Destinations | **303 real Goa places**: 125 from Wikidata (with descriptions; 71 licensed photos) and 178 from OpenStreetMap (**no description, no photo**; `provenance.source_name = "OpenStreetMap"`). Calangute Beach and Netravali are still missing. Only **5** places have verified opening hours, so `open_now` is mostly `null` | Treat `null` as unknown, not closed; render photo-less cards; show provenance attribution |
| Districts | OSM has 3 Goa districts; Cola Beach is in **Kushavati**, not "South Goa" as in the mockups | Use `place.name` from the API; do not hard-code |
| Push | No FCM configured in demo, so deliveries are `skipped`. The **inbox** works | Poll or refresh `GET /notifications`; registering push tokens is harmless |
| Google sign-in | Not configured in demo (`503 google_sign_in_not_configured`) | Use demo sign-in in the demo flavour |
| Offline Plus proof | Present only if `ROVA_ENTITLEMENT_SIGNING_KEY_PEM` is set (Option A sets it) | Handle `offline_proof: null` |
| Photos | Demo auto-approves uploads; server re-encodes (EXIF/GPS removed); 10 MB; JPEG/PNG/WebP only (convert HEIC first) | Upload via multipart `POST /media`, then send `photo_upload_id` |
| Avatars | No profile photos in the data model | Show initials |
| Trip Pass | Demo: any 3-999 days in one purchase. Live Play limits (max 10 per transaction, quantity chosen in the Play cart) are **deferred** by the owner | Demo stepper may use any value ≥ 3 |
| Rate limits | In-process (single API instance) | Back off on 429 using `Retry-After` |
| Location | Contribution is automatic only while location is authorized under the current disclosure; foreground only. Android "approximate" fixes (> 100 m) are discarded server-side | Request precise location for crowd contribution; discovery works with approximate or none |
| Live | Live mode, live location disclosure text, Google Play, Pub/Sub, FCM and creator terms are out of scope until owner authorisation | — |

## 7. Getting fixes from Kiro Cloud

Report backend or contract problems in `docs/BLOCKERS.md` as `A-*` rows, or in `docs/INTEGRATION_MATRIX.md`,
with the endpoint, request, response body and `request_id`. Kiro Cloud fixes these on `backend/initial`.
Changes stay contract-compatible unless a version bump is announced in the breaking-change log. The
OpenStreetMap enrichment was merged on 2026-12-17 without contract changes. No further feature work is
planned; Kiro Cloud remains available for integration fixes.
