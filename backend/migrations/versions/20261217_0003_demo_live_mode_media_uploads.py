"""Demo/live mode markers, simulated-source flag, demo auth/billing providers, user photo uploads, footprint flags.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-17 13:28:18.465666
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "deployment_marker",
        sa.Column("id", sa.SmallInteger(), nullable=False),
        sa.Column("mode", sa.String(length=8), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("mode in ('demo','live')", name=op.f("ck_deployment_marker_mode")),
        sa.CheckConstraint("id = 1", name=op.f("ck_deployment_marker_singleton")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_deployment_marker")),
    )
    op.create_table(
        "media_uploads",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("owner_user_id", sa.UUID(), nullable=False),
        sa.Column("purpose", sa.String(length=16), nullable=False),
        sa.Column("storage_key", sa.String(length=300), nullable=False),
        sa.Column("content_type", sa.String(length=32), nullable=False),
        sa.Column("width", sa.Integer(), nullable=False),
        sa.Column("height", sa.Integer(), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending_review", nullable=False),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewer_user_id", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint("content_type in ('image/jpeg','image/webp')", name=op.f("ck_media_uploads_content_type")),
        sa.CheckConstraint("purpose in ('footprint','local_awareness')", name=op.f("ck_media_uploads_purpose")),
        sa.CheckConstraint(
            "status in ('pending_review','approved','rejected','removed')", name=op.f("ck_media_uploads_status")
        ),
        sa.ForeignKeyConstraint(
            ["owner_user_id"], ["users.id"], name=op.f("fk_media_uploads_owner_user_id_users"), ondelete="CASCADE"
        ),
        sa.ForeignKeyConstraint(
            ["reviewer_user_id"],
            ["users.id"],
            name=op.f("fk_media_uploads_reviewer_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_media_uploads")),
        sa.UniqueConstraint("storage_key", name=op.f("uq_media_uploads_storage_key")),
    )
    op.create_index(
        "ix_media_pending",
        "media_uploads",
        ["created_at"],
        unique=False,
        postgresql_where=sa.text("status = 'pending_review'"),
    )
    op.create_index(op.f("ix_media_uploads_owner_user_id"), "media_uploads", ["owner_user_id"], unique=False)
    op.create_table(
        "footprint_flags",
        sa.Column("footprint_id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("reason", sa.String(length=24), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.CheckConstraint(
            "reason in ('inaccurate','offensive','spam','personal_info','inappropriate_photo','other')",
            name=op.f("ck_footprint_flags_reason"),
        ),
        sa.ForeignKeyConstraint(
            ["footprint_id"],
            ["footprints.id"],
            name=op.f("fk_footprint_flags_footprint_id_footprints"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_footprint_flags_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("footprint_id", "user_id", name=op.f("pk_footprint_flags")),
    )
    op.add_column(
        "data_sources", sa.Column("is_simulated", sa.Boolean(), server_default=sa.text("false"), nullable=False)
    )
    op.add_column("footprints", sa.Column("photo_upload_id", sa.UUID(), nullable=True))
    op.add_column("footprints", sa.Column("flag_count", sa.Integer(), server_default="0", nullable=False))
    op.alter_column(
        "footprints",
        "moderation_status",
        existing_type=sa.VARCHAR(length=16),
        type_=sa.String(length=24),
        existing_nullable=False,
        existing_server_default=sa.text("'visible'::character varying"),
    )
    op.create_foreign_key(
        op.f("fk_footprints_photo_upload_id_media_uploads"),
        "footprints",
        "media_uploads",
        ["photo_upload_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_column("footprints", "photo_key")
    op.add_column("local_awareness_reports", sa.Column("photo_upload_id", sa.UUID(), nullable=True))
    op.alter_column(
        "local_awareness_reports",
        "status",
        existing_type=sa.VARCHAR(length=16),
        type_=sa.String(length=24),
        existing_nullable=False,
        existing_server_default=sa.text("'published'::character varying"),
    )
    op.create_foreign_key(
        op.f("fk_local_awareness_reports_photo_upload_id_media_uploads"),
        "local_awareness_reports",
        "media_uploads",
        ["photo_upload_id"],
        ["id"],
        ondelete="SET NULL",
    )
    op.drop_column("local_awareness_reports", "photo_key")

    # Providers: 'demo' is accepted by the schema, but only demo-mode code paths can create such rows, and the
    # live startup check refuses to run against a database containing any (scripts/verify_no_demo_data.py).
    op.drop_constraint(op.f("ck_auth_identities_provider"), "auth_identities", type_="check")
    op.create_check_constraint("provider", "auth_identities", "provider in ('google','demo')")
    op.drop_constraint(op.f("ck_plan_provider_products_provider"), "plan_provider_products", type_="check")
    op.create_check_constraint("provider", "plan_provider_products", "provider in ('google_play','demo')")
    op.create_check_constraint("provider", "purchases", "provider in ('google_play','demo')")
    op.drop_constraint(op.f("ck_local_awareness_flags_reason"), "local_awareness_flags", type_="check")
    op.create_check_constraint(
        "reason",
        "local_awareness_flags",
        "reason in ('inaccurate','outdated','offensive','spam','personal_info','inappropriate_photo','other')",
    )


def downgrade() -> None:
    op.execute("DELETE FROM local_awareness_flags WHERE reason = 'inappropriate_photo'")
    op.drop_constraint(op.f("ck_local_awareness_flags_reason"), "local_awareness_flags", type_="check")
    op.create_check_constraint(
        "reason",
        "local_awareness_flags",
        "reason in ('inaccurate','outdated','offensive','spam','personal_info','other')",
    )
    op.drop_constraint(op.f("ck_purchases_provider"), "purchases", type_="check")
    op.execute("DELETE FROM plan_provider_products WHERE provider = 'demo'")
    op.drop_constraint(op.f("ck_plan_provider_products_provider"), "plan_provider_products", type_="check")
    op.create_check_constraint("provider", "plan_provider_products", "provider in ('google_play')")
    op.execute("DELETE FROM users WHERE id IN (SELECT user_id FROM auth_identities WHERE provider = 'demo')")
    op.drop_constraint(op.f("ck_auth_identities_provider"), "auth_identities", type_="check")
    op.create_check_constraint("provider", "auth_identities", "provider in ('google')")
    op.add_column(
        "local_awareness_reports", sa.Column("photo_key", sa.VARCHAR(length=300), autoincrement=False, nullable=True)
    )
    op.drop_constraint(
        op.f("fk_local_awareness_reports_photo_upload_id_media_uploads"), "local_awareness_reports", type_="foreignkey"
    )
    op.alter_column(
        "local_awareness_reports",
        "status",
        existing_type=sa.String(length=24),
        type_=sa.VARCHAR(length=16),
        existing_nullable=False,
        existing_server_default=sa.text("'published'::character varying"),
    )
    op.drop_column("local_awareness_reports", "photo_upload_id")
    op.add_column("footprints", sa.Column("photo_key", sa.VARCHAR(length=300), autoincrement=False, nullable=True))
    op.drop_constraint(op.f("fk_footprints_photo_upload_id_media_uploads"), "footprints", type_="foreignkey")
    op.alter_column(
        "footprints",
        "moderation_status",
        existing_type=sa.String(length=24),
        type_=sa.VARCHAR(length=16),
        existing_nullable=False,
        existing_server_default=sa.text("'visible'::character varying"),
    )
    op.drop_column("footprints", "flag_count")
    op.drop_column("footprints", "photo_upload_id")
    op.drop_column("data_sources", "is_simulated")
    op.drop_table("footprint_flags")
    op.drop_index(op.f("ix_media_uploads_owner_user_id"), table_name="media_uploads")
    op.drop_index("ix_media_pending", table_name="media_uploads", postgresql_where=sa.text("status = 'pending_review'"))
    op.drop_table("media_uploads")
    op.drop_table("deployment_marker")
