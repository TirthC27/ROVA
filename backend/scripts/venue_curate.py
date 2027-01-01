"""Editorial destination import CLI (T04). Input: the 53-column destination import template (regional audit,
09-seeding/DESTINATION_IMPORT_TEMPLATE.csv). Prints one JSON document.

    uv run python scripts/venue_curate.py destinations.csv                      # dry run (default): writes nothing
    uv run python scripts/venue_curate.py destinations.csv --apply --actor "content lead" --recovery-dir DIR
    uv run python scripts/venue_curate.py destinations.csv --verify             # compare stored data with the file
    uv run python scripts/venue_curate.py --rollback BATCH_ID --actor "content lead" [--dry-run]

Works against ROVA_DATABASE_URL. Take a database backup before applying to a shared database.

* Blank cells keep stored data. To remove a value use `operation = clear` and write __CLEAR__ into each cell to
  clear (description, opening_hours_json, locality_display, alt_names_add, closure_or_season_rule, review_note,
  hours_evidence_ref, boundary_class, launch_wave, cluster_code, photo_url with its source key and ref).
* Photo URLs are stored, never downloaded. Their host must be approved with --photo-host (repeatable) or
  ROVA_CURATION_PHOTO_HOSTS (comma-separated).
* Recovery files go to --recovery-dir or ROVA_CURATION_RECOVERY_DIR (default ~/.rova/curation-recovery), owner
  readable only. A directory Git would pick up is refused.
* Records created here stay inactive until a row publishes them, and become inactive again when a row unpublishes or
  rejects them.
* Editing a published record does not withdraw it. Any publication blockers it then has are listed in the row's
  warnings.

Exit status: 0 done, 1 invalid rows, mismatches or rollback conflicts (nothing written), 2 the command could not run.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import uuid
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.db import dispose_engine, get_sessionmaker  # noqa: E402
from app.domains.discovery.venues import curation  # noqa: E402

DEFAULT_RECOVERY_DIR = "~/.rova/curation-recovery"
FAILED = {"invalid", "mismatch", "conflict"}


def parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file", nargs="?", type=Path, help="the 53-column CSV (not used with --rollback)")
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="commit the changes")
    mode.add_argument("--verify", action="store_true", help="compare stored data with the file (read only)")
    ap.add_argument("--rollback", metavar="BATCH_ID", type=uuid.UUID, help="restore what one batch changed")
    ap.add_argument("--dry-run", action="store_true", help="the default; with --rollback: preview only")
    ap.add_argument("--actor", default="", help="role or initials recorded with an apply or rollback")
    ap.add_argument("--recovery-dir", type=Path)
    ap.add_argument("--photo-host", action="append", default=[], help="approved photo host (repeatable)")
    return ap


async def run(a: argparse.Namespace) -> dict[str, Any]:
    async with get_sessionmaker()() as session:
        if a.rollback:
            return await curation.rollback(session, a.rollback, actor=a.actor, dry_run=a.dry_run)
        data = a.file.read_bytes()
        if a.verify:
            return await curation.verify(session, data)
        recovery = a.recovery_dir or Path(os.environ.get("ROVA_CURATION_RECOVERY_DIR") or DEFAULT_RECOVERY_DIR)
        hosts = [*a.photo_host, *os.environ.get("ROVA_CURATION_PHOTO_HOSTS", "").split(",")]
        return await curation.run_import(
            session,
            data,
            a.file.name,
            apply=a.apply,
            actor=a.actor or ("" if a.apply else "dry-run"),
            recovery_dir=recovery if a.apply else None,
            photo_hosts=hosts,
        )


async def main(argv: list[str] | None = None) -> int:
    ap = parser()
    a = ap.parse_args(argv)
    if a.rollback and (a.file or a.apply or a.verify or a.recovery_dir or a.photo_host):
        ap.error("--rollback takes only --actor and --dry-run")
    if not a.rollback and a.file is None:
        ap.error("a CSV file is required")
    if a.dry_run and (a.apply or a.verify):
        ap.error("--dry-run does not combine with --apply or --verify")
    try:
        result = await run(a)
    except curation.CurationError as exc:
        print(json.dumps({"status": "error", "code": exc.code, "message": str(exc)}))
        return 2
    except OSError as exc:
        print(json.dumps({"status": "error", "code": "file_error", "message": f"{type(exc).__name__}: {exc.filename}"}))
        return 2
    print(json.dumps(result, ensure_ascii=False, default=str))
    return 1 if result["status"] in FAILED else 0


async def _entry() -> int:
    try:
        return await main()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    raise SystemExit(asyncio.run(_entry()))
