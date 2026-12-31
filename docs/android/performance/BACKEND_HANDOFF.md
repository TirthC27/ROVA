# Android → backend integration requirements (performance audit)

For: the backend agent (Claude Opus) and the owner. From: the Android performance audit, 2026-12-29.
Contract in use: `contracts/openapi.yaml` 0.4.0, pinned by `android/contract/CONTRACT_PIN`.

**Implementation status (2026-12-31).** The Android side is implemented against contract 0.4.0 only and depends on none of the requests below. Text that says what Android "will do" now describes what it does:

- Quiet Nearby uses the cache-first explore feed and the bounded client fallback for photo credit (at most 3 detail requests in flight, none when a credited photo is cached). Unit tests with counting fakes show 1 explore read, 3 `quiet-nearby` calls and 6 detail lookups for 3 pages with 6 uncredited alternatives. This is test evidence, not a device measurement.
- Device request count measured only for the baseline: 6 requests in 15 s after opening Quiet Nearby with a warm cache (`demoPerf` batch 1, Nothing Phone (3a); `.agents/tasks/android-perf-audit/phase2/measurements/M0-device/demoPerf-speed-profile/`). No "after" count.
- Remaining risks on the client: a reconnect during the first Quiet Nearby load repeats one set of reads without checking `Retry-After` (IR2-07).
- Rollback: Android only; see [IMPLEMENTATION_STATUS.md](IMPLEMENTATION_STATUS.md) section 6 (items `P1-03`, `P1-04`, `P1-05`, `R2-review`).

- Android did not modify `backend/` or `contracts/`, and will not. Every request below is a proposal for the backend owner.
- No backend performance handoff from Claude Opus was found in `docs/` when this was written. Revision 3 (phase 2) checked again for `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md`, the file the owner named: it does not exist, and neither does `docs/handoff/`. The crowd freshness questions that depend on it are in AUDIT_REPORT section L.2. When one appears, reconcile it with this file; where they conflict, the backend's decision on server design wins and Android adapts through the compatibility strategy in section 4.
- Request counts below are **static counts from the Android code**, not device measurements. The on-device procedure is in [BENCHMARKING.md](BENCHMARKING.md) scenario S7.
- Backend code references were read only, to understand where data already exists.

Priority: **Required** blocks a P1 Android goal. **Recommended** is a clear win. **Optional** only if backend load or product needs justify it.

---

## 1. Quiet Nearby request amplification (Known Finding 5)

### 1.1 What the app does today

`QuietNearbyViewModel.load()` (`android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt:166-224`) on the first open per process, signed in:

| Step | Request | Count |
|---|---|---|
| Feed | `GET /api/v1/explore` | 1 |
| Hero alternatives | `GET /api/v1/quiet-nearby?destination_id={hero}` (server default `limit=10`) | 1 |
| Hero photo credits | `GET /api/v1/destinations/{id}` for every alternative without a credited photo | ≤ 10 |
| Carousel pages 2 and 3 | `GET /api/v1/quiet-nearby?destination_id=` + the same detail fan-out, concurrently | ≤ 2 × (1 + 10) |
| Alerts | `GET /api/v1/crowd-alerts` | 1 |
| Wishlist sync (sometimes) | `GET /api/v1/wishlist?since=` | 0-1 |

Upper bound: **35 API requests** (36 with the sync), plus one image request per credited photo. The ~33 reported by the backend architecture audit is consistent with this bound once the alternative sets of the three pages overlap. That is an inference from the code, not a counted match; S7 on a device gives the real number.

### 1.2 Why

`QuietAlternative` carries `primary_photo_url` with no attribution (`contracts/openapi.yaml:9366-9425`). CC-20 forbids showing a photo without its credit. The Android mapper keeps the URL as `Photo(url, attribution = null, …)` (`android/core/network/src/main/kotlin/com/rova/core/network/mapper/CrowdMappers.kt:165-167`); `QuietNearbyViewModel.withPhotos` then treats that photo as missing because it fails `hasCredit()` (`QuietNearbyViewModel.kt:238-239`), and fetches each such alternative's full `DestinationDetail` to find a credited `Photo`. The backend already holds that `Photo` when it builds the alternative and keeps only the URL: `backend/app/domains/crowds/quiet.py:113-115` (`ph = photos.get(d.id)`, then `primary_photo_url = ph.thumbnail_url or ph.url`).

Each lookup downloads description, hours, all photos and `related[]` with crowd lookups, to use one `Photo`.

