"""Account lifecycle states (Batch 2): `users.status` also allows `pending_deletion` and `deleting`.

Downgrade turns accounts in either state into `suspended`, so none regains access under the older code. The deletion
request is not carried back: reconcile those accounts by hand before upgrading again."""

from alembic import op

revision = "0018"
down_revision = "0017"

CONSTRAINT = "ck_users_status"


def _replace(values: str) -> None:
    op.drop_constraint(op.f(CONSTRAINT), "users", type_="check")
    op.create_check_constraint(op.f(CONSTRAINT), "users", f"status in ({values})")


def upgrade() -> None:
    _replace("'active','suspended','pending_deletion','deleting'")


def downgrade() -> None:
    op.execute("UPDATE users SET status = 'suspended' WHERE status IN ('pending_deletion','deleting')")
    _replace("'active','suspended'")
