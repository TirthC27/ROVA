"""Lane A (spec 13): identity integrity. Reuse duplicates.identity_conflicts semantics."""

from __future__ import annotations

import uuid
from collections.abc import Sequence

from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.global_processing.records import InputRecord
from app.domains.discovery.venues.global_processing.results import IdentityResult


async def build(conn: AsyncConnection, schema: str) -> dict:
    """Catalogue-wide checks (source references claimed twice, orphaned mappings) stored in `schema`."""
    raise NotImplementedError


async def load(conn: AsyncConnection, schema: str, records: Sequence[InputRecord]) -> dict[uuid.UUID, IdentityResult]:
    """One IDENTITY assessment at least per record."""
    raise NotImplementedError