### 1.3 What Android will do without backend changes (roadmap P1-05)

- Read the explore feed cache-first, so a feed still inside its `stale_after` and its embedded crowd `valid_until` is not fetched again.
- Resolve credits from data it already has first: the explore feed, the in-memory destination snapshots and the Room copy of `destination/{id}`.
- De-duplicate lookups across the three carousel pages.
- At most 3 concurrent detail lookups. OkHttp allows 5 per host, and in DEMO the photo URLs use the same host, so this bounds the fan-out but does not reserve slots for user actions.
- Expected: 0-1 `explore` + 3 `quiet-nearby` + 1 `crowd-alerts` + the number of distinct uncredited alternatives Android has never seen: up to 30 detail calls on a fresh install in a new area (3 pages × 10 alternatives, `MAX_ALTERNATIVES = 10`; fewer when the pages overlap), with at most 3 in flight (review C6).

### 1.4 H-1 (Required): attribution on `QuietAlternative`

- Add `primary_photo: Photo | null` to `QuietAlternative`, using the existing `Photo` schema: `id, url, thumbnail_url, width, height, author, attribution {source_name, license_name, license_url, text, source_url}`.
- `primary_photo` is `null` when no licensed photo with a displayable `attribution.text` exists. Never send a photo without its attribution.
- Keep `primary_photo_url` for at least one contract version, marked deprecated, so installed app builds keep working.
- Publish as a new contract version with its SHA (section 5).
- Effect: removes every detail lookup for alternatives. Quiet Nearby's first open becomes at most 5 API requests (explore 0-1 after Android's cache-first work, quiet-nearby 3, crowd-alerts 1). It also removes up to 30 detail queries and their `related[]` crowd lookups from the backend per open.

### 1.5 H-2 (Optional): multi-origin Quiet Nearby

The carousel needs alternatives for up to 3 origins, so 3 `quiet-nearby` calls. A `destination_ids=a,b,c` variant returning `{results: [{origin_destination_id, origin_crowd, alternatives, availability}], freshness}` would make it one call. Android plans to keep 3 calls (live, small payloads). Ask only if backend load requires it.

### 1.6 H-4 (Optional): alternative card enrichment

`QuietAlternative.category_label` and `place` (`PlaceRef`), so alternative cards match `DestinationSummary` text without any lookup.

---

## 2. Other endpoint and response requests

### H-3 (Optional): batch summaries
`GET /api/v1/destinations?ids=<uuid,...>` (max 50) returning `DestinationSummary` with `primary_photo`. A generic helper for map pins, wishlist refresh and photo credits. `service.summaries()` already exists (`backend/app/domains/discovery/router.py`, search handler). Lower priority than H-1.

### H-13 (Recommended): sized photo variants
- Quiet Nearby tiles and wishlist cards are about 160 dp wide but download the 1280 px `thumbnail_url` (`backend/app/domains/discovery/ingestion.py:179,216` requests `iiurlwidth: 1280`).
- Proposal: an optional `card_url` (about 640 px wide) on `Photo`. Android uses it for tiles and cards when present and keeps `thumbnail_url` otherwise.
- Keep `Photo.width` and `Photo.height` populated. Android uses them to choose the thumbnail over the original for the destination hero (roadmap P1-11).
- Attribution is per photo, so it applies to every size.

### H-14 (Required as a rule): attribution everywhere
Every `Photo` in any response, including new batched or enriched responses built for H-1 to H-4, carries `author` and `attribution`. Android never displays a photo without its credit.

---

## 3. Cross-cutting semantics

