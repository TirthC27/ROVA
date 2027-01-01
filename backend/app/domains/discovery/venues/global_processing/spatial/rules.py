"""Lane C rule file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

PATH = Path(__file__).resolve().parents[1] / "config" / "spatial.yaml"


@lru_cache
def spatial_rules() -> dict:
    return yaml.safe_load(PATH.read_text())
