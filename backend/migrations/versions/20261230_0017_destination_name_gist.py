"""GiST trigram index for nearest-by-similarity name search (batch 3, ADR-B042).

`ix_destinations_name_trgm_gist` with `gist_trgm_ops(siglen=32)` lets search for 3-5 characters return the top results
with an index-ordered KNN scan (`ORDER BY (lower(name) || ' ') <-> q`) instead of computing similarity for every trigram
candidate. The indexed expression has a trailing space: pg_trgm pads words with spaces, so similarity and `%` are
identical to those of lower(name) (checked on the full catalogue), but only the KNN query can use this index. Without
that, the planner also chose GiST for queries where the GIN bitmap is faster (longer queries, prefix matching).

Built with CREATE INDEX CONCURRENTLY, so reads and writes continue during the build (measured on the 1.2 M-venue
catalogue: about 15 s, 131 MB). An interrupted concurrent build leaves an INVALID index; re-running the upgrade drops it
and builds again. Downgrade drops the index concurrently.
"""

from alembic import op

revision = "0017"
down_revision = "0016"

NAME = "ix_destinations_name_trgm_gist"


def upgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(
            f"""
            DO $$ BEGIN
              IF EXISTS (SELECT 1 FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid
                         WHERE c.relname = '{NAME}' AND NOT i.indisvalid) THEN
                EXECUTE 'DROP INDEX {NAME}';
              END IF;
            END $$
            """  # noqa: S608 - constant index name
        )
        op.execute(
            f"CREATE INDEX CONCURRENTLY IF NOT EXISTS {NAME} ON destinations "
            "USING gist ((lower((name)::text) || ' ') gist_trgm_ops (siglen = 32))"
        )


def downgrade() -> None:
    with op.get_context().autocommit_block():
        op.execute(f"DROP INDEX CONCURRENTLY IF EXISTS {NAME}")
