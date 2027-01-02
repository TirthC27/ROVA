# Configuring real service credentials (live mode)

Credentials never go into Git, source code, the Android APK (except public client IDs) or logs. Store them in a
secret manager (or `.env.live` on the host, which is gitignored) and inject them as environment variables.
Values marked **secret** must be rotated if exposed.

| Variable | What | Secret? |
|---|---|---|
| `ROVA_GOOGLE_OAUTH_CLIENT_IDS` | OAuth **Web** client ID used as `serverClientId` on Android | no (public) |
| `ROVA_GOOGLE_PLAY_PACKAGE_NAME` | Android application id | no |
| `ROVA_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON` | Service account key JSON (content) with Play Console access | **secret** |
| `ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE` | Exact audience string configured on the push subscription | no |
| `ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT` | Email of the service account Pub/Sub signs push tokens as | no |
| `ROVA_FCM_PROJECT_ID` | Firebase project id | no |
| `ROVA_FCM_SERVICE_ACCOUNT_JSON` | Service account key JSON with `cloudmessaging` send rights | **secret** |
| `ROVA_JWT_SIGNING_KEY`, `ROVA_CONTRIBUTOR_HASH_SECRET`, `ROVA_DOWNLOAD_SIGNING_KEY` | 48+ random bytes each | **secret** |
| `ROVA_ENTITLEMENT_SIGNING_KEY_PEM` | Ed25519 private key (`openssl genpkey -algorithm ed25519`) | **secret** |

After configuring, `GET /api/v1/internal/admin/diagnostics` (admin) lists anything still missing.

## 0. Required and optional

```
python -m app.core.config_check            # exit 1 on a fatal problem
python -m app.core.config_check --connect  # also checks the database: reachable, max_connections, demo data
```

The output and the start-up log name keys and codes, never values. With `ROVA_ENVIRONMENT=production` the API and the
worker refuse to start while a fatal problem exists. In other environments the same findings are warnings (`--connect`
against an unreachable database still exits 1). Set `ROVA_ENVIRONMENT=production` on the server: the default is
`development`, which enforces nothing.

**Required in production (fatal when missing or invalid)**

| Area | Rule |
|---|---|
| Mode | `ROVA_MODE=live` |
| Database | `ROVA_DATABASE_URL` is `postgresql+asyncpg://…`, not `rova:rova`, not localhost, no placeholder password, not a demo database. In Compose use the service name `db` |
| Connections | `(API_WORKERS + WORKER_PROCESSES) × (DB_POOL_SIZE + DB_MAX_OVERFLOW) + DB_RESERVED_CONNECTIONS ≤ max_connections` |
| Secrets | `ROVA_JWT_SIGNING_KEY`, `ROVA_DOWNLOAD_SIGNING_KEY`, `ROVA_CONTRIBUTOR_HASH_SECRET`: set, ≥ 32 bytes, not a placeholder |
| Sign-in | `ROVA_GOOGLE_OAUTH_CLIENT_IDS` set and real; `ROVA_GOOGLE_JWKS_URL` https |
| Public API | `ROVA_API_BASE_URL` https and not a local or example host |
| Proxy and abuse | `FORWARDED_ALLOW_IPS` never `*`; `ROVA_CORS_ALLOW_ORIGINS` never `*`; `ROVA_RATE_LIMIT_ENABLED=true` |
| Terms and Privacy | URL, version and effective date of both; published https URLs |
| Disclosure | `ROVA_LOCATION_DISCLOSURE_VERSION`, approved (not demo or pending) |
| Referral links | `ROVA_REFERRAL_LINK_BASE_URL` not a local or example host |
| Media | `ROVA_MEDIA_AUTO_APPROVE=false`; with `ROVA_STORAGE_BACKEND=s3`, every `ROVA_S3_*` value |
| Recovery | `ROVA_BACKUP_DIR`, `ROVA_BACKUP_OFFSITE_DIR`, `ROVA_DELETION_LEDGER_MIRROR_DIR`; the last two outside the storage and backup directories |
| BestTime | Only when `ROVA_BESTTIME_ENABLED` (or proactive live) is on: both keys, an https base URL and all five credit limits |

