"""Allow a checksummed routing graph alongside a regional basemap."""

from alembic import op

revision = "0007"
down_revision = "0006"


def roles(extra: str) -> None:
    op.drop_constraint(op.f("ck_map_package_assets_role"), "map_package_assets", type_="check")
    op.create_check_constraint("role", "map_package_assets", f"role in ('tiles','style','glyphs','sprite'{extra})")


def upgrade() -> None:
    roles(",'routing','relief'")


def downgrade() -> None:
    roles("")
