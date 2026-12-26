"""Purge transient contributor records and register the configured ROVA_CONTRIBUTOR_HASH_SECRET.

    uv run python scripts/rotate_contributor_secret.py --check      # read-only
    uv run python scripts/rotate_contributor_secret.py --confirm    # purge and register, in one transaction

Run it with the NEW secret already in the environment. Procedure: docs/backend/geofencing/SECRET_ROTATION.md.
The secret and its fingerprint are never printed.
"""

from __future__ import annotations

import argparse
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.users import location  # noqa: E402


async def run(confirm: bool) -> int:
    try:
        async with get_sessionmaker()() as session:
            if confirm:
                purged = await location.rotate_contributor_secret(session)
                await session.commit()
                print("purged: " + " ".join(f"{table}={n}" for table, n in purged.items()))
            state, counts = await location.contributor_secret_state(session)
            print(f"registered secret: {state}")
            print("rows: " + " ".join(f"{table}={n}" for table, n in counts.items()))
            return 1 if state == "differs" else 0
    finally:
        await dispose_engine()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true", help="report whether the configured secret is registered")
    mode.add_argument("--confirm", action="store_true", help="purge transient records and register the secret")
    sys.exit(asyncio.run(run(parser.parse_args().confirm)))


if __name__ == "__main__":
    main()
