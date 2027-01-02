# Website integration handoff: backend batch 2

Final branch `backend/account-lifecycle-batch2` (code verified at `c00e48b`). Contract 0.15.0, `contracts/openapi.sha256`
= `43860176a2752dec9adc40bea80171c770dc3cbb0891d091424620eb996beb4b`. Nothing below has been built or deployed; no
website or Cloudflare setting was changed. Automatic attribution is unproven until the website and Android are verified end to end.

## Referral link

- Path `https://its-rova.app/r/{code}`; `code` matches `^[A-Z0-9-]{6,24}$` (accept lower case).
- Without the app, redirect to
  `https://play.google.com/store/apps/details?id=com.rova.app&referrer=referral_code%3D<CODE>`.
- Pass only the code. No fingerprinting, no location, no extra identifiers.
- The origin comes from `ROVA_REFERRAL_LINK_BASE_URL` (default `https://its-rova.app`, https only).

## Android App Link association

Serve `https://its-rova.app/.well-known/assetlinks.json` (200, `application/json`, no redirect) with package
`com.rova.app` and the SHA-256 fingerprint of the release signing certificate (Play App Signing).

## Terms and Privacy

Publish both at stable https URLs (Android links `https://its-rova.app/terms` and `/privacy`) with version ids and
effective dates. They must describe what is implemented: acceptance by creating an account (no checkbox), an 18+
date-of-birth check, no stored date of birth, the 30-day deletion recovery period, and what is retained afterwards
(purchase and billing records, audit events, a deletion record with the account id).

## Account deletion web entry

Google Play expects a web path to request deletion; none exists. It needs Google sign-in, then
`POST /api/v1/me/delete {"confirm":"DELETE"}`; restoring uses `POST /api/v1/auth/account/restore`. A browser client
also needs its OAuth client id in `ROVA_GOOGLE_OAUTH_CLIENT_IDS` and its origin in the CORS allow list.

## Backend environment

`ROVA_TERMS_URL`, `ROVA_TERMS_VERSION`, `ROVA_TERMS_EFFECTIVE_DATE`, `ROVA_PRIVACY_URL`, `ROVA_PRIVACY_VERSION`,
`ROVA_PRIVACY_EFFECTIVE_DATE`, `ROVA_REFERRAL_LINK_BASE_URL`. Live mode creates no account until both URLs and
versions are set; `pending*`, non-https URLs and `DEMO` versions stop startup. The worker must run (deletion cleanup),
and its `ROVA_LOCAL_STORAGE_DIR/deletion-ledger/` must be durable and not rolled back with the database. Run
`python -m app.domains.users.deletion reconcile` after any restore (docs/backend/ENVIRONMENT_SETUP.md).

## Founder decisions still open

- The published Terms reportedly require recorded acceptance and an 18+ confirmation (FINDING-7000). The app now
  uses date of birth and the account-creation notice, no checkbox: reconcile the Terms before launch.
- Age reference time zone is Asia/Kolkata; users west of India pass some hours before their local birthday.
- A refused underage user can retry with another date (nothing is retained to stop it).
- An older account that declares an underage date is refused completion but not disabled, and older accounts are not
  blocked from other features while unresolved. Docs still stating 13+ (BLOCKERS B-37, ADR-B033) need updating.
- Deletion: suspended accounts cannot call `/me/delete`; retention of audit events, deletion records and support
  requests; photos under moderation are deleted with the account.
- Referrals: codes exist only for approved creators; delete and re-register allows a second attribution; old codes
  that embed a first name are kept.
- Creator handles cannot be edited after approval; the same handle may appear on two applications.
