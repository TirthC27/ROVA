# PR stack review: #11 → #13 → #14 → batch 3 (2026-12-30)

Independent review by the backend lane, in addition to CI. Copilot could not review #11, #13 or #14 (reviewer quota),
so passing CI is the only automated check on those PRs. PR #12 (audit, docs only) is separate; its four review
findings were corrected and resolved.

## 1. Stack and merge order

| Order | PR / branch | Base | Contract | Migrations | CI |
|---:|---|---|---|---|---|
| 1 | #11 `fix/sprint4-5-validation-defects` | `main` | 0.12.0 (Android pin updated in the same PR) | 0014 | passing |
| 2 | #13 `backend/p0-connection-lifecycle` | #11 | unchanged | 0015 | passing |
| 3 | #14 `backend/perf-batch2` | #13 | 0.13.0 | 0016 | passing |
| 4 | batch 3 `backend/perf-batch3` (this PR) | #14 | 0.14.0 | 0017, 0016 amended | see PR |
| — | #12 `docs/backend-architecture-audit` | `main` | — | — | passing |

**Contract and Android CI.** `android/contract/CONTRACT_PIN` pins the SHA-256 of `contracts/openapi.yaml`;
`verifyContractPin` fails the Android build when they differ. There is no Android CI job (DEF-16), so the failure
appears in Kiro Local's build. Recommended sequence:

1. Merge #11 (its pin update to 0.12.0 is in the same PR, so the Android build stays green).
2. Merge #13 (no contract change).
3. Merge #14 and batch 3 **together**, in that order, then Kiro Local updates the pin once to **0.14.0**
   (`a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b`). Between #14 and the pin update, an Android
   build fails only at `verifyContractPin`; the running app is unaffected (`ignoreUnknownKeys`).
4. Deploy order when a host exists: database migrations, then server, then app.

Rebase note: merging #11 with a merge commit keeps #13's history valid; if #11 is squash-merged, #13, #14 and batch 3
must be rebased in order (no conflicts expected: each touches files on top of the previous head).

## 2. Sensitive areas reviewed

| Area | Code | Findings |
|---|---|---|
| Migrations 0014-0017 | `migrations/versions/` | 0014 additive. 0015 additive. **0016 was not re-runnable** after an interruption during its committed backfill (DDL committed, revision not stamped); fixed in batch 3 with `IF NOT EXISTS` / `OR REPLACE` and tested with `kill -9`. 0017 builds concurrently and recovers from an INVALID index. All round-trip and `alembic check` clean |
| Authentication | `core/deps.py` | One-statement session check keeps the same revocation, suspension and role checks; covered by the auth suite and a role test |
| Financial accounting | `besttime/credits.py`, `service.py` | Reservation under the advisory lock now also counts in-flight rows; `held()` race fix; `expire_stale` (PR #11) marks 10-minute-old reservations `unknown` and keeps their credits counted. No path releases a hold automatically. Budget check 15/15 at 1/2/4 workers; DEF-01 injection tests pass |
| Concurrency | single-flight, idempotency, trigger counters | Followers hold no transaction while waiting (probe test). Idempotency ends only a read-only transaction before taking its own connection: verified that every idempotent route performs its writes inside the handler, after that point. Trigger counters use the caller's connection in a savepoint |
| Admin reconciliation | `admin/router.py` | `holds` and `holds/{id}/resolve` require the admin role (403 test), resolution is bounded to 0..reserved and audited, and it refuses rows younger than 10 minutes (may still be in flight) |
| HTTP caching | `core/httpcache.py`, discovery router | Private + `Vary: Authorization` for detail; max-age bounded by crowd validity; non-JSON and Range responses untouched. Note: 304s do not save server CPU |
| Privacy | trigger counters, logs, metrics, search cache | Counter subjects are HMACs; metrics use route templates; slow-statement logs carry statement text only; the search cache holds query text in process memory for ≤ 10 min and never logs it |

## 3. Findings to track (none blocking)

| # | Severity | Finding | Status |
|---|---|---|---|
| R1 | Medium | 0016 not re-runnable after an interrupted backfill | Fixed in batch 3 |
| R2 | Low | Search ranking cache could reach ≈ 60 MB per worker (2,048 × 220 ids) | Fixed in batch 3 (≤ 50,000 ids ≈ 7 MB) |
| R3 | Low | `TimedPool` overrides SQLAlchemy's private `_do_get`; a SQLAlchemy upgrade could break pool metrics | Open: pinned 2.1.10; the metrics test fails if it breaks |
| R4 | Low | PR #11: presence events without `consent_generation` default to generation 1, so a client that never sends it has all events answered `stale` after a withdrawal and regrant | Accepted in PR #11 (Android sends it since `c1483b4`); keep in mind for any other client |
| R5 | Low | Shared circuit stays open until the oldest of the last 5 failures is older than 300 s, without a half-open probe from other processes | Accepted; matches the per-process behaviour |
| R6 | Info | ETag/304 runs the handler (body hash) | Documented |

## 4. Not reviewed in depth

PR #11's Android changes (Kiro Local's lane) and its validation harness scripts beyond their use in benchmarks.
