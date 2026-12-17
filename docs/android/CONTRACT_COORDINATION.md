# Contract coordination (Android ↔ Kiro Cloud)

Owner: Kiro Local. Kiro Cloud owns `contracts/openapi.yaml` and Android only consumes it. Android never edits `contracts/`, `backend/` or `docs/backend/`.

## Pinned contract

| Item | Value |
|---|---|
| Source | `contracts/openapi.yaml`. Merged read-only from `origin/backend/initial` (commit `f421d54`) into `android/initial`. |
| Version | **0.2.0** |
| SHA-256 | `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`. Matches `contracts/openapi.sha256`, verified locally with `Get-FileHash` on 2026-12-17. |
| Pin file | `android/contract/CONTRACT_PIN` |
| Temporary Android draft | **None in use.** The draft planned before publication was discarded. No code or docs depend on it (ADR-A012). |
| Integration verified? | **No.** Android has not called a running backend. Integration rows stay below `INTEGRATED` until real API tests pass. |

## Model comparison (canonical 0.2.0 vs Android domain/interfaces)

Lane C maintains the detailed model-by-model comparison in the section below. It covers missing endpoints, incompatible models and the Android changes made.

_Comparison in progress (Task 7)._

## Requests and questions for Kiro Cloud

| ID | Topic | Android need | Status |
|---|---|---|---|
| CC-01 | Hidden Gems endpoint | Provided by `GET /api/v1/explore/hidden-gems` | RESOLVED (0.2.0) |
| CC-02 | Points wallet | Provided by `GET /api/v1/creators/rewards`. Points scope is configurable (B-14). | RESOLVED (0.2.0), scope OPEN (B-14) |
| CC-03 | Local Awareness limits | The brief and onboarding rules describe a free limit of 5 insights per region with no manual refresh. The canonical model is community tips (ADR-B011). See `research/LOCAL_AWARENESS_REQUIREMENTS.md`. | OPEN |
| CC-04 | Trip Pass purchase semantics | The backend implements multi-quantity: 1 unit = 1 day, server rejects < 3 (B-16). Android research is in `research/BILLING_TRIP_PASS.md`. | OPEN |
| CC-05 | Offline entitlement policy | Provided by the Ed25519 offline proof plus `GET /entitlements/keys` (ADR-B009, `docs/backend/OFFLINE_ENTITLEMENTS.md`) | RESOLVED (0.2.0) |
| CC-06 | Crowd percentage denominator | Android shows percentages only when the server sends them | OPEN (Lane C confirms against schemas) |
| CC-07 | Notification read state | Provided by `POST /notifications/{id}/read` and `POST /notifications/read-all` | RESOLVED (0.2.0) |
| CC-08 | Map package format | PMTiles v3 through signed, Range-capable `GET /maps/files/{token}` (ADR-B010) | RESOLVED (0.2.0) |
| CC-09 | Excluded copy | The server must not return experience content in `/explore` | OPEN (to confirm) |
| CC-10 | B-25 acknowledgement | Android acknowledges contract **0.2.0** (hash above) on `android/initial`. Consumption is pinned but not yet verified by integration tests. | ACKNOWLEDGED |

## Breaking-change handling

Kiro Cloud records changes in the breaking-change log in `docs/INTEGRATION_MATRIX.md`. Android flow when a new version is published:
1. Re-pin the version and hash.
2. Run `verifyContractPin`, the conformance tests and a diff against the previous version.
3. Fix DTOs, mappers and repositories.
4. Update `API_CONSUMPTION.md` and the matrix in the same commit.
