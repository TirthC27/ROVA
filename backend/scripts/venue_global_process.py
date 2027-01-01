"""Global venue processing: offline analysis of the catalogue in a disposable database. Read-only for the catalogue.

    uv run --group ingest python scripts/venue_global_process.py --all --output-directory DIR [--resume]
    ... --country IN --country AE | --dry-run | --validate | --export | --verify

Works against ROVA_DATABASE_URL, which must name a local disposable or test database.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true")
    scope.add_argument("--country", action="append")
    ap.add_argument("--output-directory", type=Path, required=True)
    ap.add_argument("--run-id")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--validate", action="store_true", help="quality validation of an existing output")
    ap.add_argument("--export", action="store_true", help="publish datasets and reports from completed parts")
    ap.add_argument("--verify", action="store_true", help="acceptance checks of an existing output")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--chunk-size", type=int, default=5000)
    ap.add_argument("--schema", default="venue_global")
    ap.add_argument("--launch-shortlist", type=Path, help="private CSV of provisional launch destinations")
    return ap


def main(argv: list[str] | None = None) -> None:
    parser().parse_args(argv)
    raise SystemExit("not integrated yet")


if __name__ == "__main__":
    main()
