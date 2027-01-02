# Batch 2 and PR #23: how the migration chains combine

Checked 2027-01-02 on a disposable, never-pushed merge of Batch 2 (`d81faef`) with
`origin/backend/regional-destination-implementation` @ `44aecad`, PostgreSQL 16.10 + PostGIS 3.4. The scratch
worktree was removed afterwards. No Cloud 2 file or migration was edited on any branch.

## Heads

| Chain | Revisions | Head |
|---|---|---|
| Batch 2 | 0017 -> 0018 -> 0019 -> 0020 -> 0021 | `0021` |
| PR #23 | 0017 -> rd01 -> rd02 -> rd03 -> rd04 -> rd05 | `rd05` |

Combined without a further change, `alembic heads` reports both `0021` and `rd05`.

## Recommendation: add a merge revision when the second branch is integrated

```python
"""Merge the Batch 2 chain (0018-0021) and the regional destination chain (rd01-rd05). No schema change."""
revision = "mrg01"
down_revision = ("0021", "rd05")

def upgrade() -> None: pass
def downgrade() -> None: pass
```

It edits no published revision and works whichever chain a database already has. The alternative, re-pointing
`rd01` to `down_revision = "0021"` (rd01's own docstring anticipates this), gives one linear chain but is safe only if
no shared database has applied rd01-rd05. That is Cloud 2's file and Cloud 2's call.

## Tested with `mrg01`

One head; `upgrade head`; `downgrade 0017`; 0021 first then head; rd05 first then head; `downgrade base`; `upgrade
head`; `alembic check` clean. The populated synthetic 0017 test passed (with its head constant set to `mrg01`).

## Other work needed at combination time

1. **`domains/engagement/router.py` conflicts** (PR #23 against the 0.14.0 baseline). Keep
   `publication.recommendable()` and the line `~user_has_status(FootprintRow.user_id, *DELETION_STATES)` in the
   community query. For `_history_summaries`, the tested resolution takes PR #23's `base_query(public=False)` and
   also keeps the baseline's `is_hidden_gem=False, boundary_type="none"`; drop the then-unused imports.
2. **Behaviour conflict to decide (not from Batch 2).** The baseline (FINDING-1001) shows a summary for an inactive
   destination in the wishlist; PR #23 expects `destination: null` for a withdrawn one and does not use the history
   summary there. With the resolution above,
   `test_publication_paths.py::test_user_relationships_survive_withdrawal` fails. Owner / Cloud 2 decision.
3. **Contract.** Both change the OpenAPI. The combined contract differs from 0.15.0, so publish it as 0.16.0,
   regenerate the checksum, `API_ROUTES.md` and the fixtures. PR #23 changes the Quiet Nearby reason text
   (fixtures 01 and 02), so add those two names to the allowed differences in
   `test_unrelated_0_14_0_responses_are_unchanged`.
4. **Head constants in tests**: `test_batch1_migrations.py` (also conflicts textually with the `rdi-*` branches),
   `HEAD` in `test_batch2_migrations.py`, and `test_rdi_shared_interfaces.py` (asserts 0018 is unused).

## Result of the focused run on the combination

334 tests: 324 passed, 10 failed, all explained above: 7 head assertions in `test_batch1_migrations.py`/
`test_batch2_migrations.py` (the latter was a test comparing whole rows, since fixed; it passes), 1 rd head
assertion, 1 contract fixture drift (item 3) and 1 wishlist behaviour conflict (item 2). The full suite was not run
on the combination.

`rdi-b3c-reassign-integration` and `rdi-cloud1-reassign-integration` were checked with `git merge-tree` only: they
conflict with Batch 2 in `test_batch1_migrations.py` and `contracts/openapi.sha256`.

## Resolution on `integration/backend-0.16.0`

Applied as recommended: `mrg01` (`20270102_mrg01_merge_batch2_regional.py`), single head. Item 1 as described. Item 2
decided by the owner: a withdrawn or deactivated destination stays saved with the historical summary and
`destination_available: false` (the test now expects that). Item 3: contract 0.16.0 with new fixtures
`android_contract_0_16_0/`; 0.15.0 and 0.14.0 are frozen. Item 4: head constants updated, and
`tests/test_combined_migrations.py` covers 0017, 0021 and rd05 to head. Summary:
`ANDROID_INTEGRATION_HANDOFF_0_16_0.md` and `INTEGRATION_0_16_0_FINDING_STATUS.json`.
