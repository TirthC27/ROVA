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
  Its tables are unlogged: after a PostgreSQL crash they are emptied and built again.
- Full run of 1,199,311 records (8 CPUs): about 9 minutes with the spatial tables already built; peak memory
  4.9 GB PostgreSQL and 1.4 GB Python (PSS), 1 GB PostgreSQL temporary files, about 1 GB of output.
- A changed input, rule, code or chunk size invalidates completed partitions. The spatial tables are rebuilt only
  when the input or the spatial rules and code change.

Incremental runs reprocess changed records and their neighbours into a new directory:

    uv run --group ingest python -m app.domains.discovery.venues.global_processing.incremental PREVIOUS NEW

Leisure businesses catalogued as `tourist_attraction` or `landmark` are proposed as `entertainment` with local
relevance (rule `category.entertainment_name`, confidence LOW). `arcade` and `bowling` are not enough on their own,
because they also name architecture, shopping arcades, streets, landforms and people. They count only when the record
has no subcategory and the name is the bare word or has a facility cue (games, amusement, VR, bowling alley, lanes,
ten-pin and so on). `bowling` also counts when no word points to another sense (hill, rocks, street, memorial and so
on). Otherwise the source classification is kept. An amusement arcade whose name has no cue therefore stays a
tourist attraction. The word lists are in `config/semantic.yaml`.

A rule or code change makes the incremental command above run everything. For a change to per-record rules only,
reprocess the affected ids and merge their per-record rows into a copy of the earlier output; spatial results do not
depend on these rules.

Output layout: `01_MASTER` (one row per destination, original values beside proposals), `02_ELIGIBILITY`,
`03_DUPLICATES`, `04_GEOGRAPHY`, `05_CLASSIFICATION` (Parquet, Zstandard), `06_REPORTS` (summary, statistics,
manifest, validation results) and `07_RECOVERY` (checkpoints, rule files, resume command). The output holds
catalogue records and must stay private.

Limits: original OpenStreetMap tags are not retained, so access and residential findings rest on names, categories
and geometry. They are suspicions for review; only an existing manual decision restricts a record. No accuracy is
measured because there are no verified labels.
