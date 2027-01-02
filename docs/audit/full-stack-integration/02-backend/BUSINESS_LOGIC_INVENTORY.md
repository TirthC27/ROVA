# Backend business logic inventory (Agent B)

Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Paths are under `backend/app/`. "Real" means the code computes the answer from stored data. "Real, empty by default" means the logic works but the default live configuration gives it nothing to work with. Runtime evidence is in `TMP/tests/B.json` (probes TEST-1010 to TEST-1028, capture TEST-1007, suite TEST-1000: 540 passed).

## Summary by area

| Area | State | Main limits | Findings |
|---|---|---|---|
| Destination discovery, nearby | Real | Nearest 200 rows considered for Explore | - |
| Filtering and sorting | Partial | Category filter only; no category list; no other sort | 1026 |
| Explore sections and ranking | Real | "Nearby Favourites" needs 3 distinct users per place | - |
| Search | Real, defective paging | Name only; pages repeat or skip | 1012, 1026 |
| Destination detail, photos, hours | Real | OSM hours labelled verified; no user distance | 1006, 1029 |
| Crowd intelligence | Real, empty by default | No producer enabled by default | 1002 |
| Predictions (Plus) | Real code, cannot produce in live | No history source | 1003 |
| Quiet alternatives | Real | Cross-venue comparison of relative levels | 1004 |
| Crowd alerts | Real, cannot fire from BestTime | | 1005 |
| Venue presence | Real | Display off by default; feeds nothing | - |
| Local Awareness | Real | Free cap 5; location claim is client-asserted | 1014, 1023 |
| Community Footprints | Real, defects | Pagination, deactivated destinations, polygon, photos | 1000, 1001, 1007, 1008 |
| Saved places (wishlist) | Real, pagination defect | | 1000, 1028 |
| Profile | Minimal | Display name only | 1015 |
| Preferences | Real | Locale and unit stored only | - |
| Notifications and push | Real; push unconfigured | Three types only | 1000, 1027 |
| Referral and creator programme | Real; closed in live | Creators only; terms unpublished | 1024 |
| Points and rewards | Real | Only "plus" reward enabled | - |
| Billing and entitlements | Real; Play unconfigured | | 1018 |
| Offline maps and terrain | Real | Packages must be built and registered by an operator | - |
| Account deletion and export | Deletion real; export incomplete | | 1009 |
| Support | Stores requests only | Nothing reads them | 1017 |
| Local Experiences | Absent by approved scope | | 1025 |
| Community profiles, posts, follows, comments, likes, sharing | Absent | | 1015 |
| Hidden Gems | Deferred (under development) | See `TMP/hidden-gems/B.md` | - |

## Discovery (`domains/discovery`)

- **Location is never assumed.** Without coordinates or `place_id`, `/explore` returns empty sections with `availability.reason = location_not_provided`.
- **Nearby**: `ST_DWithin` on geography, ordered by `ST_Distance` then id. Default radius 25 km (Explore), 10 km (`/destinations`), maximum 50 km. `bbox` mode is capped at 4 deg².
- **Nearby Favourites**: distinct users with a live wishlist item or a visible community footprint, at least `community_min_cohort` = 3; sorted by count, then distance.
- **Discover**: the remaining rows; if the signed-in user has a beach or mountain theme, theme-matching categories sort first, then distance (`ranking_basis = theme_then_distance`).
- **Detail**: summary plus photos, description, opening hours, provenance, up to 6 places of the same similarity group within 25 km, `geo:` navigation URI, `in_wishlist`, OSM venue fields. `open_now` is computed in the venue time zone, including periods crossing midnight.
- **Search**: `pg_trgm` similarity or prefix over place and destination names; score = similarity + 0.3 prefix + up to 0.2 proximity; offset cursor capped at 200.
- **Geofences**: eligible mapped polygons for one 0.1° cell, ETag and gzip, 32 MB in-process cache keyed on a row fingerprint.

## Crowd intelligence (`domains/crowds`)

### Sources and precedence (`engine.conditions_for`)

1. Authorized source (`basis=authorized_source`, `status=observed`) or demo (`simulated`).
2. Cached BestTime live reading (`provider_live`, `estimated`, confidence null).
3. ROVA contributor percentile (`rova_contributor_sample`, `estimated`).
4. BestTime cached explanation: `closed`, `typically_closed`, `typical` pattern, or a reason code.

Anything else is `unavailable`, and an expired row becomes `unavailable/stale`. In the code read, unknown never becomes `low` and a missing score never becomes zero.

### Levels and validity

