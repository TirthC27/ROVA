# Architecture decisions

Shared file. Kiro Cloud records backend ADRs (`ADR-B*`); Kiro Local records Android ADRs (`ADR-A*`) in its
own section. Append only. To supersede an ADR, add a new one that references it.

## Backend (Kiro Cloud)

### ADR-B001: Modular monolith on FastAPI + PostgreSQL/PostGIS
* **Decision**: One Python 3.12 FastAPI service. Domain packages under `backend/app/domains/` (auth, users,
  discovery, crowds, maps, engagement, notifications, support, billing, creators, admin). One worker process
  shares the code.
* **Why**: Small team and startup cost. Domain boundaries keep a later split possible without paying for
  microservices now.
* **Alternatives**: Microservices (rejected: operational cost); Django (rejected: async geospatial workload
  and Pydantic-first contract).

### ADR-B002: Code-first OpenAPI 3.1 with a committed, hashed contract
* **Decision**: Routes and Pydantic models generate the OpenAPI document. `scripts/export_openapi.py` writes
  `contracts/openapi.yaml` and `contracts/openapi.sha256`. A test fails if the committed contract differs
  from the code. `docs/backend/API_ROUTES.md` is generated the same way.
* **Why**: The contract can never drift from the implementation. Android pins `info.version` plus the hash.
* **Change policy**: Additive changes bump the minor version (`0.x.0`). Breaking changes bump the major version,
  are recorded in INTEGRATION_MATRIX.md, and are announced to Kiro Local before merge.

### ADR-B003: Geography type in metres, GiST indexes, trigram search
* **Decision**: `geography(POINT/POLYGON/MULTIPOLYGON, 4326)`. Radius queries use `ST_DWithin` and `ST_Distance`
  with GiST indexes. Name search uses `pg_trgm` GIN on `lower(name)`.
* **Why**: Correct distances anywhere without per-region projections, and index-backed queries
  (benchmark in TEST_REPORT.md).

### ADR-B004: Crowd data minimisation by construction _(consent rule superseded by ADR-B020)_
* **Decision**: Opted-in fixes are reduced at ingestion to (destination, window, per-day HMAC contributor hash).
  No coordinates or user id are stored. Raw rows live in a separate `sensitive` schema for 48 h. Published
  aggregates require k ≥ 5. Levels are relative to each place's own baseline. `unavailable` is a first-class status.
* **Why**: Privacy and honesty requirements. A sample of app users cannot support visitor counts.
  See CROWD_METHODOLOGY.md.

### ADR-B005: Postgres-backed durable job queue
* **Decision**: A `jobs` table with `FOR UPDATE SKIP LOCKED`, dedupe keys, exponential backoff and dead letters.
* **Why**: Durable and transactional with domain writes (outbox semantics) with no extra infrastructure.
  Revisit if throughput exceeds a few hundred jobs per second.

### ADR-B006: Redis optional
* **Decision**: Redis is used only for shared rate-limit counters when more than one API instance runs.
  Otherwise a bounded in-process store is used.
* **Why**: Avoids a paid dependency at launch. The trade-off is that limits are per process without Redis.

### ADR-B007: Sessions as short JWT + rotating opaque refresh tokens
* **Decision**: 15-min HS256 access JWT bound to a session id that is checked on every request. 60-day opaque
  refresh token, hashed at rest, single use, with reuse detection that revokes the session. Google ID tokens
  are single use.
* **Why**: Immediate logout and revocation, and protection against token replay.

### ADR-B008: Billing is state-based and server-authoritative
* **Decision**: Every client verify call and every RTDN re-fetches purchase state from the Google Play
  Developer API. Webhook message ids are stored once (replay). The obfuscated account id must equal the
  server-issued `billing_account_id`. Purchase tokens and order ids are unique. The billing event ledger is
  append-only.
* **Why**: Out-of-order notifications cannot regress state. Client flags, prices and expiry are never trusted.
  Token sharing between accounts is blocked.

### ADR-B009: Offline Plus proof = Ed25519 JWT
* **Decision**: `/entitlements` returns a JWT signed with EdDSA, valid for at most 7 days and never beyond paid
  access, verified on device with the published JWKS. See OFFLINE_ENTITLEMENTS.md.

### ADR-B010: PMTiles v3 packages delivered by signed, Range-capable URLs
* **Decision**: Offline packages are PMTiles v3 archives (MapLibre Android ≥ 11.8 reads `pmtiles://`), plus
  style, glyphs and sprites as separate assets with SHA-256 checksums. Storage is the local filesystem (dev)
  or S3-compatible presigned URLs (SigV4 implemented without boto3).
* **Why**: One file per region, resumable downloads, no tile server, and no public tile servers that forbid
  bulk offline use.

