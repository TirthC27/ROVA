"""Optional machine-readable evidence of a validation run. Nothing is written unless the named environment variable
holds a path. Values are counts, statuses and synthetic or column names only."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def record(variable: str, section: str, value: Any) -> None:
    """Set one section of the JSON document at `$variable`, keeping the others."""
    if not (target := os.environ.get(variable)):
        return
    path = Path(target)
    document = json.loads(path.read_text()) if path.exists() else {}
    document[section] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(document, indent=2) + "\n")
