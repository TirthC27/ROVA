# Contract coordination (Android → Kiro Cloud)

Owner: Kiro Local. This file lists everything Android needs from the canonical contract that the baseline does not yet define or confirm. Android never publishes a competing contract. The temporary draft at `android/contract/openapi.android-draft.yaml` exists only so Android development is not blocked. It will be replaced by `contracts/openapi.yaml` when Kiro Cloud publishes it.

## Contract source and pin

| Item | Value |
|---|---|
| Canonical contract | `contracts/openapi.yaml`. Not present on 2026-12-17. |
| Android draft | `android/contract/openapi.android-draft.yaml`, version `0.1.0-android-draft`, `x-status: android-draft-pending-kiro-cloud` |
| Pin file | `android/contract/CONTRACT_PIN` (source, version, SHA-256) |
| Synchronized with Kiro Cloud? | **No.** Never claim synchronization until both sides confirm the same SHA-256. |

## Switch-over procedure when the canonical contract appears

1. Copy nothing. Point the pin at `../contracts/openapi.yaml` and record its version and SHA-256.
2. Run the conformance test (`:core:network:testDebugUnitTest`) and the draft-vs-canonical diff (Task 33).
3. Fix the Android DTOs and services to match the canonical document. Do not ask Kiro Cloud to match the draft unless a field is required for an approved feature. If one is, record the request below.
4. Update `docs/INTEGRATION_MATRIX.md` and `docs/android/API_CONSUMPTION.md` in the same commit.

## Open requests and questions for Kiro Cloud

| ID | Topic | Android need | Status |
|---|---|---|---|
| CC-01 | Hidden Gems endpoint | The baseline has no hidden-gems path. Android proposes `GET /api/v1/hidden-gems` (Plus: HIDDEN_GEMS, cursor pagination, area filter), or a Plus-only section in `/explore`. | OPEN |
| CC-02 | Points wallet | The FP Wallet and Rewards references need balance and ledger data. Android proposes `GET /api/v1/me/points` with reasons FOOTPRINT_APPROVED (+1), REFERRAL_VERIFIED (+10), REVERSAL and ADJUSTMENT. | OPEN |
| CC-03 | Local Awareness quota | Android needs server-enforced `quota {limit, remaining, resets_at}`, `can_refresh`, `is_critical_safety` per item, `source {name, url}` and `as_of`. See `research/LOCAL_AWARENESS_REQUIREMENTS.md`. | OPEN |
| CC-04 | Trip Pass purchase semantics | How Play purchase quantity maps to days, the server-side minimum of 3 days, and validation and refund handling. See `research/BILLING_TRIP_PASS.md`. | OPEN |
| CC-05 | Offline entitlement policy | `offline_valid_until` on `/entitlements`, and how long Plus features (terrain packages, predictions cache) work offline. See `OFFLINE_ENTITLEMENT_POLICY.md`. | OPEN |
| CC-06 | Crowd percentage denominator | Android shows an occupancy percentage only when the server sends one with a meaningful denominator. For example, "68% less crowded" appears only if the server provides `relative_reduction_percent`. | OPEN |
| CC-07 | Notification read state | The baseline lists only `/notifications`. Android proposes `POST /api/v1/notifications/{id}/read` (idempotent). | OPEN |
| CC-08 | Map package format | The manifest `format` values Android supports, for example `pmtiles`. See `research/MAPS_DATA_EVALUATION.md`. | OPEN |
| CC-09 | Hidden Gems / Explore copy | Explore references show excluded "Local Experiences". The server must not return experience content in `/explore`. | OPEN |
