"""Lane A (spec 11, 32): Parquet (zstd) and CSV writers for schema.DATASETS, with atomic publication."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path


def write_part(directory: Path, dataset: str, partition_key: str, rows: list[dict]) -> int:
    """One partition's rows as a staging part file; replaces an earlier part of the same key. Returns the count."""
    raise NotImplementedError


def publish(directory: Path, dataset: str, extra_rows: Iterable[dict] | None = None) -> tuple[Path, int, str]:
    """Merge the parts (partition key order) or `extra_rows` into the final file: (path, rows, sha256)."""
    raise NotImplementedError
