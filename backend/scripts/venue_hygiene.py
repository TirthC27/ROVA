"""Catalogue hygiene (T05): geographic checks, duplicate review and publication blockers.

    uv run python scripts/venue_hygiene.py scan --country IN [--region Maharashtra] [--apply]
    uv run python scripts/venue_hygiene.py blockers --id ID [--id ID ...]
    uv run python scripts/venue_hygiene.py reviews [--state pending]
    uv run python scripts/venue_hygiene.py decide --first ID --second ID --state duplicate --primary ID \\
        --reviewer XY [--note TEXT] [--apply]
    uv run python scripts/venue_hygiene.py review --id ID --reviewer XY [--suitability public_visitor] \\
        [--geo-checked] [--apply]
    uv run python scripts/venue_hygiene.py queue [--held]

Works against ROVA_DATABASE_URL and prints JSON (ids and measurements, no venue names). `scan`, `decide` and
`review` are dry runs without `--apply`. Nothing is merged, deactivated or deleted; `decide` and `review` may
withdraw a publication, and say so.

`queue` lists the destinations the processed classification (`venue_curate.py --classification`) flags as a suspected
residence or restriction, a residence of unknown accessibility, or one whose visitor suitability it could not accept,
and no person has reviewed yet; `--held` only those held back from recommendations. `review --suitability` answers one:
`public_visitor` releases the hold, `private_residence` or `not_visitor` excludes.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import func, or_, select, text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker, lift_timeouts  # noqa: E402
from app.domains.discovery.models import (  # noqa: E402
    DestinationClassification,
    DestinationDuplicateReview,
    DestinationPublication,
)
from app.domains.discovery.venues import duplicates, hygiene, review  # noqa: E402
from app.domains.discovery.venues.geo_validation import (  # noqa: E402
    category_problems,
    geometry_problems,
    is_sensitive,
    location_problems,
)

_SCAN_SQL = text("""
    SELECT id, ST_Y(CAST(location AS geometry)), ST_X(CAST(location AS geometry)), country_code, admin_region,
           category, subcategory, crowd_contribution_eligible
    FROM destinations
    WHERE status = 'active' AND (CAST(:cc AS text) IS NULL OR country_code = :cc)
      AND (CAST(:region AS text) IS NULL OR admin_region = :region)
    ORDER BY id