**Optional (warning; the feature stays off and nothing else is affected):** Google Play billing, FCM push, the
entitlement signing key, support addresses, `ROVA_OPEN_DATA_URL` (required before public launch, B-31), BestTime while
disabled. Warnings also report feature flags that are on, an empty `FORWARDED_ALLOW_IPS`, a relative storage directory,
forced recovery mode and an unstated `ROVA_DB_MAX_CONNECTIONS`.

The check cannot tell whether a directory is really on another disk or host, or whether a value is the approved one.

## 1. Google Sign-In (Credential Manager)

1. Google Cloud Console → create or select the ROVA project → **APIs & Services → OAuth consent screen**: set
   the app name, support email and authorised domains, with scopes `openid`, `email` and `profile` only.
   Publish it.
2. **Credentials → Create credentials → OAuth client ID → Web application**, named e.g. "ROVA server". No
   redirect URIs are needed. Copy the client ID to `ROVA_GOOGLE_OAUTH_CLIENT_IDS`.
3. **Create OAuth client ID → Android**: package name = the live application id, plus the SHA-1 of the signing
   certificate. Use the Play App Signing certificate from Play Console → *Test and release → App integrity*, and
   add your upload/debug keys as extra Android clients for testing. The Android client ID is not configured on
   the server.
4. Android uses `GetGoogleIdOption.Builder().setServerClientId(<Web client ID>)`. The ID token's `aud` is then
   the Web client ID, which the server checks.
5. Verify: sign in on a device, then `POST /api/v1/auth/google` should return 200. A wrong client ID returns
   401 `invalid_id_token`.

## 2. Google Play Billing

1. Play Console → the app → **Monetize with Play → Products**:
   * **Subscriptions**: create `rova_plus_monthly`. Add base plan `monthly-in` (auto-renewing, 1 month, India
     only, INR 499) and base plan `monthly-intl` (auto-renewing, 1 month, other countries, USD 5 or local
     equivalents). Do not add free trials unless the owner approves them; trials never count as paid.
   * **One-time products**: create `rova_trip_pass_day` (consumable), INR 100, available in India only. Enable
     **multi-quantity** only after the app handles quantity (see TRIP_PASS_PLAY_BILLING.md).
2. Map the products to plans (admin API, live database):
   ```
   POST /api/v1/internal/admin/billing/plan-products {"plan_code":"plus_monthly_in","provider":"google_play","product_id":"rova_plus_monthly","base_plan_id":"monthly-in"}
   POST ... {"plan_code":"plus_monthly_intl","provider":"google_play","product_id":"rova_plus_monthly","base_plan_id":"monthly-intl"}
   POST ... {"plan_code":"trip_pass_in","provider":"google_play","product_id":"rova_trip_pass_day"}
   ```
3. Service account for the Developer API: Google Cloud → IAM → **Service accounts → Create**, e.g.
   `rova-play-api`, with no project roles. Create a JSON key and store it as
   `ROVA_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON`. Enable the **Google Play Android Developer API** in the same project.
4. Play Console → **Users and permissions → Invite new users** → the service account email. Under App
   permissions → ROVA, grant *View financial data* and *Manage orders and subscriptions*.
5. Android must call `BillingFlowParams.Builder().setObfuscatedAccountId(<billing_account_id from GET /plans>)`.
   Purchases without it are rejected (`purchase_account_mismatch`).
6. Testing (only once live testing is authorised): add license testers in Play Console → Settings → License
   testing. Test purchases are marked `is_paid=false` and never count for creator rewards.

## 3. Real-time developer notifications (Pub/Sub push)

1. Google Cloud → **Pub/Sub → Topics → Create** `play-rtdn`.
2. On the topic's **Permissions**, grant *Pub/Sub Publisher* to `google-play-developer-notifications@system.gserviceaccount.com`.
3. Create a service account `rova-rtdn-push` to sign push requests. The Pub/Sub service agent needs
   *Service Account Token Creator* on it (`service-<project-number>@gcp-sa-pubsub.iam.gserviceaccount.com`).
