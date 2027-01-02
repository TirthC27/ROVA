"""Lane C (spec 19-22): geography, boundaries, geofence readiness, duplicates, parent-child.

Set-based PostGIS work over the whole catalogue, which is only read. Results go to tables in `schema`
(validate it with guard.check_schema). `build` runs once per run, before per-record processing, and is
restartable: a completed step or batch is not recomputed for the same rules, code, catalogue and countries.
Candidate generation is global (cross-border pairs included) and bounded; `countries` limits the records assessed,
not the neighbours seen.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence

from sqlalchemy.ext.asyncio import AsyncEngine

from app.domains.discovery.venues.global_processing.spatial.build import Builder
from app.domains.discovery.venues.global_processing.spatial.results import export_rows, load

__all__ = ["build", "export_rows", "load"]


async def build(
    engine: AsyncEngine, schema: str, countries: Sequence[str] | None = None, progress: Callable[[str], None] = print
) -> dict:
    """Compute and store all spatial results. Returns JSON-safe statistics (candidate pair volume, timings).
    Commits its own transactions. A failed step raises; a rerun resumes after the last commit."""
    return await Builder(engine, schema, countries, progress).run()
