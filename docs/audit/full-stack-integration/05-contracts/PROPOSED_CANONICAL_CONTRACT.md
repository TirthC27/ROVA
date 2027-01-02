# Proposed canonical contract (Agent E, Phase 2; documentation only)

Nothing here was implemented. It proposes rules and additive changes for Workflow 3. Every proposal keeps the current behaviour of app 0.11.0 working. Where a product decision is needed, it says so.

## 1. Source of truth and versioning

1. **Generated contract stays canonical.** `contracts/openapi.yaml` remains generated from the backend (`scripts/export_openapi.py`). The Android `CONTRACT_PIN` keeps enforcing it. This arrangement already holds at `21b66d1` (TEST-2505, TEST-2500), so it is kept.
2. **Version policy.**
   - Within 0.x, a minor version may only add optional fields, enum values and operations.
   - Removing, renaming, or changing type or nullability needs a new major version and a dual-serving period.
   - Android already tolerates additions: `ignoreUnknownKeys` keeps new fields from failing, and `WireEnum` maps new values to UNKNOWN.
3. **Runtime check.** On start-up the app compares `GET /environment.contract_version` (major.minor) with its pin. If they are incompatible, it shows an "update required" state (FINDING-2506).
4. **Branch reconciliation before Workflow 3.** The open branches carry 0.12.0 and 0.13.0. Merge them in one order and regenerate the contract once. Then re-pin Android in the same change (CONTRACT_DRIFT.md section 4).

## 2. Conventions to state explicitly in the contract description

| Rule | Status today | Proposal |
|---|---|---|
| Every declared response field is always present; optional fields are null, never omitted | True (Pydantic, verified) | State it. Android relies on it because `explicitNulls=true` and required fields have no Kotlin default |
| Timestamps are UTC ISO 8601 with `Z`; dates are `YYYY-MM-DD`; local times are `HH:MM` with a `timezone` field | True (0 unparseable in 95 payloads) | State it, and declare `format: date-time` or `date` everywhere |
| URLs are absolute `https://` and fetchable without a token, except pending photos for their owner | Depends on configuration (FINDING-2502); pending photos need a token (FINDING-512) | State it. Validate `api_base_url` in live mode. Decide how owners fetch pending photos: a signed URL, or Coil with a token |
| Cursors are opaque; `next_cursor` null ends the list; a malformed cursor is 400 `invalid_cursor` | Page 2 is 500 on 4 lists (FINDING-1000); some malformed cursors give 500 (FINDING-1013) | Fix, then add one round-trip contract test per paginated operation |
| Distances in metres; coordinates `{lat, lon}` WGS84; bbox `min_lon,min_lat,max_lon,max_lat` | True | Keep. Document what `distance_m` is measured from on each operation (FINDING-1029) |
| Errors: always `ErrorResponse{code,message,request_id,field_errors}`; every code listed per operation | Envelope true; declarations incomplete (FINDING-1020) | Declare the codes; drop `HTTPValidationError` from the document |
| Optional sign-in operations | Documented as bearer-required (FINDING-2507) | `security: [{BearerAuth: []}, {}]` |

## 3. Crowd condition rules (normative text to add to `CrowdCondition`)

1. `status = unavailable` if and only if `level = null`. This already holds in the DB check `level_iff_available`.
2. `status ≠ unavailable` implies `valid_until` is non-null and later than `as_of`. A client must treat a condition without `valid_until` as unavailable (FINDING-2503, FINDING-514).
3. `estimated_visitors` is non-null only for `status = observed` with `basis = authorized_source`. This already holds in the DB check `estimate_only_observed`.
4. `typical` appears only with `status = unavailable`. It is a usual pattern and must not be shown as current after `typical.valid_until`.
5. `relative_busyness` is venue-relative and comes only from `basis = provider_live`. It must not be compared between venues or shown as a count.
6. Any `QuietAlternative.verification = verified_quieter` must compare like with like: the same basis family, or a documented normalisation. This is a product and methodology decision (FINDING-1004).

## 4. Additive field and operation changes (proposed for 0.12+)

| Change | Why | Compatibility | Findings |
|---|---|---|---|
| `QuietAlternative.primary_photo: Photo \| null` (keep `primary_photo_url` and deprecate it) | Credited photos without a detail fan-out | Additive; already on `[not in snapshot: origin/backend/perf-batch2]` | FINDING-2500, FINDING-523 |
| `GET /local-awareness/{report_id}`, `GET /footprints/{footprint_id}` (community view) | Deep links and notifications on cold start | Additive operations | FINDING-526 |
| `required_policy_version` per consent purpose in `Me.consents` (or `GET /me/consents/requirements`) | Consent tied to an approved text | Additive; **product owner must publish texts and versions** | FINDING-503 |
| Optional `code` carried by Android `NotFound` and `SessionExpired` (client-side) | Distinct messages for `invalid_referral_code` and `account_suspended` | Client-only | FINDING-2504 |
| `format: uri` on URL fields | Documents the absolute-URL rule | Documentation | FINDING-2502 |

## 5. Decisions that are not Agent E's to make

- **Seeded content:** whether community content gets public profiles and posts (FINDING-508, FINDING-1015, FINDING-2008). This changes the contract substantially and is a product decision.
- **Policy versions:** the consent and disclosure policy texts and their version identifiers (FINDING-503, FINDING-537).
- **Quieter-than claims:** whether `verified_quieter` may compare an authorized-source observation with a contributor-sample estimate (FINDING-1004).

## 6. Contract tests to make permanent (Workflow 3 / CI)

These are the TEST-2502 to TEST-2508 harnesses, reworked into repository tests. That work belongs to the implementation workflows, not this audit.

1. **Backend capture to fixtures:** the backend writes canonical response fixtures for every app-facing operation, covering every crowd state and every documented error code.
2. **Android decode:** Android `:core:network` decodes those fixtures with `RovaJson` and runs the mappers. This is the same check as `BackendPayloadDecodeTest`.
3. **Android requests to backend validation:** Android records its encoded requests, and a backend test validates them against the request models (TEST-2504).
4. **Cursor round trip:** follow `next_cursor` to the end on every paginated operation.
5. **Crowd invariants:** the rules in section 3, tested on both sides.
