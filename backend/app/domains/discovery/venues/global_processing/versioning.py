"""Rule and code versions. A change of either makes earlier checkpoints stale."""

from __future__ import annotations

import hashlib
from functools import lru_cache
from pathlib import Path

PACKAGE = Path(__file__).resolve().parent
VENUE_RULES = PACKAGE.parent / "config" / "venue_rules.yaml"


def _digest(files: list[Path], root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(files):
        h.update(path.relative_to(root).as_posix().encode() + b"\0" + path.read_bytes() + b"\0")
    return h.hexdigest()[:12]


@lru_cache
def rule_version() -> str:
    """Digest of the processing rule files and the existing venue rules."""
    return "gp-" + _digest([*(PACKAGE / "config").glob("*.yaml"), VENUE_RULES], PACKAGE.parent)


@lru_cache
def spatial_version() -> str:
    """Digest of what the spatial tables depend on, so that a change to the per-record rules does not force the
    catalogue-wide spatial build (about half an hour) to run again."""
    own = [PACKAGE / n for n in ("assessment.py", "results.py", "guard.py", "config/spatial.yaml")]
    reused = [PACKAGE.parent / n for n in ("classify.py", "config.py", "duplicates.py", "geo_validation.py")]
    return "sp-" + _digest([*(PACKAGE / "spatial").glob("*.py"), *own, *reused, VENUE_RULES], PACKAGE.parent)


@lru_cache
def code_version() -> str:
    """Digest of the processing code and of the venue modules it reuses."""
    reused = [PACKAGE.parent / n for n in ("classify.py", "config.py", "duplicates.py", "geo_validation.py")]
    return "code-" + _digest([*PACKAGE.rglob("*.py"), *reused], PACKAGE.parent)
