"""Lane A (spec 34): acceptance checks over a published output directory and the source database."""

from __future__ import annotations

from pathlib import Path


async def verify(database_url: str, output_directory: Path) -> dict:
    """{check name: {"passed": bool, "detail": str}} for the criteria of spec 34 that files and database can show."""
    raise NotImplementedError
