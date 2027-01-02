# Batch 1 follow-up: photo lock order, cleanup query, removed-photo moderation

These are three targeted corrections on `backend/stabilisation-integration-batch1` (PR #21). No migration, contract or Android change was needed, and the migration head stays 0017.

## 1. Deadlock between deleting a rewarded footprint and reusing its photo (confirmed, fixed)

- **Cause:**
  - `delete_footprint` reversed the footprint's creator point first, which locks `users` FOR UPDATE in `points.reverse`. It then discarded the photo, which locks `media_uploads` FOR UPDATE in `media.discard`.
  - Creating a footprint with the same photo takes the locks the other way round. `media.claim_for` share-locks the photo, then the INSERT's `user_id` foreign key takes KEY SHARE on the same user row.
- **Reproduced:** `tests/test_batch1_concurrency.py` drives that interleaving with two real database sessions. Before the fix, PostgreSQL logged `deadlock detected`: the delete waited on the `media_uploads` FOR UPDATE, and the insert waited on the user row. The delete request returned **503 `database_unavailable`**. That reply is retry-safe but mislabelled, and no data was damaged.
- **Fix** (`backend/app/domains/engagement/router.py`, `delete_footprint`): discard the photo before reversing points. The lock order is now footprint → photo → user, consistent with the create path. After the fix:
  - the delete waits for the creating transaction to commit;
  - it then sees the new reference, keeps the photo, and reverses the point exactly once;
  - the test passes, with no new deadlock in the server log.
- **Other paths:** the other `discard` callers (photo replacement in `update_footprint`, tip deletion in `local_awareness.py`) take no user-row lock, so they need no change.

## 2. Unindexed photo-reference check in `media.discard` (measured; fixed without a migration)

- **Query:** `discard` checks for other posts using the photo with `WHERE photo_upload_id = :id AND id <> :post`. Neither `footprints.photo_upload_id` nor `local_awareness_reports.photo_upload_id` is indexed, and the check runs while the upload row is locked FOR UPDATE.
- **Synthetic data** (PostgreSQL 16.10 / PostGIS 3.4, disposable database, `analyze` run):
  - 50,000 users;
  - 502,990 footprints (152,920 with a photo, including one creator with 3,000);
  - 100,000 tips.
- **Results** (`EXPLAIN (ANALYZE, BUFFERS)`, second run, warm cache):

| Query | Plan | Execution time | Buffers |
|---|---|---|---|
| Footprints, current | Parallel Seq Scan, 502,990 rows filtered | 21.2 ms (23.2 ms cold) | ~10,000 |
| Tips, current | Seq Scan, 100,000 rows filtered | 11.7 ms | 2,128 |
| Footprints, `AND user_id = owner` (typical user) | Index Scan `ix_footprints_user_id` | 0.02 ms | 13 |
| Tips, `AND author_user_id = owner` | Index Scan `ix_local_awareness_reports_author_user_id` | 0.01 ms | 5 |
| Footprints, owner filter, heavy creator (3,000 rows) | Bitmap Index Scan `ix_footprints_user_id` | 0.36 ms | 70 |

- **Decision:** a new `photo_upload_id` index is not justified. Only the owner can attach an upload (`claim_for` checks `owner_user_id`), so every other reference is the owner's own post, and the existing user indexes answer the check. `discard` now filters on the owner.
  - The cost is bounded by the owner's own post count, not by table size.
  - No migration 0018 was added.
  - The shared-photo tests (same photo on two of the owner's posts) still pass.
- **Reproduce:** the SQL lives in `.agents/tasks/rova-backend-batch1/run/explain/seed.sql` and `explain.sql` (local run directory, not committed), with the output in `explain_output.txt`.

## 3. Moderation cannot resurrect a removed photo (implemented)

- **Owner direction:** permanently deleted media must never be restored through moderation, and rejection stays separate from deletion.
- **Change** (`backend/app/domains/admin/router.py`, `moderate_media`): for a photo in `removed`:
  - `approve` and `reject` now return **409 `photo_removed`**. 409 is already declared for this operation, so the contract is unchanged at 0.14.0 (`a7aabd87…cb8b`).
  - Repeating `remove` returns 200 and changes nothing.
- **Rejection:** unchanged. A rejected photo keeps its file and can be approved again.
- **Tests:** `test_moderation_cannot_resurrect_a_permanently_deleted_photo` fails without the change. `test_moderation_rejection_stays_reversible_and_separate_from_deletion` passes. A removed photo stays unservable, and `claim_for` still refuses it (422 `photo_unavailable`).
- **Not changed:** an admin `remove` still leaves the file on disk, and `removed` is now terminal for it too. Physical cleanup of admin-removed files waits on the retention decision already listed for FINDING-1501.

## Test results (run on the working tree before this commit)

All commands were run from `backend/` through the Batch 1 disposable PostgreSQL wrapper:

| Check | Result |
|---|---|
| `python -m pytest -q -p no:cacheprovider -rs` | **744 passed, 0 failed, 5 skipped** (restored catalogue not available), 2 deselected. The previous run had 741; +3 new tests. |
| `python -m pytest -q -m perf` | 1 passed |
| `ruff check` and `ruff format --check` (`app tests scripts migrations`) | clean |
| `python scripts/export_openapi.py --check` | up to date: 0.14.0, `a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b` |
| `python scripts/gen_api_docs.py --check` | up to date |
| `alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check` | passed |

Paid providers stayed faked, and no credits were used.
