"""Lane A (spec 11, 30): orchestration, resume, workers and progress.

Steps: guard -> snapshot -> plan -> identity.build and spatial.build -> per partition (fetch_chunk, identity.load,
spatial.load, pipeline.process_chunk, writers.write_part, checkpoint) -> publish all datasets -> manifest.
A record that cannot be read or processed keeps its row with an `unavailable` outcome and is counted; a failed
partition is recorded and the others continue.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, kw_only=True)
class RunOptions:
    database_url: str
    output_directory: Path
    run_id: str
    schema: str = "venue_global"
    countries: tuple[str, ...] | None = None  # None = every country in the catalogue
    chunk_size: int = 5000
    workers: int = 4
    resume: bool = False
    dry_run: bool = False
    limit_ids: tuple[str, ...] | None = None  # sample and incremental runs


async def run(options: RunOptions, progress: Callable[[str], None] = print) -> dict:
    """Returns the manifest (also written to 06_REPORTS/PROCESSING_MANIFEST.json). `complete` is false unless
    every expected record has exactly one master row."""
    raise NotImplementedError
