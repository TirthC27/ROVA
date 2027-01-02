#!/usr/bin/env python3
"""List and resolve paid BestTime calls whose charge is unknown. Never calls the provider.

Procedure: docs/backend/besttime/README.md, "Unresolved paid calls".

    python scripts/besttime_reconcile.py list
    python scripts/besttime_reconcile.py resolve <id> --credits N
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.crowds.besttime import credits  # noqa: E402


async def run(args: argparse.Namespace) -> int:
    try:
        async with get_sessionmaker()() as session:
            if args.command == "resolve":
                if not await credits.resolve(session, args.id, args.credits):
                    print("Nothing changed: not an open row older than 10 minutes, or credits outside 0..reserved.")
                    return 1
                print(f"Resolved {args.id} at {args.credits} credits.")
                return 0
            for r in await credits.unresolved(session):
                print(
                    f"id={r.id} op={r.operation} status={r.status} reason={r.failure_reason} "
                    f"reserved={r.reserved_credits} "
                    f"created={r.created_at.isoformat()} destination={r.destination_id} venue={r.provider_venue_id}"
                )
            return 0
    finally:
        await dispose_engine()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("list")
    resolve = sub.add_parser("resolve")
    resolve.add_argument("id", type=int)
    resolve.add_argument("--credits", type=int, required=True, help="confirmed charge, 0..reserved")
    return asyncio.run(run(parser.parse_args()))


if __name__ == "__main__":
    raise SystemExit(main())