4. **Create subscription** on `play-rtdn` with these settings:
   * Delivery type: Push
   * Endpoint: `https://<live-api-host>/api/v1/billing/webhooks/google_play`
   * Enable authentication with service account `rova-rtdn-push`
   * Audience: the same endpoint URL
   * Retry policy: exponential backoff
   * Dead-letter topic: recommended
5. Set `ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE` to the audience string and
   `ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT` to the `rova-rtdn-push` email.
6. Play Console → **Monetization setup → Real-time developer notifications**: topic
   `projects/<project-id>/topics/play-rtdn`. Choose "Subscriptions, voided purchases, and all one-time products",
   then press **Send test notification**. The server records a `test` billing event and returns 204.

## 4. Firebase Cloud Messaging

1. Firebase Console → **Add project** (link to the same Google Cloud project) → add an Android app with the live
   application id. Download `google-services.json` for the Android build (Kiro Local; it is not a server secret,
   but keep it out of public repos if possible).
2. Google Cloud → IAM → create service account `rova-fcm-sender` with role **Firebase Cloud Messaging API Admin**
   (`roles/firebasecloudmessaging.admin`). Create a JSON key and store it as `ROVA_FCM_SERVICE_ACCOUNT_JSON`.
   Set `ROVA_FCM_PROJECT_ID`.
3. Ensure the **Firebase Cloud Messaging API (V1)** is enabled. The legacy API is not used.
4. Android registers its token with `PUT /api/v1/devices/push-token` after sign-in and on `onNewToken`.
5. Verify: trigger any notification. `push_deliveries.status` becomes `sent`, and invalid tokens become
   `invalid_token` with the token invalidated.

## 5. Object storage for map packages (when hosting)

Cloudflare R2 has no egress fees, which suits large map downloads. Alternatively use AWS S3. Create a private
bucket, upload `maps/**` with the same keys as local storage (user photos under `media/**` currently stay on the
API host's persistent volume; S3 for media is not implemented yet), then set `ROVA_STORAGE_BACKEND=s3`,
`ROVA_S3_BUCKET`, `ROVA_S3_ENDPOINT_URL` and `ROVA_S3_REGION` (`auto` for R2), and **secret**
`ROVA_S3_ACCESS_KEY_ID` / `ROVA_S3_SECRET_ACCESS_KEY`. Give the access key read-only permission on the bucket.
Uploads use a separate key.

Cloudflare R2 settings (evaluation and cost model: `R2_STORAGE_EVALUATION.md`):

| Variable | Value |
|---|---|
| `ROVA_STORAGE_BACKEND` | `s3` |
| `ROVA_S3_ENDPOINT_URL` | `https://<account_id>.r2.cloudflarestorage.com` (bare origin, no bucket or path; EU jurisdiction: `https://<account_id>.eu.r2.cloudflarestorage.com`). **Required** with region `auto`: settings validation fails without it |
| `ROVA_S3_REGION` | `auto` |
| `ROVA_S3_BUCKET` | the private bucket, e.g. `rova-maps-prod` (public access and `r2.dev` off) |
| `ROVA_S3_ACCESS_KEY_ID` / `ROVA_S3_SECRET_ACCESS_KEY` | **secret**: Access Key ID and Secret Access Key of an R2 Account API token with **Object Read** only, scoped to that one bucket (presigning a GET needs no write permission) |
| `ROVA_DOWNLOAD_URL_TTL_SECONDS` | `3600`; values above 604,800 (the 7-day presigned URL limit) are rejected at start-up |

The uploader (operator or CI machine, never the API host) uses a separate **Object Read & Write** token scoped to
the same bucket. All `ROVA_S3_*` values are read through the settings loader, so they work from the process
environment, a secret store or `backend/.env`. With `ROVA_STORAGE_BACKEND=s3`, any missing `ROVA_S3_*` value is
listed under `missing_configuration.maps` in `GET /api/v1/internal/admin/diagnostics`.