""")


async def scan(session: AsyncSession, country: str | None, region: str | None, apply: bool) -> dict:
    """Problems of active records in the scope. With `apply`, candidate pairs are recorded as pending."""
    problems: dict[str, list[str]] = {}
    total = 0
    for row in (await session.execute(_SCAN_SQL, {"cc": country, "region": region})).all():
        did, lat, lon, cc, admin_region, category, subcategory, contributes = row
        total += 1
        found = await location_problems(session, lat, lon, cc, admin_region)
        found += category_problems(category) + await geometry_problems(session, did)
        codes = [b.code for b in found]
        if contributes and is_sensitive(category, subcategory):
            codes.append("sensitive_crowd_contribution_enabled")
        if codes:
            problems[str(did)] = codes
    candidates = await duplicates.find_candidates(session, country=country, admin_region=region)
    if apply:
        for c in candidates:
            await hygiene.record_duplicate_candidate(session, c.first, c.second, c.evidence)
    return {
        "scanned": total,
        "problems": problems,
        "identity_conflicts": [
            {"ref": ref, "destinations": [str(i) for i in ids]}
            for ref, ids in await duplicates.identity_conflicts(session)
        ],
        "duplicate_candidates": [{"first": str(c.first), "second": str(c.second), **c.evidence} for c in candidates],
        "recorded": apply,
    }


async def run(session: AsyncSession, a: argparse.Namespace) -> dict:
    """One command. Commits only for a write with `--apply`; otherwise the transaction is rolled back."""
    if a.command == "scan":
        out = await scan(session, a.country, a.region, a.apply)
    elif a.command == "blockers":
        out = {
            str(did): [{"code": b.code, "detail": b.detail} for b in await hygiene.publication_blockers(session, did)]
            for did in a.id
        }
    elif a.command == "reviews":
        query = select(DestinationDuplicateReview).order_by(DestinationDuplicateReview.created_at)
        if a.state:
            query = query.where(DestinationDuplicateReview.state == a.state)
        out = {
            "reviews": [
                {
                    "first": str(r.destination_a),
                    "second": str(r.destination_b),
                    "state": r.state,
                    "primary": str(r.primary_destination_id) if r.primary_destination_id else None,
                    "evidence": r.evidence,
                }
                for r in await session.scalars(query)
            ]
        }
    elif a.command == "queue":
        c = DestinationClassification
        query = (
            select(c)
            .outerjoin(DestinationPublication, DestinationPublication.destination_id == c.destination_id)
            .where(
                func.coalesce(DestinationPublication.visitor_suitability, "unreviewed") == "unreviewed",
                c.hold_reason.is_not(None)
                if a.held
                else or_(
                    c.hold_reason.is_not(None),
                    c.access_restriction == "suspected_restricted",
                    c.residential_class.in_(("suspected_private_residence", "unknown_accessibility")),
                    c.visitor_suitability.in_(("review_required", "unsuitable_candidate")),
                ),
            )
            .order_by(c.destination_id)
        )
        out = {
            "queue": [
                {
                    "id": str(r.destination_id),
                    "hold_reason": r.hold_reason,
                    "access_restriction": r.access_restriction,
                    "residential_class": r.residential_class,
                    "visitor_suitability": r.visitor_suitability,
                    "rule_id": r.rule_id,
                    "confidence": r.confidence,
                    "run_id": r.run_id,
                }
                for r in await session.scalars(query)
            ]
        }
    elif a.command == "decide":
        withdrawn = await review.decide_duplicate(
            session, a.first, a.second, a.state, a.reviewer, primary=a.primary, note=a.note
        )
        out = {"state": a.state, "publication_withdrawn": [str(i) for i in withdrawn], "applied": a.apply}
    else:
        withdrawn_one = await review.record_review(
            session, a.id, a.reviewer, suitability=a.suitability, geo_checked=a.geo_checked
        )
        out = {"publication_withdrawn": [str(a.id)] if withdrawn_one else [], "applied": a.apply}
    if getattr(a, "apply", False):
        await session.commit()
    else:
        await session.rollback()
    return out


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)
    p = sub.add_parser("scan")
    p.add_argument("--country", required=True)
    p.add_argument("--region", help="admin_region as attributed by the importer")
    p.add_argument("--apply", action="store_true", help="record candidate pairs as pending")
    p = sub.add_parser("blockers")
    p.add_argument("--id", type=uuid.UUID, action="append", required=True)
    p = sub.add_parser("reviews")
    p.add_argument("--state", choices=[s.value for s in hygiene.DuplicateState])
    p = sub.add_parser("queue")
    p.add_argument("--held", action="store_true", help="only records under a recommendation hold")
    p = sub.add_parser("decide")
    p.add_argument("--first", type=uuid.UUID, required=True)
    p.add_argument("--second", type=uuid.UUID, required=True)
    p.add_argument("--state", choices=[s.value for s in hygiene.DuplicateState if s != "pending"], required=True)
    p.add_argument("--primary", type=uuid.UUID, help="record to keep, or the parent")
    p.add_argument("--reviewer", required=True, help="role or initials")
    p.add_argument("--note")
    p.add_argument("--apply", action="store_true")
    p = sub.add_parser("review")
    p.add_argument("--id", type=uuid.UUID, required=True)
    p.add_argument("--reviewer", required=True, help="role or initials")
    p.add_argument("--suitability", choices=[s.value for s in hygiene.VisitorSuitability])
    p.add_argument("--geo-checked", action="store_true")
    p.add_argument("--apply", action="store_true")
    return ap


async def main(argv: list[str] | None = None) -> None:
    a = parser().parse_args(argv)
    try:
        async with get_sessionmaker()() as session:
            if a.command == "scan":
                await lift_timeouts(session)
            try:
                out = await run(session, a)
            except ValueError as exc:
                raise SystemExit(str(exc)) from None
        print(json.dumps(out, indent=1))
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(main())
