# Privacy and consent for venue presence

> **Status: specified (contract 0.9.0 §5-§7, §12). Legal review is open.** This document describes the design. It is not
> legal advice and does not replace the approved disclosure text (see DEVELOPMENT_STATUS.md, "External blockers and
> approvals").

## 1. What is collected, and what is not

| Collected (server) | Source | Notes |
|---|---|---|
| Keyed hash of the account id (`contributor_hash`) | Derived by the server with `ROVA_CONTRIBUTOR_HASH_SECRET` | Pseudonymous. Still personal data (see §2) |
| Destination id of the venue confirmed | Client claim | One venue per account at a time |
| `confirmed_at` (server-floored to 5 min), `expires_at` | Server | Used for expiry only |
| Accuracy band (`high` or `medium`) | Client claim | No metres |
| Keyed hash of each event id, for 48 h | Server | Duplicate detection only. Holds no venue |
| Consent state and the adult self-declaration (`age_confirmed`) | User action | On the existing location authorization row |

| Not collected | Why |
|---|---|
| Latitude, longitude, accuracy in metres, altitude, speed | Precise evaluation is local. The request schema rejects unknown fields (`extra="forbid"`) |
| Device identifiers, IP stored with a presence record | Not sent. The IP is used only in the rate-limit window |
| Home, hotel or workplace locations, routes, travel history, continuous tracks | Not computed |
| Outside-venue or exit events | The device never reports departure. Records expire |
| Venue visit history per user | Only the current record exists. Events hold no venue |
| Coordinates of region downloads | The device requests grid cells (about 11 km). Cells are not logged or counted per user |

Coarse region downloads reveal the cell being monitored. They are public requests. The server does not store them per
user, does not log the cell value and does not count them per user. The access log records the path without the query
string (`middleware.py`), so the cell does not appear there. Any reverse proxy in front of a future host must also omit
query strings from its logs. This is a deployment requirement. No host is chosen (B-07), so the proxy configuration is not confirmed. Confirm it
on the chosen host before any deployment.

## 2. Pseudonymous observations are still personal data

The presence `contributor_hash` is stable for one account for as long as the secret does not change.
A keyed hash is not anonymous: whoever holds the secret can link rows to accounts, and the rows are linked to venue
visits. Treat `sensitive.venue_presence` and `sensitive.presence_events` as personal data for retention, access, deletion
and disclosure purposes.

Aggregate outputs (distinct counts, bands, freshness) are a separate use. They must not expose individual users, individual
visit histories, exact personal timestamps or contributor identities. Below 10 distinct contributors, the response is
`insufficient_data`.

## 3. What the server receives is a client claim

The server receives a minimized client observation: "this account's device reported that it was inside venue X at
window W, with an accuracy band". The server does not verify the physical location. A modified client can make such
a claim.

Abuse controls are deliberately simple (contract §5): authentication, consent, eligibility, boundary version,
per-account rate limit (30 per hour), window and time validation, one current record per account, and duplicate
rejection. No fraud-detection platform is built.

Publishing this data as crowd evidence is a separate decision. Public display is off by default (`PRESENCE_PUBLIC_ENABLED=false`),
and presence never feeds the BestTime-backed condition values.

## 4. Consent and withdrawal

* Consent is the unified location authorization (`PUT /me/location-authorization`). It must cover background venue
  monitoring, local polygon validation, minimized submissions, coarse region downloads, withdrawal and the 18+
  self-declaration.
* Ingestion requires `granted` (403 `location_authorization_required` otherwise) and `adult_confirmed` (403
  `age_confirmation_required` otherwise). A changed disclosure version moves the state to `reauthorization_required`.
* In-app withdrawal (`granted=false`) deletes the account's presence row and event rows in the same transaction, and clears
  the age declaration. The device clears its state, queue and registrations.
* **Offline withdrawal (directive §2).** When the phone is offline, the withdrawal takes effect on the phone at once and
  stays pending in a durable per-account record. A WorkManager job sends it, with that account's token only, once there is a
  network. The server deletes the presence rows and event hashes only when it processes that request. Until then the app
  says that contribution is off on this device and ROVA's servers are not updated yet. Neither the app nor this document
  claims immediate server-side deletion while offline. If the user signs out first, the request waits until the same account
  signs in again on this device. Unit tests cover this; it has not been run on a physical device.
* Withdrawal is idempotent. A repeated `granted=false` returns the same body as the first (same `updated_at` and
  `disclosure_version`) and records no second audit event.
* OS-level revocation of background location stops monitoring at the next app start, resume or job. The server is not
  notified in that case. The device stops sending, and records on the server expire within 45 minutes.

### Per-account advisory lock

Ingestion, `set_authorization` (every call) and `delete_account` take the same transaction-level advisory lock for the
account before they read or change anything:

```
key = int.from_bytes(sha256(b"rova:presence-account:" + user_id.bytes).digest()[:4], "big", signed=True)
SELECT pg_advisory_xact_lock(0x524F5650, key)
```

The key does not depend on the contributor secret, so withdrawal and deletion still lock if the secret is missing.
The lock is held until the transaction commits or rolls back. Either ingestion commits first and the purge removes its
rows, or the purge commits first and ingestion returns 403 and writes nothing. No Redis or distributed lock is used.
Two-connection PostgreSQL tests cover both orderings for withdrawal and deletion (AC-16a to AC-16d).

## 5. Retention and deletion

| Data | Retention | Deleted by |
|---|---|---|
| Current presence record | Until `expires_at` (45 min after confirmation), then removed by the hourly `crowd_purge` | Expiry, withdrawal, account deletion |
| Event hashes | 48 h (`ROVA_CROWD_OBSERVATION_RETENTION_HOURS`) | Hourly purge, withdrawal, account deletion |
| Legacy coordinate observations (only if the legacy route is enabled) | 48 h | Existing purge, withdrawal, account deletion |
| Device boundary cache | Revalidated after 7 days, usable for up to 30 days, 5,000 venues | Eviction; excluded from backup |
| Device upload queue | Dropped at observation window + 5 min + queue expiry (30 min) | Expiry, sign-out, withdrawal |

Account deletion calls the presence purge before deleting the user, under the same account lock (see §4).

## 6. Logging

* Presence ingestion writes no `audit_events` row. It logs no venue id, event id or contributor hash.
* Job logs contain counts only.
* Boundary requests are not logged with the cell and are not stored per user.
* Never log coordinates, location measurements or authorization headers.

## 7. Secret rotation

Rows are keyed with `ROVA_CONTRIBUTOR_HASH_SECRET`, so a rotation deletes all transient contributor records. The
database holds a fingerprint of the secret in use: writers with another secret get 503, and a withdrawal or deletion
that cannot compute the account's hash deletes every account's transient records. Procedure, verification and
recovery: [SECRET_ROTATION.md](SECRET_ROTATION.md).

## 8. Age

Automatic background contribution is only for users who declare they are 18 or older (`age_18_or_over`, stored as
`adult_confirmed`). The intended general application age range is 13 or over (ADR-B033, decided 2026-12-26). The
declaration is a self-declaration, not verified age assurance. India's DPDP Act (section 9) defines a child as a person
under 18, and ROVA has no parental-consent mechanism. Under contract 0.9.0 §7, a user who cannot give that declaration,
including every user under 18, keeps every feature except background detection and contribution. Counsel must review
how that applies to users aged 13 to 17 before launch. Final wording, the adult threshold per jurisdiction and the handling of 13 to 17 year olds need founder and counsel approval (B-37).

## 9. Open items

* Disclosure text (`ROVA_LOCATION_DISCLOSURE_VERSION`) approved by the owner and reviewed by counsel (B-13, B-29).
* Age range, the adult threshold and the self-declaration wording (B-37; owner and legal).
* Google Play Data safety and background-location declarations (external).
* Associated-boundary screening before enabling Type B (product and data).
