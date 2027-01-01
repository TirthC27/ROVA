"""Lane C (spec 19-22): geography, boundaries, geofence readiness, duplicates, parent-child.

Set-based PostGIS work over the whole catalogue, which is only read. Results go to tables in `schema`
(validate it with guard.check_schema). `build` runs once per run, before per-record processing, and must be
restartable: a completed country/step is not recomputed for the same rule version. Candidate generation is global
(cross-border pairs included) and bounded; `countries` limits the records assessed, not the neighbours seen.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from app.domains.discovery.venues.global_processing.results import SpatialResult


async def build(
    engine: AsyncEngine, schema: str, countries: Sequence[str] | None = None, progress: Callable[[str], None] = print
) -> dict:
    """Compute and store all spatial results. Returns JSON-safe statistics (candidate pair volume, timings,
    failed steps). Commits its own transactions."""
    raise NotImplementedError


async def load(conn: AsyncConnection, schema: str, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, SpatialResult]:
    """Results of these destinations, with GEOGRAPHY, BOUNDARY, DUPLICATE and PARENT_CHILD assessments for each."""
    raise NotImplementedError


def export_rows(conn: AsyncConnection, schema: str, dataset: str) -> AsyncIterator[dict]:
    """Rows of one of schema.GLOBAL_DATASETS in a stable order."""
    raise NotImplementedError
