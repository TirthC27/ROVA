"""Lane A (spec 11, 32): Parquet (zstd) and CSV writers for schema.DATASETS, with atomic publication.

Parts live in 07_RECOVERY/parts/<dataset>/<partition key>.parquet. Every file is written to a temporary name,
fsynced and renamed, so a reader never sees a partial file."""

from __future__ import annotations

import contextlib
import csv
import hashlib
import json
import os
from collections.abc import Iterable, Iterator, Sequence
from itertools import islice
from pathlib import Path

import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

from app.domains.discovery.venues.global_processing import schema

PARTS = "07_RECOVERY/parts"
BATCH = 50_000
# Input fingerprints of the run, for incremental processing (spec 35). Not a spec 32 dataset.
FINGERPRINTS = "fingerprints"
_EXTRA = {
    FINGERPRINTS: (
        "07_RECOVERY/ROVA_INPUT_FINGERPRINTS",
        {"destination_id": "str", "country_code": "str", "fingerprint": "str", "lat": "float", "lon": "float"},
    )
}
_TYPES = {
    "str": pa.string(),
    "int": pa.int64(),
    "float": pa.float64(),
    "bool": pa.bool_(),
    "strs": pa.list_(pa.string()),
    "json": pa.string(),
}


def spec(dataset: str) -> tuple[str, dict[str, str]]:
    return _EXTRA.get(dataset) or schema.DATASETS[dataset]


def arrow_schema(dataset: str) -> pa.Schema:
    return pa.schema([(name, _TYPES[kind]) for name, kind in spec(dataset)[1].items()])


def final_path(directory: Path, dataset: str) -> Path:
    return Path(directory) / f"{spec(dataset)[0]}.parquet"


def part_path(directory: Path, dataset: str, partition_key: str) -> Path:
    return Path(directory) / PARTS / dataset / f"{partition_key}.parquet"


@contextlib.contextmanager
def atomic(path: Path) -> Iterator[Path]:
    """Yields a temporary path that replaces `path` when the block succeeds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f".{path.name}.tmp")
    try:
        yield tmp
        with open(tmp, "rb") as fh:
            os.fsync(fh.fileno())
        os.replace(tmp, path)
        fd = os.open(path.parent, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)
    finally:
        tmp.unlink(missing_ok=True)


def write_text(path: Path, content: str) -> None:
    with atomic(Path(path)) as tmp:
        tmp.write_text(content, encoding="utf-8")


def write_json(path: Path, value: object) -> None:
    write_text(path, json.dumps(value, indent=2, sort_keys=True, default=str) + "\n")


def write_csv(path: Path, columns: Sequence[str], rows: Iterable[dict]) -> None:
    with atomic(Path(path)) as tmp, open(tmp, "w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(columns), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def sha256_file(path: Path) -> str:
    with open(path, "rb") as fh:
        return hashlib.file_digest(fh, "sha256").hexdigest()


def _table(dataset: str, rows: list[dict]) -> pa.Table:
    target = arrow_schema(dataset)
    columns = set(target.names)
    for row in rows:
        if row.keys() != columns:
            raise ValueError(f"{dataset}: row keys differ from the schema: {sorted(row.keys() ^ columns)}")
    return pa.Table.from_pylist(rows, schema=target)


def _writer(path: Path, dataset: str) -> pq.ParquetWriter:
    return pq.ParquetWriter(path, arrow_schema(dataset), compression="zstd")


def write_part(directory: Path, dataset: str, partition_key: str, rows: list[dict]) -> int:
    """One partition's rows as a staging part file; replaces an earlier part of the same key. Returns the count."""
    table = _table(dataset, rows)
    with atomic(part_path(directory, dataset, partition_key)) as tmp, _writer(tmp, dataset) as writer:
        writer.write_table(table)
    return len(rows)


def publish(
    directory: Path,
    dataset: str,
    extra_rows: Iterable[dict] | None = None,
    partition_keys: Sequence[str] | None = None,
    previous: Path | None = None,
    exclude_ids: Iterable[str] = (),
) -> tuple[Path, int, str]:
    """Merge the parts (partition key order) or `extra_rows` into the final file: (path, rows, sha256).

    `partition_keys` limits the merge to those parts (all of them must exist). `previous` is an earlier published
    file whose rows, except `exclude_ids`, are kept ahead of the parts (incremental runs)."""
    path = final_path(directory, dataset)
    total = 0
    with atomic(path) as tmp, _writer(tmp, dataset) as writer:
        if previous is not None:
            excluded = pa.array(sorted(exclude_ids), type=pa.string())
            column = next(c for c in ("destination_id", "original_destination_id") if c in arrow_schema(dataset).names)
            for batch in pq.ParquetFile(previous).iter_batches(BATCH):
                kept = pa.Table.from_batches([batch]).filter(pc.invert(pc.is_in(batch[column], value_set=excluded)))
                if kept.num_rows:
                    writer.write_table(kept.cast(arrow_schema(dataset)))
                    total += kept.num_rows
        if extra_rows is not None:
            rows = iter(extra_rows)
            while batch := list(islice(rows, BATCH)):
                writer.write_table(_table(dataset, batch))
                total += len(batch)
        else:
            if partition_keys is None:
                parts = sorted(part_path(directory, dataset, "x").parent.glob("*.parquet"))
            else:
                parts = [part_path(directory, dataset, k) for k in sorted(partition_keys)]
            for part in parts:
                table = pq.read_table(part, schema=arrow_schema(dataset))
                if table.num_rows:
                    writer.write_table(table)
                    total += table.num_rows
    return path, total, sha256_file(path)