### H-5 (Recommended): cache freshness
- Add `freshness` to `DestinationDetail`. Today it has none, so Android uses a 15-minute client fallback for details. Suggested: `max_age_seconds` around 3600 for the static fields. The embedded `crowd` keeps its own `as_of`/`valid_until`.
- Confirm in the contract that:
  - `stale_after` is the time until which a client may show a response without revalidating (the contract's `Freshness` description says so, `contracts/openapi.yaml:7360`). Android's proposed cache-first explore read (roadmap P1-03; owner decision in AUDIT_REPORT section L.5) sends no request while `now` is before both `stale_after` (300 s for explore, `DISCOVERY_MAX_AGE`) and the earliest `valid_until` of the crowd conditions embedded in the response.
  - What `CrowdCondition.valid_until` means, which the contract does not describe. Android reads it as the provider data validity of that condition: `as_of` + `crowd_condition_validity_minutes` (60 by default, `backend/app/core/config.py:74`, `crowds/engine.py:186, 257, 274`) for `estimated` and `unavailable`, and the source's `valid_for_minutes` (5 to 240) for `observed` (`crowds/router.py:417`).
  - Which applies when they disagree: the embedded `valid_until` or the envelope. Android draws a crowd level only while `valid_until` is present and `now <= valid_until` (roadmap P1-02), even inside the envelope. Please keep sending `valid_until` on every usable condition (today `conditions_for` turns a null or past `valid_until` into `unavailable`, `backend/app/domains/crowds/engine.py:316`).
  - Whether any status may be called "live" or "verified live". The contract has no such notion (AUDIT_REPORT section L.1 row 7).
  - Until `DestinationDetail` has `freshness`, Android keeps refreshing destination details on every open (roadmap P2-16 waits for this item).
  - The crowd endpoints (`conditions`, `heatmap`, `quiet-nearby`) have a 120 s response envelope (`CROWD_MAX_AGE`, `backend/app/domains/crowds/router.py:47`). That is not crowd validity: embedded conditions carry their own `valid_until` (60 minutes by default, `engine.py:186`). Revision 2 of this document mixed the two up (review C1).
  - Android does not change any backend freshness value and hardcodes none of them. It reads `stale_after` and `valid_until` from each response, so a change of value needs no app change. A change of meaning does, so please announce it.
  - Android's provisional assumptions A1 to A6 (AUDIT_REPORT section L.5) must be reconciled with the backend handoff `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` once it is in the checkout. In particular, Android shows no "Live" label because no live-data recency threshold exists. If the backend defines one (a field or a documented rule), Android can add it.
- Document which fields of `public+` responses are personalised (theme ranking in explore and quiet-nearby, `my_vote`, `my_reactions`), so Android keeps per-user cache isolation correct. Android clears its whole cache on sign-out (ADR-A273).

### H-6 (Optional): HTTP caching
- Weak `ETag` on `GET /explore`, `GET /destinations/{id}`, `GET /plans`, `GET /support/contact`; `If-None-Match` → `304` with no body.
- `Cache-Control: private, max-age=<max_age_seconds>` matching `freshness`, and `Vary: Authorization` on `public+` responses.
- Android will store the `ETag` in its Room cache and will not use an OkHttp disk cache, because responses are personalised and bearer-authenticated (roadmap P3-03).

### H-7 (No change needed): authentication
- Android sends the bearer token on `public+` endpoints and never on image URLs.
- Token refresh is single-flight on `401` with code `token_expired`; any other 401 code ends the session. Please keep `token_expired` as the only refreshable code.
- Keep `/auth/refresh` rate-limited per IP at ≥ 60/min (`backend/app/domains/auth/router.py:43`). A fan-out with an expired token causes one refresh per device, but several devices behind one carrier NAT share the limit.
- Android will stop waiting for the restore-time refresh after 3 s at cold start (roadmap P1-14). The `/auth/refresh` request itself is never cancelled: it finishes in the background and its result is applied, because the old refresh token is used up once sent. The backend sees one refresh per device, as today; it may complete after the app has already shown Explore.

### H-8 (Required as a rule): error envelope
Keep `{code, message, request_id, field_errors}` on every 4xx and 5xx, including 429 and 503. Return `503 <dependency>_not_configured` for provider outages, with `Retry-After`. Android serves its cached copy on 5xx and 429 and labels it as saved data.

### H-9 (Recommended if read limits are added): rate limits
Read endpoints have no limits today (`enforce` is used for writes, auth and support only). If read limits are added:
- key them per user when signed in, not only per IP (carrier NAT);
- size them for Android's post-fix budget of at most about 6 API calls per screen open, with bursts of about 10 on first launch (explore, quiet-nearby × 3, crowd-alerts, entitlements, profile, wishlist sync);
- always send `Retry-After`. Android does not retry automatically.

### H-10 (Question): request cancellation
Android cancels in-flight reads on area change, pull to refresh, debounced search and screen exit, so the server sees client disconnects mid-request. Please confirm read handlers have no side effects that depend on completing. `quiet_nearby` calls `await session.commit()` (`backend/app/domains/crowds/router.py`): what does it write, and is a disconnect before the commit safe?

### H-11 (Question): provider spend
Can `GET /destinations/{id}` or `GET /quiet-nearby` trigger paid provider calls (photos, crowd sources) on a cache miss? If so, H-1 also reduces provider spend, and Android keeps its 3-lookup bound even after H-1 as a safety limit for older servers.

---

## 4. Android compatibility strategy for unimplemented API changes

Android never depends on a field or endpoint before it ships in a published contract.

1. **Optional DTO fields with defaults.** New fields are added as `val primaryPhoto: PhotoDto? = null` and similar. `RovaJson` already has `ignoreUnknownKeys = true`, so a newer server never breaks an older app.
2. **Feature detection by field presence, not by version.** If the response contains `primary_photo` (even as an explicit `null`), Android skips the detail lookup for that alternative. If the field is absent (older server), the bounded, de-duplicated lookup from section 1.3 runs. For this, the DTO must distinguish "absent" from "explicit null". A nullable property cannot: kotlinx.serialization decodes an explicit `null` and a missing key to the same Kotlin `null`. Android will declare the property as a non-null `JsonElement` with a private sentinel default (for example a dedicated `JsonPrimitive` instance compared by identity), so a missing key keeps the sentinel and an explicit `null` decodes to `JsonNull`. This relies on `coerceInputValues = false` in `RovaJson` (`android/core/network/src/main/kotlin/com/rova/core/network/RovaJson.kt:24`), and Quiet Nearby responses are never cached or re-encoded (ADR-A270), so the sentinel never reaches storage. A custom serializer is the fallback. Tests cover both payloads. The mapper then produces `Photo?` plus a `photoFieldPresent` flag.
3. **Fallback kept.** The client-side lookup stays in the code as long as any supported server version lacks H-1.
4. **ETag only when present.** H-6 is used only when a response carries `ETag`; otherwise the current full-body path runs.
5. **Optional sizes.** `card_url` (H-13) is used only when present; otherwise `thumbnail_url`, then `url`.
6. **Contract discipline.** DTO fields are added only after the backend publishes the contract version. `android/contract/CONTRACT_PIN` is re-pinned in a separate Android change, and `:core:network` contract conformance tests run against the pinned version, so `verifyContractPin` stays authoritative.

## 5. Backward-compatibility rules Android relies on (H-12)

- Additive fields only. Never repurpose a field or change its meaning.
- New enum values are fine: Android maps unknown values to `UNKNOWN`, and treats unknown crowd as unavailable (never as quiet).
- Do not remove `primary_photo_url` until the minimum supported app version reads `primary_photo`.
- Publish every change as a new `contracts/openapi.yaml` version with its SHA-256 in `contracts/openapi.sha256`.

## 6. Coordination notes

- The working tree holds uncommitted backend and contract changes that are not Android's (`backend/app/demo/seed.py`, `backend/app/domains/auth/demo.py`, `backend/app/domains/creators/router.py`, `backend/app/domains/crowds/router.py`, `backend/tests/test_billing_creators.py`; `contracts/openapi.yaml` creator handle fields and `openapi.sha256`). None touches `QuietAlternative`. Android did not modify any of them.
- Android's own fixes that need no backend work: cache-first explore reads within `stale_after` and crowd validity (owner-approved, AUDIT_REPORT L.5), reuse of the explore feed by Quiet Nearby, the bounded Quiet Nearby lookup, the destination hero thumbnail, and the 3 s start-gate wait (roadmap P1-03, P1-05, P1-11, P1-14).
- Suggested order for the backend: H-1, then H-5 and H-14 as contract notes, then H-13, then the optional items.
- Short-query search optimization (the backend agent's next batch, `TASK_PHASE2.md` section 6; review P-10). What Android sends today: the search screen debounces input by 300 ms (`SearchViewModel.DEBOUNCE_MS`), trims it, sends nothing for queries shorter than 2 characters (`MIN_QUERY = 2`, `android/feature/search/src/main/kotlin/com/rova/feature/search/SearchViewModel.kt:148-149`), and a new query cancels the request in flight. No Android change depends on the backend optimization, and none is planned: `MIN_QUERY` and the debounce stay as they are, and the app keeps working with the current and the optimized server, as long as the response shape and contract stay compatible (section 5). If the optimization changes the contract (for example a new minimum length or a new error code for short queries), Android adopts it only after it is published and re-pinned (section 4.6).
- Handoff re-check (revision 5): `docs/handoff/KIRO_BACKEND_INTEGRATION_2026-12-29.md` is still absent in this checkout, so the freshness assumptions A1 to A6 (AUDIT_REPORT L.5) remain provisional and are reconciled when it appears.
