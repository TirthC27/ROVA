"""Export the OpenStreetMap-derived venue database for public distribution under the ODbL (ROVA-OpenData).

    # counts and estimated sizes only (reads the database, writes nothing)
    uv run python scripts/venue_open_data_export.py --dry-run
    uv run python scripts/venue_open_data_export.py --dry-run --countries IN,GB
    # one release (the directory must be new or empty); fetches and verifies the official ODbL text
    uv run python scripts/venue_open_data_export.py --out-dir var/open-data/2026-12-29
    uv run python scripts/venue_open_data_export.py --out-dir var/open-data/test-in --countries IN
    # only the documents (README.md, LICENSE, ATTRIBUTION.md, SCHEMA.md), no database access
    uv run python scripts/venue_open_data_export.py --docs-only --out-dir ../../ROVA-OpenData

Reads ROVA_DATABASE_URL in one read-only snapshot transaction. `--license-file` uses a local copy of
https://opendatacommons.org/licenses/odbl/odbl-10.txt instead of downloading it (the SHA-256 is verified either
way). `--repo-url` defaults to ROVA_OPEN_DATA_URL. Publishing steps: docs/backend/venues/OPEN_DATA_EXPORT.md.
Exit codes: 0 success, 1 error, 2 usage error.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.config import get_settings  # noqa: E402
from app.domains.discovery.venues import open_data  # noqa: E402


def _countries(value: str | None) -> list[str] | None:
    if not value:
        return None
    codes = [c.strip().upper() for c in value.split(",") if c.strip()]
    bad = [c for c in codes if not re.fullmatch(r"[A-Z]{2}", c)]
    if bad:
        raise SystemExit(f"invalid country code(s): {', '.join(bad)}")
    return codes


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out-dir", help="release directory to create (must be new or empty)")
    p.add_argument("--countries", help="comma-separated ISO codes, e.g. IN,GB (default: every exported country)")
    p.add_argument("--dry-run", action="store_true", help="print counts and estimated sizes only")
    p.add_argument("--docs-only", action="store_true", help="write README/LICENSE/ATTRIBUTION/SCHEMA only")
    p.add_argument("--license-file", help="local copy of the official ODbL 1.0 plain text")
    p.add_argument("--repo-url", default=None, help="public repository URL (default: ROVA_OPEN_DATA_URL)")
    p.add_argument("--max-part-mb", type=float, default=open_data.DEFAULT_MAX_PART_BYTES / open_data.MIB)
    p.add_argument("--batch-size", type=int, default=open_data.DEFAULT_BATCH)
    a = p.parse_args(argv)
    countries = _countries(a.countries)
    max_bytes = int(a.max_part_mb * open_data.MIB)
    if max_bytes > 95 * open_data.MIB:
        print("warning: parts above 95 MiB cannot be committed to a GitHub git repository", file=sys.stderr)
    repo_url = a.repo_url or get_settings().open_data_url or open_data.REPO_URL_PLACEHOLDER

    if a.dry_run:
        res = asyncio.run(open_data.estimate(countries, max_bytes))
        print(json.dumps(res, indent=1))
        return 0
    if not a.out_dir:
        p.error("--out-dir is required (or use --dry-run)")
    odbl = open_data.fetch_license_text(a.license_file)
    if a.docs_only:
        docs = open_data.write_docs(Path(a.out_dir), odbl, repo_url)
        print(json.dumps(docs, indent=1))
        return 0
    opts = open_data.ExportOptions(
        out_dir=a.out_dir, countries=countries, max_part_bytes=max_bytes, batch=a.batch_size, repo_url=repo_url
    )
    manifest = asyncio.run(open_data.export(opts, odbl))
    print(json.dumps({"totals": manifest["totals"], "files": len(manifest["files"])}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