### ADR-B011: Local Awareness = community-contributed, place-scoped tips
* **Decision**: Scope taken from `ROVA_UI/local awareness/*`: categories Transport / Expenses / Food; title,
  body, location label, relative time, contributor avatar/name, photo, up/down votes; filtered by area. Posts
  need consent and a device fix within 5 km of the subject. They expire after 30 days and are hidden after
  3 flags.
* **Why**: The approved reference shows user-generated tips, not an official feed. The API labels coverage as
  `community_reports` and makes no live or official claim.

### ADR-B012: Business invariants enforced in the database
* **Decision**: Creator capacity (trigger with row lock), self-referral (trigger), append-only ledgers
  (trigger), points reversal must negate the original (trigger), and uniqueness for idempotency, referrals,
  purchases, webhook events and push deliveries.
* **Why**: Correct under concurrency and when data is written outside the API. Tested with 8 concurrent
  approvals against a capacity of 5.

### ADR-B013: Points ledger is per user; footprint points scope is configurable
* **Decision**: The ledger is keyed by user. Referral points go to the creator's user. Footprint points
  (1 per first location-verified footprint per destination, capped at 20 per day) go to active creators only
  by default (`ROVA_FOOTPRINT_POINTS_SCOPE=creators_only`).
* **Why**: The spec places points under the Creator Programme, while the FP Wallet mockup suggests every user
  earns them. Owner decision pending (BLOCKERS.md B-14). Switching scope needs no schema change.

### ADR-B014: Sandbox runtime without Docker
* **Decision**: The Kiro Cloud sandbox has no working Docker, so PostgreSQL 16 + PostGIS 3.4 are installed from
  conda-forge with micromamba and run by `scripts/with_local_pg.sh`. Docker Compose files are maintained for
  everyone else.
* **Why**: The requirement is real PostGIS tests, never SQLite.

### ADR-B015: Strictly separated demo and live environments (supersedes nothing)
* **Decision**: One codebase and one OpenAPI contract. `ROVA_MODE=demo|live` (default live) with separate
  databases. Each database is stamped with its mode; the API refuses a mismatch and refuses live start-up if any
  demo artefact exists. Demo-only operations (`POST /auth/demo`, `provider: "demo"`) exist in the contract but are
  rejected in live. The simulated payment provider implements the real `PlayClient` interface. Simulated crowds
  enter as contributor observations, so the production engine computes levels, alerts and predictions.
* **Why**: The owner needs a complete product demo without credentials, with no risk of demo data or demo
  shortcuts reaching live, and without duplicating business logic.

### ADR-B016: Demo seed from committed real-data snapshots
* **Decision**: Real open data (OSM boundaries, Wikidata destinations, Commons photo metadata) is snapshotted to
  `backend/app/demo/data/*.json` by `scripts/region_data.py snapshot`. The demo seed loads the snapshot, plus
  deterministic simulated activity (fixed random seed).
* **Why**: Reproducible resets with no dependence on live API availability at seed time.

### ADR-B017: Map packages = Protomaps + Mapterhorn PMTiles, clipped per OSM region
* **Decision**: See MAPS_PIPELINE.md. Shared style, glyph and sprite assets are pinned to a basemaps-assets
  commit and downloaded once per device.

### ADR-B018: Photos are re-encoded and moderated
* **Decision**: Uploads are decoded and re-encoded as JPEG from pixels only (strips EXIF/GPS/XMP/ICC). They are
  private to the uploader until approved (auto-approve only in demo). Reports with `inappropriate_photo` hide
  the photo immediately.

### ADR-B019: Crowd baseline excludes suppressed windows (amends ADR-B004)
* **Decision**: Relative levels rank the current count among the place's own publishable (≥ k) windows.
  Counting suppressed windows as zero pushed almost every visible window into "high". Found while validating the
  demo simulation.

### ADR-B013 update (2026-12-17)
Owner decision: footprint points are exclusive to approved creators. The `ROVA_FOOTPRINT_POINTS_SCOPE` switch
was removed.

### ADR-B020: Unified location authorization drives crowd contribution (supersedes the consent part of ADR-B004)
* **Status**: Accepted 2026-12-17 (owner requirement). **Supersedes** the "only opted-in contributors" rule of
  ADR-B004 and the separate `location_contribution` consent. All other ADR-B004 protections stay in force:
  minimisation, per-day HMAC, 48 h retention, k = 5 suppression, relative levels.
* **Decision**: A single disclosed location permission covers nearby discovery and anonymised crowd intelligence.
  The server stores the grant with its disclosure version and accepts observations only for the currently
  required version, so a permission given under an older or general-purpose disclosure is never reused for a
  newly disclosed purpose. Revocation refuses new fixes and deletes retained raw fixes. No contribution toggle exists.
* **Contract**: 0.4.0 (breaking, see INTEGRATION_MATRIX.md).
* **Risk accepted by owner, pending legal review**: bundled purposes (DPDP/GDPR specificity). The app must stay
  usable without location. See LOCATION_DISCLOSURE_DRAFT.md.
