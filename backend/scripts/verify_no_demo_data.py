"""Leak check: exit 1 if the database at ROVA_DATABASE_URL contains any demo artefact.

    ROVA_DATABASE_URL=postgresql+asyncpg://.../rova_live uv run python scripts/verify_no_demo_data.py

The live API runs the same check at startup and refuses to start if anything is found.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.core.mode import demo_artefacts  # noqa: E402
from app.core.models import DeploymentMarker  # noqa: E402


async def main() -> int:
    try:
        async with get_sessionmaker()() as s:
            found = await demo_artefacts(s)
            marker = await s.scalar(select(DeploymentMarker.mode).where(DeploymentMarker.id == 1))
    finally:
        await dispose_engine()
    leaks = {k: v for k, v in found.items() if v}
    print(json.dumps({"deployment_marker": marker, "demo_artefacts": found, "clean": not leaks and marker != "demo"}))
    return 1 if leaks or marker == "demo" else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
