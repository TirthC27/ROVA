#!/usr/bin/env python3
"""Operator tool for the curated launch catalogue (T03): launch areas, review records and publication.

    python scripts/publication_admin.py area MUM-SOUTH --name "Mumbai South" --country IN --actor OPS
    python scripts/publication_admin.py draft <id>... --area MUM-SOUTH --actor OPS
    python scripts/publication_admin.py submit <id>... --actor OPS
    python scripts/publication_admin.py review <id>... --suitability public_visitor --actor ED1
    python scripts/publication_admin.py publish <id>... --actor ED1
    python scripts/publication_admin.py unpublish|reject <id>... --actor ED1 [--note TEXT]
    python scripts/publication_admin.py list [--status published] [--area MUM-SOUTH]

Writes to the database in ROVA_DATABASE_URL, one transaction per command: every id succeeds or nothing changes. Each
change is recorded in audit_events. `--actor` is a role or initials, never contact data. Publication only affects the
API when ROVA_PUBLICATION_FILTER_ENABLED is on, except for records the curation import created: unpublish and reject
deactivate them and publish reactivates them, so they are public only while published. A review with any suitability
other than public_visitor withdraws a published record ("withdrawn": true). Output is JSON.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402
from sqlalchemy.dialects.postgresql import insert  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncSession  # noqa: E402

from app.core import audit  # noqa: E402
from app.core.db import dispose_engine, get_sessionmaker, utcnow  # noqa: E402
from app.core.models import DataSource  # noqa: E402
from app.domains.discovery import publication  # noqa: E402
from app.domains.discovery.models import Destination, DestinationPublication, LaunchArea  # noqa: E402
from app.domains.discovery.publication import PublicationError, PublicationStatus  # noqa: E402
from app.domains.discovery.venues.hygiene import VisitorSuitability  # noqa: E402

STATUS_COMMANDS = {
    "draft": PublicationStatus.DRAFT,
    "submit": PublicationStatus.IN_REVIEW,
    "publish": PublicationStatus.PUBLISHED,
    "unpublish": PublicationStatus.UNPUBLISHED,
    "reject": PublicationStatus.REJECTED,
}


class Refused(Exception):
    pass


def _record(session: AsyncSession, actor: str, action: str, target_type: str, target: object, details: dict) -> None:
    audit.record(
        session,
        actor_type="admin",
        actor_id=actor,
        action=action,
        target_type=target_type,
        target_id=target,
        details=details,
    )


async def save_area(session: AsyncSession, args: argparse.Namespace) -> dict[str, Any]:
    if (args.lat is None) != (args.lon is None):
        raise Refused("--lat and --lon go together")
    values: dict[str, Any] = {"name": args.name, "country_code": args.country.upper()}
    # Only what was passed is written, so a later call never blanks an earlier value.
    for column, value in (
        ("admin_region", args.admin_region),
        ("radius_m", args.radius_m),
        ("search_aliases", args.alias),
        ("supported", args.supported),
    ):
        if value is not None:
            values[column] = value
    if args.lat is not None:
        values["center"] = f"SRID=4326;POINT({args.lon} {args.lat})"
    await session.execute(
        insert(LaunchArea).values(code=args.code, **values).on_conflict_do_update(index_elements=["code"], set_=values)
    )
    changed = sorted(values)
    _record(session, args.actor, "launch_area.saved", "launch_area", args.code, {"fields": changed})
    return {"launch_area": args.code, "fields": changed}


async def _row(session: AsyncSession, destination_id: uuid.UUID) -> DestinationPublication | None:
    return await session.get(DestinationPublication, destination_id, with_for_update=True)


async def change(session: AsyncSession, args: argparse.Namespace, destination_id: uuid.UUID) -> dict[str, Any]:
    row = await _row(session, destination_id)
    before = row.status if row else None
    if args.command == "review":
        if row is None:
            raise Refused(f"{destination_id}: no publication record; run draft first")
        row.reviewed_by, row.reviewed_at = args.actor, utcnow()
        if args.geo_checked:
            row.geo_checked_by, row.geo_checked_at = args.actor, utcnow()
        for column, value in (
            ("visitor_suitability", args.suitability),
            ("boundary_class", args.boundary_class),
            ("hours_evidence_ref", args.hours_evidence),
            ("closure_rule", args.closure_rule),
            ("review_note", args.note),
        ):
            if value is not None:
                setattr(row, column, value)
        await session.flush()
        # Publish-time blockers never run again, so a review that disqualifies a published record withdraws it here.
        withdrawn = before == PublicationStatus.PUBLISHED and args.suitability not in (
            None,
            VisitorSuitability.PUBLIC_VISITOR,
        )
        if withdrawn:
            await publication.set_status(session, destination_id, PublicationStatus.UNPUBLISHED, args.actor)
            _record(
                session,
                args.actor,
                f"publication.{PublicationStatus.UNPUBLISHED}",
                "destination",
                destination_id,
                {"from": before, "to": str(PublicationStatus.UNPUBLISHED)},
            )
        _record(
            session,
            args.actor,
            "publication.reviewed",
            "destination",
            destination_id,
            {"status": row.status, "visitor_suitability": row.visitor_suitability},
        )
        return {
            "destination_id": str(destination_id),
            "from": before,
            "status": str(row.status),
            "withdrawn": withdrawn,
        }
    else:
        status = STATUS_COMMANDS[args.command]
        if before == PublicationStatus.PUBLISHED and status in (PublicationStatus.DRAFT, PublicationStatus.IN_REVIEW):
            raise Refused(f"{destination_id}: is published; unpublish it before moving it back to {status}")
        row = await publication.set_status(session, destination_id, status, args.actor)
        if args.command == "draft":
            if args.area is not None:
                if await session.get(LaunchArea, args.area) is None:
                    raise Refused(f"unknown launch area {args.area}")
                row.launch_area_code = args.area
            if args.wave is not None:
                row.launch_wave = args.wave
            if args.source_key is not None:
                source = await session.scalar(select(DataSource.id).where(DataSource.key == args.source_key))
                if source is None:
                    raise Refused(f"unknown data source {args.source_key}")
                row.source_id = source
        elif args.note is not None:
            row.review_note = args.note
        await session.flush()
        _record(
            session,
            args.actor,
            f"publication.{status}",
            "destination",
            destination_id,
            {"from": before, "to": str(status)},
        )
    return {"destination_id": str(destination_id), "from": before, "status": str(row.status)}


async def listing(session: AsyncSession, args: argparse.Namespace) -> list[dict[str, Any]]:
    q = (
        select(DestinationPublication, Destination.name, Destination.status)
        .join(Destination, Destination.id == DestinationPublication.destination_id)
        .order_by(Destination.name, Destination.id)
    )
    if args.status:
        q = q.where(DestinationPublication.status == args.status)
    if args.area:
        q = q.where(DestinationPublication.launch_area_code == args.area)
    return [
        {
            "destination_id": str(row.destination_id),
            "name": name,
            "destination_status": destination_status,
            "status": row.status,
            "launch_area": row.launch_area_code,
            "launch_wave": row.launch_wave,
            "visitor_suitability": row.visitor_suitability,
            "review_note": row.review_note,
            "reviewed_by": row.reviewed_by,
            "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
            "published_at": row.published_at.isoformat() if row.published_at else None,
            "unpublished_at": row.unpublished_at.isoformat() if row.unpublished_at else None,
        }
        for row, name, destination_status in (await session.execute(q)).all()
    ]


async def run(args: argparse.Namespace) -> tuple[int, dict[str, Any]]:
    """Run one command and commit it, or change nothing. Returns (exit code, JSON result)."""
    async with get_sessionmaker()() as session:
        if args.command == "list":
            return 0, {"items": await listing(session, args)}
        try:
            if args.command == "area":
                result: dict[str, Any] = await save_area(session, args)
            else:
                result = {"changes": [await change(session, args, i) for i in args.ids]}
        except PublicationError as e:
            await session.rollback()
            return 1, {
                "error": "publication_blocked",
                "blockers": [{"code": b.code, "detail": b.detail} for b in e.blockers],
            }
        except Refused as e:
            await session.rollback()
            return 1, {"error": "refused", "detail": str(e)}
        await session.commit()
        return 0, result


def _actor(value: str) -> str:
    value = value.strip()
    if not value or len(value) > 64 or "@" in value:
        raise argparse.ArgumentTypeError("a role or initials, 1-64 characters, no e-mail address")
    return value


def parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="command", required=True)
    area = sub.add_parser("area", help="create or update a launch area")
    area.add_argument("code")
    area.add_argument("--name", required=True)
    area.add_argument("--country", required=True)
    area.add_argument("--admin-region")
    area.add_argument("--lat", type=float)
    area.add_argument("--lon", type=float)
    area.add_argument("--radius-m", type=int)
    area.add_argument("--alias", action="append")
    area.add_argument("--supported", action=argparse.BooleanOptionalAction)
    area.add_argument("--actor", type=_actor, required=True)
    for name in (*STATUS_COMMANDS, "review"):
        c = sub.add_parser(name)
        c.add_argument("ids", nargs="+", type=uuid.UUID)
        c.add_argument("--actor", type=_actor, required=True)
        if name == "draft":
            c.add_argument("--area")
            c.add_argument("--wave")
            c.add_argument("--source-key", help="data_sources.key of the editorial provenance")
        else:
            c.add_argument("--note")
        if name == "review":
            c.add_argument("--suitability", choices=[s.value for s in VisitorSuitability])
            c.add_argument("--geo-checked", action="store_true")
            c.add_argument("--boundary-class", choices=["A", "B", "C", "D"])
            c.add_argument("--hours-evidence")
            c.add_argument("--closure-rule")
    ls = sub.add_parser("list")
    ls.add_argument("--status", choices=[s.value for s in PublicationStatus])
    ls.add_argument("--area")
    return p


async def _main(args: argparse.Namespace) -> int:
    try:
        code, result = await run(args)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return code
    finally:
        await dispose_engine()


def main() -> int:
    return asyncio.run(_main(parser().parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
