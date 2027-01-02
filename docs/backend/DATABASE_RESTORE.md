# Venue catalogue baseline: backup and restore

Re-importing from Geofabrik takes ≈ 40 GB of downloads and 2-3 hours, and it gives every venue a **new UUID**.
Venue ids stay stable only when a database is loaded from the canonical dump below. Background and measurements:
`venues/PRODUCTION_REPRODUCIBILITY.md` (path B and "Kiro Cloud sandbox restore").

**Rule (founder, 2026-12-26).** The published release in § 1 is the canonical development database baseline.
Every new Kiro Cloud session that needs a catalogue database restores it first (§ 3). A full OSM re-import is
considered only when a restore has failed or is impossible, and only with founder approval.

## 1. Canonical baseline (rebuilt and published 2026-12-26)

| Item | Value |
|---|---|
| File | `rova_catalogue_2026-12-26.dump` (`pg_dump -Fc -Z 6 --data-only`, PostgreSQL 16) |
| Size | 1,763,946,338 bytes (1.64 GiB) |
| sha256 | `6b9c2fa9b5979ae6e71f3c841dd10c9c626c75f57c63718f9ad74b7a1af79db5` (`venues/catalogue_baseline/rova_catalogue_2026-12-26.dump.sha256`) |
| Tables | `data_sources` (2), `places` (176,141), `destinations` (1,199,311, all active), `destination_osm_refs` (1,211,168), `destination_photos` (0), `timezone_areas` (71,538), `venue_ingestion_runs` (18) |
| Content checksums | `venues/catalogue_baseline/source_checksums.txt`, produced by `venues/catalogue_baseline/verify_catalogue.sql` |
| Source | OSM extracts of 2026-12-25 21:21:35 UTC (13 Geofabrik extracts, 14 countries), rules v5 (`1b98e37ef4f3`), timezones `2026f` |
| Schema head | `0013`: the Sprint 4.5 restore of the dump verified `alembic_version` 0013 (T-A02). The code head is `0014` (consent generation, Sprint 4.5 DEF-04). After the restore, `alembic upgrade head` applies 0014. |
| Location | Release `catalogue-2026-12-26` (id 498192967), **published** 2026-12-26 12:10 UTC, in the **private** repository [`TirthC27/ROVA-DEV-DATA`](https://github.com/TirthC27/ROVA-DEV-DATA). Never committed to git history. $0 |
| Release assets | `rova_catalogue_2026-12-26.dump` (asset 946235051), `rova_catalogue_2026-12-26.dump.sha256`, `source_checksums.txt`, `verify_catalogue.sql` |
| Measurements | `venues/catalogue_baseline/rebuild_2026-12-26.json` |

Why a rebuild: the first verified dump (`rova_catalogue_sprint2.dump`, sha256 `85c30d63…`, § 5) existed only on the
disk of an earlier sandbox and was lost with it before it could be uploaded. The founder approved a rebuild with
the same pipeline and rules on 2026-12-26. Rebuild, dump, upload, re-download, checksum check, restore test and
publication all ran in one Kiro Cloud session.

### Rebuild checks (2026-12-26)

* **Coverage.** All 13 extracts (14 countries) imported with rules v5. Active venues per country differ from the
  lost baseline by 0 to +23, because the OSM data is one day newer (+95 in total: 1,199,311 against 1,199,216).
  Five runs were interrupted by the 30-minute tool-call limit and retried (runs 8, 11, 14, 16, 17; recorded as
  `failed`).
* **Boundaries.** 785,062 mapped, 3,001 associated, 411,248 point-only: 65.7 % coverage, the same as Sprint 1.
  Per country 53.2 % (AE) to 78.8 % (CA).
* **Integrity.** 0 invalid destination or place geometries, 0 mapped venues whose point lies outside the
  boundary, 0 orphan or duplicate OSM refs, 0 venues without an OSM ref, 0 unknown data sources, 0 simulated data
  sources, 0 running imports, 7 of 7 `destinations` indexes valid. 72 active venues have no timezone (the
  documented exceptions, `venues/TIMEZONE_EXCEPTIONS.md`). 149 have no admin place.
* **Timezones.** `timezone_areas` has the same checksum as in the lost baseline (`a13b55ce…`).

### Content audit (2026-12-26)

The whole dump was decoded to SQL (4.33 GB) and searched:

* **No user data.** The dump holds only the 7 catalogue tables. There is no user, auth, session, consent,
  footprint, wishlist, purchase, entitlement or crowd table. `destination_photos` is empty.
* **No BestTime data.** No `besttime_*` table, no "besttime" text, no BestTime venue ids (`ven_` + hex).
* **No credentials or secrets.** Neither BestTime key value and not the GitHub token value. No `pri_`/`pub_` key
  patterns, GitHub or AWS key patterns, private key blocks, JWTs, or database URLs with passwords.
* **Contact data.** 9 e-mail-like strings, all in `destinations`. They are public venue contacts mapped in OSM and
  are already part of the public ODbL export. None of them is ROVA user data.
* Only two `data_sources` rows, both OpenStreetMap (`osm-destinations`, `osm-boundaries`), not simulated.
* `venue_ingestion_runs.stats.host` records the sandbox's internal host name. That is not a secret.

### Existing destination references (checked 2026-12-26 before adopting the rebuild)

A re-import gives every venue a new UUID. None of the 371 distinct UUIDs in the repository resolves in the
rebuilt catalogue, and none of them needs to:

* The 31 in `besttime/coverage_sample.json` were ids of the lost baseline. They are BestTime coverage evidence.
  `scripts/besttime_coverage.py` selects venues by name and only writes this file, and no code or test reads it.
  `venues/catalogue_baseline/coverage_sample_id_crosswalk.json` maps all 31 to the rebuilt ids:
  - 23 exact matches (country, name, category, admin region, locality);
  - 5 matches on country, name and admin region, where the category or locality changed;
  - 3 manual matches with medium confidence: The Dubai Mall (the OSM display name is now "دبي مول"), Islamic Arts
    Museum Malaysia (now "Muzium Kesenian Islam Malaysia") and Englischer Garten (the Munich park, one of 4 in Bayern).

  No BestTime request was made to build it. The BestTime matches themselves (`besttime_*` rows) lived only in the
  lost sandbox database, so after a restore venues are matched again on first demand (§ 3).
* The 330 in Sprint 1 audit records (`venues/b33_refresh_measurements.json`, `corrections_comparison.json`,
  `heritage2_correction.json`, `reproducibility_measurements.json`, `OPEN_DATA_EXPORT_PREVIEW.md`) are Sprint 1
  database ids. They are historical evidence only, and no code or test reads them.
* The rest are test constants, map-region ids or Android fixtures, not venue ids.
  `backend/scripts/ci/tz_db_checks.py` creates its own deterministic TEST ids.
* No Android build, demo seed, production database or published export references catalogue ids. The lost
  baseline was never uploaded or restored anywhere else, and the ODbL export has not been published.

Adopting the rebuilt baseline therefore breaks no reference. From now on, venue ids are those of
`rova_catalogue_2026-12-26.dump`.

## 2. Publishing record (2026-12-26)

| Step | Result |
|---|---|
| Repository `TirthC27/ROVA-DEV-DATA` | **Private** (`visibility: private` through the API; anonymous API request for the release: HTTP 404) |
| Upload (`backend/scripts/publish_catalogue_baseline.sh <dump> upload`, token `ROVA_DEVDATA_GITHUB_TOKEN`) | 4 assets in draft release 498192967; upload and download took 130 s |
| Re-download and sha256 | Downloaded copy `6b9c2fa9…af79db5`, the same as the local dump and GitHub's asset digest. The 3 small assets are byte-identical |
| Restore test of the **downloaded copy** (`scripts/restore_catalogue.sh`, scratch database) | Checksum ok; "catalogue identical to the baseline" in 176 s; 1,199,311 active venues; 7 of 7 indexes valid; Goa 10 km nearby uses `idx_destinations_location` (52 ms); API nearby, bbox, detail and boundary return 200. The scratch database was dropped |
| Publish (`publish_catalogue_baseline.sh <dump> publish`; re-checks privacy, asset size and digest first) | Published 2026-12-26 12:10:01 UTC; tag on `main` of ROVA-DEV-DATA |

The first upload attempt found a script bug. The re-download asked for the asset with a second `Accept` header,
but curl kept the JSON `Accept` from the header file. GitHub therefore returned the asset's metadata (1,698 bytes)
instead of its bytes, and the checksum check stopped the script. Nothing was published. The script now uses a
separate download header file. The upload was then repeated and verified.

The script passes the token to curl through a mode-600 header file, so the token never appears in the command
line, in logs or in commits.

**Token.** The write token was used only for this upload, and it was also exposed in the session's tool output
(`security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md`). From now on, `ROVA_DEVDATA_GITHUB_TOKEN` is a
fine-grained token with **Contents: Read-only** on `ROVA-DEV-DATA` only, and restores (§ 3) need nothing more. To
check a session's token without changing anything, request
`POST /repos/TirthC27/ROVA-DEV-DATA/git/refs` with an all-zero sha:

* HTTP 403: the token is read-only;
* HTTP 422: the token can write, so stop and ask the founder.

Uploading a new baseline (§ 4) needs a separate, short-lived write token that the founder issues for that task.

**Local copies.** On 2026-12-26 the release was downloaded once more and checked:
* `sha256sum -c` OK;
* byte-identical to the local dump;
* GitHub digest equal.

Then the local dumps, both copies, and the 38 GB of OSM extracts were deleted from the sandbox. The release is the
only copy.

GitHub limits release assets to < 2 GiB per file, with no total-size or bandwidth quota
([docs](https://docs.github.com/en/repositories/releasing-projects-on-github/about-releases), fetched 2026-12-26).
A larger future dump must be split (`split -b 1900M`) and joined with `cat` before restoring.

Never attach a dump to the public `ROVA-OpenData` repository or to `TirthC27/ROVA`.

## 3. Restore in a new Kiro Cloud session

```bash
# 1. Runtime (once per sandbox): PostgreSQL 16 + PostGIS 3.4 from conda-forge and a cluster on port 55432,
#    exactly as in venues/PRODUCTION_REPRODUCIBILITY.md ("Kiro Cloud sandbox restore").
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
cd /projects/sandbox/ROVA/backend && uv sync

# 2. Download the baseline (11 s measured on 2026-12-26). Needs ROVA_DEVDATA_GITHUB_TOKEN (read-only, Contents on ROVA-DEV-DATA) in the
#    Kiro environment; the sandbox connector cannot fetch release assets. The token is never printed.
mkdir -p /projects/sandbox/.runtime/backup && cd /projects/sandbox/.runtime/backup
H=(-H "Authorization: Bearer $ROVA_DEVDATA_GITHUB_TOKEN" -H "Accept: application/vnd.github+json")
REL=$(curl -fsS "${H[@]}" "https://api.github.com/repos/TirthC27/ROVA-DEV-DATA/releases/tags/catalogue-2026-12-26")
for name in rova_catalogue_2026-12-26.dump rova_catalogue_2026-12-26.dump.sha256; do
  id=$(echo "$REL" | NAME=$name python3 -c 'import json,os,sys; print(next(a["id"] for a in json.load(sys.stdin)["assets"] if a["name"]==os.environ["NAME"]))')
  curl -fsSL -H "Authorization: Bearer $ROVA_DEVDATA_GITHUB_TOKEN" -H "Accept: application/octet-stream" -o "$name" \
    "https://api.github.com/repos/TirthC27/ROVA-DEV-DATA/releases/assets/$id"
done
sha256sum -c rova_catalogue_2026-12-26.dump.sha256 && cd /projects/sandbox/ROVA/backend

# 3. Restore into an EMPTY database, verify against the baseline checksums and migrate to head (about 150 s).
scripts/with_local_pg.sh scripts/restore_catalogue.sh /projects/sandbox/.runtime/backup/rova_catalogue_2026-12-26.dump rova
```

`scripts/restore_catalogue.sh` performs these steps:

1. Checks the sha256 against the committed `<dump name>.sha256` (it refuses a dump without one).
2. Refuses a non-empty target.
3. Runs `alembic upgrade 0017`, the schema the baseline checksums were taken at.
4. Restores with `pg_restore --data-only --single-transaction --disable-triggers`.
5. Resets the sequences and runs `VACUUM ANALYZE`.
6. Compares `verify_catalogue.sql` with `source_checksums.txt`. It exits non-zero on any mismatch.
7. Runs `alembic upgrade head`, so data migrations also apply to the restored rows (`rd04` makes imported,
   unreviewed opening hours `unknown`).

A manual restore must keep this order: load at `0017`, then upgrade to head.

Tested on 2026-12-26 with the copy downloaded from the release: checksum ok, "catalogue identical to the baseline"
in 176 s, 1,199,311 active venues. The scratch database was dropped afterwards (§ 2).

Rules:

* Never "repair" a restore by running the importer against an empty database; that creates new UUIDs.
* Refreshing an existing restored database with `scripts/venue_refresh.sh` is fine. It keeps ids (stable-id
  resolution).
* BestTime tables are not part of the baseline. After a restore, venues are matched again on first demand,
  costing ≈ 2 credits each. Do not dump or upload `besttime_*` tables until BestTime confirms that storing its
  venue ids is permitted (clarification e-mail, question 8).
* Production uses the same script on the approved host, from the same dump, at the same migration head.

## 4. Updating the baseline

Create a new baseline only after a deliberate catalogue change, for example a new rules version, imported on top
of a restored baseline so ids are kept:

1. Create the dump with path B (`venues/PRODUCTION_REPRODUCIBILITY.md`).
2. Move the current `<dump>.sha256` and `source_checksums.txt` into `venues/catalogue_baseline/history/<date>_<sha prefix>/`
   (with `git mv`, so their history is kept), then generate the new files under `venues/catalogue_baseline/`.
3. Upload with `publish_catalogue_baseline.sh <dump> upload` under a **new** release tag
   (`ROVA_DEVDATA_TAG=catalogue-<date>`). Restore-test the downloaded copy, then run `... publish`. Keep the
   previous release.
4. Update § 1 and move the old § 1 record to § 5.

## 5. Superseded baseline records (kept for history)

### 2026-12-26: `rova_catalogue_sprint2.dump` (never published; lost)

Adopted by the founder on 2026-12-26, then superseded the same day by the rebuild in § 1, because the file existed
only on the disk of an earlier sandbox and was lost before upload. Its checksum files are kept in
`venues/catalogue_baseline/history/2026-12-26_sprint2_85c30d63_unpublished/`.

| Item | Value |
|---|---|
| File | `rova_catalogue_sprint2.dump` (`pg_dump -Fc -Z 6 --data-only`, PostgreSQL 16) |
| Size | 1,764,804,800 bytes |
| sha256 | `85c30d63fc24920438aa5142bf1e7f69686a73f0e14c03fef072865b9493ed21` |
| Tables | `data_sources` (2), `places` (176,142), `destinations` (1,199,216), `destination_osm_refs` (1,211,072), `destination_photos` (0), `timezone_areas` (71,538), `venue_ingestion_runs` (16) |
| Source | OSM extracts of 2026-12-24 21:21 UTC, rules v5 (`1b98e37ef4f3`), timezones `2026f`; schema head `0010` |
| Verification then | Content audit (no user, BestTime or secret data; 179 address-like OSM contact strings), reference check (the 31 coverage-sample ids resolved), restore test in 152 s with identical checksums |
| Status | Draft release `catalogue-2026-12-26` was created for it, but no asset was ever uploaded. The upload was first blocked by the sandbox connector (release uploads unsupported) and then by the loss of the file. The release now carries the rebuilt dump (§ 1) |
