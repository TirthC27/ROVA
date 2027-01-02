"""Lane A (spec 11, 30, 32-07): durable run state in the output directory (07_RECOVERY).

A checkpoint records snapshot id, input checksums, code and rule version, chunk size, completed and failed
partitions, output location and record counts. Resume refuses a checkpoint whose snapshot, code, rule version or
chunk size differ. Writes are atomic (temporary file, fsync, rename).
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

from app.domains.discovery.venues.global_processing import writers

RECOVERY = "07_RECOVERY"
# A difference in any of these makes completed partitions unusable.
IDENTITY_FIELDS = ("run_id", "snapshot_id", "code_version", "rule_version", "chunk_size", "restriction")


class StaleCheckpoint(RuntimeError):
    """The checkpoint belongs to different input, code, rules or chunking."""


@dataclass(kw_only=True)
class Checkpoint:
    run_id: str
    snapshot_id: str
    input_checksums: dict[str, str]
    code_version: str
    rule_version: str
    chunk_size: int
    restriction: str | None  # digest of the limit ids of a sample or incremental run
    output_location: str
    completed: dict[str, dict] = field(default_factory=dict)  # partition key -> summary
    failed: dict[str, dict] = field(default_factory=dict)  # partition key -> {stage, error}

    def record_counts(self) -> dict[str, int]:
        totals: dict[str, int] = {}
        for summary in self.completed.values():
            for dataset, n in summary["rows"].items():
                totals[dataset] = totals.get(dataset, 0) + n
        return dict(sorted(totals.items()))


def path(directory: Path) -> Path:
    return Path(directory) / RECOVERY / "checkpoint.json"


def save(directory: Path, cp: Checkpoint) -> None:
    writers.write_json(path(directory), asdict(cp) | {"record_counts": cp.record_counts()})


def load(directory: Path) -> Checkpoint | None:
    if not path(directory).exists():
        return None
    data = json.loads(path(directory).read_text(encoding="utf-8"))
    data.pop("record_counts", None)
    return Checkpoint(**data)


def resume(directory: Path, current: Checkpoint) -> Checkpoint:
    """The stored checkpoint if it matches `current`; `current` when there is none. Completed partitions whose
    part files are missing are dropped so they are processed again."""
    stored = load(directory)
    if stored is None:
        return current
    different = [f for f in IDENTITY_FIELDS if getattr(stored, f) != getattr(current, f)]
    if different:
        raise StaleCheckpoint(f"checkpoint differs in {', '.join(different)}; run without --resume to start again")
    stored.completed = {
        key: summary
        for key, summary in stored.completed.items()
        if all(writers.part_path(directory, dataset, key).exists() for dataset in summary["rows"])
    }
    stored.output_location = current.output_location
    return stored