| Basis | low / moderate / high | Valid until | Comparable across venues |
|---|---|---|---|
| Authorized source | ratio < 0.4 / < 0.75 / else (or the source's level) | observed_at + 5 to 240 min | Yes |
| BestTime live | ≤ 40 / ≤ 75 / > 75 % of the venue's own busiest hour | end of the local hour, at most 60 min (closed: up to 12 h; repeated no-data: 24 h) | No |
| Contributor sample | percentile ≤ 0.4 / ≤ 0.8 / else of the venue's own 28 days; needs ≥ 10 contributors and ≥ 12 windows | window end + 60 min | No (treated as yes, FINDING-1004) |

Client reuse hints are separate from validity: discovery responses say 300 s, crowd responses 120 s. Explore items embed crowd conditions, so a client that reuses Explore for 300 s must still honour each condition's `valid_until`.

### Paid call control (BestTime)

Only `fetch=demand` on `/crowds/conditions`, `/crowds/typical-week`, `/quiet-nearby`, and the disabled proactive job can call the provider. Lists, maps and search read the cache. Controls: PostgreSQL credit ledger with advisory lock (50/day, 100/month per bucket, 200/month total), cross-process single flight, per-process circuit breaker and concurrency 4, 30-minute back-off after failures, 30-day cooldown for unsupported or ambiguous venues, at most 3 enrichments (12 credits) per Quiet Nearby origin per hour. Gap: anonymous demand (FINDING-1010).

### Quiet Nearby ranking (`quiet.rank`)

Candidates: nearest 200 active destinations in the radius, minus the origin and places known to be closed. `verified_quieter` (both current, candidate lower), `verified_low` (candidate low, no comparable origin), `unverified` (no current data, never claimed quieter). Score = 0.45 crowd + 0.25 proximity + 0.20 category similarity + 0.10 theme. Verified results sort first. With no crowd data the response is the nearest places labelled `unverified_only`.

## Community and user content

- **Footprints**: verified when the fix is at most 30 min old and within radius + accuracy of the venue point. Community sharing needs verification and consent (also a database check). Community feed is anonymous; summary is suppressed below 3 users. Three flags hide an entry. One point per destination for active creators only, 20 per day.
- **Local Awareness**: three categories (transport, expenses, food), 30-day validity, posting needs consent and a claimed device position within 5 km (client-asserted, never stored), 10 posts per day, up/down votes, three flags hide. Free and anonymous readers get the 5 newest entries in the area.
- **Media**: content-sniffed JPEG/PNG/WebP, re-encoded (metadata removed), 2048 px, 10 MB, 20 per day, visible to others only after a reviewer approves.

## Accounts

- Google sign-in only, single-use ID token; 15-minute access token checked against the session row; rotating refresh token with reuse revocation (FINDING-1019).
- Consents (community sharing, crowd alerts, push) apply their revocation effects immediately. Location authorization is separate and purges observations and presence on revocation.
- Account deletion hard-deletes the user and cascades, keeps purchases and audit unlinked, and removes photo files (TEST-1007 and TEST-1028 returned 200 for users with footprints, media, a subscription, a reward order, or creator referrals).

## Commerce and creators

- Plans are migration data (IN monthly ₹499, INTL monthly $5, IN Trip Pass ₹100/day, minimum 3). Entitlement is server-side from verified purchases, admin grants, reward redemption or creator approval; offline proof is an Ed25519 JWT valid at most 7 days.
- Creator capacity (100) is enforced by a database trigger. Referrals convert only on a verified paid purchase. Nothing is paid or booked automatically.

## Background work

`workers/run.py` polls a PostgreSQL job table (`FOR UPDATE SKIP LOCKED`, exponential back-off, `dead` after max attempts). Without a running worker, contributor aggregation, alerts, training, billing reconciliation, reward evaluation, push and retention purges do not happen.

## Contract comparison (OpenAPI, schemas, implementation, database, serialized output)

- The committed `contracts/openapi.yaml` (0.11.0) equals the generated schema (TEST-1004); `docs/backend/API_ROUTES.md` is current (TEST-1005).
- Responses pass through `response_model`; observed payloads for all 115 routes are in `ACTUAL_DATA_CONTRACTS.json`.
- Differences found: undeclared or wrongly declared error schemas (1020); review length 100 vs 200 (1021); wishlist `destination: null` on a non-tombstone (1028); database query output that the handler cannot serialize (inactive destination, 1001); `VerifyPurchaseResponse.result = already_processed` is declared and no code path returns it; `ExploreSection`/`DestinationSummary.distance_m` semantics differ on detail (1029).
- `TypicalWeekResponse`, `PredictionResponse` and `CommunityPresence` are valid but empty responses under default settings. Android must render their `unavailable` states.
