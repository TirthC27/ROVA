"""Export the canonical OpenAPI contract to ../contracts/openapi.yaml and record its SHA-256.

uv run python scripts/export_openapi.py          # write
uv run python scripts/export_openapi.py --check  # fail if the committed contract differs (CI)
"""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.main import app  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
CONTRACT = ROOT / "contracts" / "openapi.yaml"
HASH = ROOT / "contracts" / "openapi.sha256"


def render() -> str:
    header = (
        "# ROVA canonical API contract. GENERATED from backend/ by scripts/export_openapi.py.\n"
        "# Do not edit by hand. Owner: Kiro Cloud. Consumers pin `info.version` + contracts/openapi.sha256.\n"
    )
    return header + yaml.safe_dump(app.openapi(), sort_keys=False, allow_unicode=True, width=120)


def main() -> int:
    text = render()
    digest = hashlib.sha256(text.encode()).hexdigest()
    line = f"{digest}  openapi.yaml  version={app.version}\n"
    if "--check" in sys.argv:
        if not CONTRACT.exists() or CONTRACT.read_text() != text or HASH.read_text() != line:
            print("contracts/openapi.yaml is out of date; run scripts/export_openapi.py", file=sys.stderr)
            return 1
        print(f"contract up to date: {line.strip()}")
        return 0
    CONTRACT.parent.mkdir(parents=True, exist_ok=True)
    CONTRACT.write_text(text)
    HASH.write_text(line)
    print(line.strip())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
