"""Which extracts a scheduled refresh processes, and in which order (`venue_ingest.py scheduled`).

An extract is due when it has no successful whole-extract run, when its countries' `refresh_days` have elapsed
since the last success, or when the last success used another rule set version or configuration digest.
Due extracts run smallest first (last known `source_bytes`; never-downloaded extracts last), so a limited
invocation (`--max-extracts`) finishes short jobs instead of starving them behind the largest extract.
"""

from __future__ import annotations

from datetime import datetime, timedelta

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.domains.discovery.models import VenueIngestionRun
from app.domains.discovery.venues.config import Registry


async def due_extracts(
    s: AsyncSession, reg: Registry, codes: list[str], rules_version: int, digest: str, now: datetime
) -> list[str]:
    """Due extract keys in registry order."""
    due: list[str] = []
    for ex in reg.extracts_for(codes):
        days = min(reg.countries[c].refresh_days for c in ex.countries if c in reg.countries)
        last = (
            await s.execute(
                select(VenueIngestionRun.finished_at, VenueIngestionRun.rules_version, VenueIngestionRun.stats)
                .where(
                    VenueIngestionRun.extract_key == ex.key,
                    VenueIngestionRun.region_key.is_(None),
                    VenueIngestionRun.status == "succeeded",
                )
                .order_by(VenueIngestionRun.finished_at.desc())
                .limit(1)
            )
        ).first()
        stale_rules = last is not None and (
            last[1] != rules_version or (last[2] or {}).get("rules_digest") not in (None, digest)
        )
        if last is None or stale_rules or now - last[0] >= timedelta(days=days):
            due.append(ex.key)
    return due


async def known_sizes(s: AsyncSession, keys: list[str]) -> dict[str, int]:
    """Last recorded download size per extract (any run status, any region)."""
    if not keys:
        return {}
    rows = await s.execute(
        text(
            "SELECT DISTINCT ON (extract_key) extract_key, source_bytes FROM venue_ingestion_runs "
            "WHERE source_bytes IS NOT NULL AND extract_key = ANY(:k) ORDER BY extract_key, id DESC"
        ),
        {"k": keys},
    )
    return {k: int(v) for k, v in rows.all()}


def order_due(due: list[str], sizes: dict[str, int], limit: int | None = None) -> list[str]:
    """Smallest known extract first, unknown sizes last (registry order kept among them); at most `limit`."""
    pos = {k: i for i, k in enumerate(due)}
    ordered = sorted(due, key=lambda k: (k not in sizes, sizes.get(k, 0), pos[k]))
    return ordered if limit is None else ordered[: max(limit, 0)]
