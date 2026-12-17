import asyncio

from alembic import context
from geoalchemy2 import alembic_helpers
from sqlalchemy.ext.asyncio import create_async_engine

import app.models  # noqa: F401  (registers all tables)
from app.core.config import get_settings
from app.core.db import Base

config = context.config
target_metadata = Base.metadata


OWN_TABLES = {t.name for t in target_metadata.tables.values()}


def include_name(name, type_, parent_names):  # noqa: ANN001
    if type_ == "schema":
        return name in (None, "public", "sensitive")
    return True


def include_object(obj, name, type_, reflected, compare_to):  # noqa: ANN001
    # Only ROVA's own tables are compared. Extension-owned tables (spatial_ref_sys, and the tiger geocoder /
    # topology tables that the postgis/postgis Docker image pre-installs) are ignored. Trade-off: autogenerate
    # will not propose dropping a table that was removed from the models; write such drops by hand.
    if reflected and compare_to is None:
        if type_ == "table" and name not in OWN_TABLES:
            return False
        if (
            type_ in ("index", "unique_constraint", "foreign_key_constraint")
            and getattr(getattr(obj, "table", None), "name", None) not in OWN_TABLES
        ):
            return False
    return alembic_helpers.include_object(obj, name, type_, reflected, compare_to)


def _configure(connection) -> None:  # noqa: ANN001
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        include_object=include_object,
        process_revision_directives=alembic_helpers.writer,
        render_item=alembic_helpers.render_item,
        compare_type=True,
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()


async def run_async() -> None:
    engine = create_async_engine(get_settings().database_url)
    async with engine.connect() as conn:
        await conn.run_sync(_configure)
    await engine.dispose()


if context.is_offline_mode():
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_async())
