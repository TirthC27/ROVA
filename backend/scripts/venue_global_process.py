"""Global venue processing: offline analysis of the catalogue in a disposable database. Read-only for the catalogue.

    uv run --group ingest python scripts/venue_global_process.py --all [--resume] [--output-directory DIR]
    ... --country IN --country AE | --ids-file FILE (sample) | --dry-run
    ... --export (republish from completed parts) | --verify | --validate (an existing output)

Works against ROVA_DATABASE_URL, which must name a local disposable or test database.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.domains.discovery.venues.global_processing import guard, runner, validate, verify  # noqa: E402


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    scope = ap.add_mutually_exclusive_group()
    scope.add_argument("--all", action="store_true")
    scope.add_argument("--country", action="append")
    scope.add_argument("--ids-file", type=Path, help="one destination id per line (sample run)")
    ap.add_argument("--output-directory", type=Path, default=runner.DEFAULT_OUTPUT_DIRECTORY)
    ap.add_argument("--run-id", default="", help="default: derived from the input and versions")
    ap.add_argument("--resume", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--validate", action="store_true", help="quality validation of an existing output")
    ap.add_argument("--export", action="store_true", help="publish datasets and reports from completed parts")
    ap.add_argument("--verify", action="store_true", help="acceptance checks of an existing output")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--chunk-size", type=int, default=5000)
    ap.add_argument("--schema", default=guard.DEFAULT_SCHEMA)
    ap.add_argument("--launch-shortlist", type=Path, help="private CSV of provisional launch destinations")
    return ap


def main(argv: list[str] | None = None) -> None:
    ap = parser()
    args = ap.parse_args(argv)
    url = os.environ.get("ROVA_DATABASE_URL")
    if not url:
        ap.error("ROVA_DATABASE_URL is not set")
    if args.verify or args.validate:
        if args.validate:
            result = asyncio.run(validate.run(url, args.output_directory))
            passed = result["passed"]
        else:
            result = asyncio.run(verify.verify(url, args.output_directory))
            passed = all(c["passed"] for c in result.values())
        print(json.dumps(result, indent=2, sort_keys=True))
        raise SystemExit(0 if passed else 1)
    if not (args.all or args.country or args.ids_file):
        ap.error("name the scope: --all, --country or --ids-file")
    ids = None
    if args.ids_file:
        ids = tuple(line for line in args.ids_file.read_text(encoding="utf-8").split() if line)
    options = runner.RunOptions(
        database_url=url,
        output_directory=args.output_directory,
        run_id=args.run_id,
        schema=args.schema,
        countries=tuple(args.country) if args.country else None,
        chunk_size=args.chunk_size,
        workers=args.workers,
        resume=args.resume,
        dry_run=args.dry_run,
        limit_ids=ids,
        launch_shortlist=args.launch_shortlist,
    )
    manifest = asyncio.run((runner.export if args.export else runner.run)(options))
    keys = ("run_id", "expected_records", "master_rows", "complete", "outcomes_of_processed_records")
    print(json.dumps(manifest if args.dry_run else {k: manifest[k] for k in keys}, indent=2, sort_keys=True))
    raise SystemExit(0 if manifest["complete"] or args.dry_run else 1)


if __name__ == "__main__":
    main()
