"""Lane A (spec 10, 11): read-only, chunked extraction of the catalogue."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncConnection

from app.domains.discovery.venues.global_processing.records import InputRecord


@dataclass(frozen=True, slots=True)
class Partition:
    key: str  # "<country>-<00000>", stable for one input and chunk size
    country_code: str
    first_id: str
    last_id: str  # inclusive
    size: int


@dataclass(frozen=True, slots=True)
class SourceSnapshot:
    snapshot_id: str  # digest of the row counts and checksums below
    total: int
    by_country: dict[str, int]
    checksums: dict[str, str]  # table -> md5 over ordered rows


async def snapshot(conn: AsyncConnection) -> SourceSnapshot:
    raise NotImplementedError


async def plan_partitions(conn: AsyncConnection, countries: Sequence[str] | None, chunk_size: int) -> list[Partition]:
    raise NotImplementedError


async def fetch_chunk(conn: AsyncConnection, partition: Partition) -> list[InputRecord]:
    """Records of the partition ordered by id."""
    raise NotImplementedError
