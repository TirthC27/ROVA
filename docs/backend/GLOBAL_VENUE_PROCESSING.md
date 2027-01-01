# Global venue processing

Offline, deterministic analysis of the venue catalogue. It reads the catalogue tables and writes analytical tables
to a separate schema and files to an output directory. It refuses any database that is not local and named
`*disposable*` or `*test*`. It makes no network calls and publishes nothing.

From `backend/`, with `ROVA_DATABASE_URL` set to the disposable database (restore: `DATABASE_RESTORE.md`):

    uv run --group ingest python scripts/venue_global_process.py --all --output-directory DIR
    uv run --group ingest python scripts/venue_global_process.py --all --output-directory DIR --resume
    uv run --group ingest python scripts/venue_global_process.py --verify   --output-directory DIR
    uv run --group ingest python scripts/venue_global_process.py --validate --output-directory DIR

- `--country XX` (repeatable) or `--ids-file FILE` restrict a run; `--dry-run` only plans; `--export` republishes
  from completed parts; `--launch-shortlist CSV` adds a summary of the listed `catalogue_id`s.
- The connection pool needs at least 6 connections (the spatial stage runs batches in parallel).
- The spatial stage covers the whole catalogue, took about 28 minutes on 8 CPUs, and needs about 6 GB in the
  database. It resumes after the last committed step, so an interrupted run is repeated with `--resume`.
- A changed input, rule, code or chunk size invalidates completed partitions. The spatial tables are rebuilt only
  when the input or the spatial rules and code change.

Incremental runs reprocess changed records and their neighbours into a new directory:

    uv run --group ingest python -m app.domains.discovery.venues.global_processing.incremental PREVIOUS NEW

Output layout: `01_MASTER` (one row per destination, original values beside proposals), `02_ELIGIBILITY`,
`03_DUPLICATES`, `04_GEOGRAPHY`, `05_CLASSIFICATION` (Parquet, Zstandard), `06_REPORTS` (summary, statistics,
manifest, validation results) and `07_RECOVERY` (checkpoints, rule files, resume command). The output holds
catalogue records and must stay private.

Limits: original OpenStreetMap tags are not retained, so access and residential findings rest on names, categories
and geometry. They are suspicions for review; only an existing manual decision restricts a record. No accuracy is
measured because there are no verified labels.
