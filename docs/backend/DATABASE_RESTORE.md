# Venue catalogue baseline: backup and restore

Re-importing from Geofabrik takes ≈ 40 GB of downloads and 2-3 hours, and it gives every venue a **new UUID**.
Venue ids stay stable only when a database is loaded from the canonical dump below. Background and measurements:
`venues/PRODUCTION_REPRODUCIBILITY.md` (path B and "Kiro Cloud sandbox restore").

## 1. Canonical baseline (adopted by the founder 2026-12-26)

| Item | Value |
|---|---|
| File | `rova_catalogue_sprint2.dump` (`pg_dump -Fc -Z 6 --data-only`, PostgreSQL 16) |
| Size | 1,764,804,800 bytes (1.64 GiB) |
| sha256 | `85c30d63fc24920438aa5142bf1e7f69686a73f0e14c03fef072865b9493ed21` (`venues/catalogue_baseline/rova_catalogue_sprint2.dump.sha256`) |
| Tables | `data_sources` (2), `places` (176,142), `destinations` (1,199,216), `destination_osm_refs` (1,211,072), `destination_photos` (0), `timezone_areas` (71,538), `venue_ingestion_runs` (16) |
| Content checksums | `venues/catalogue_baseline/source_checksums.txt`, produced by `venues/catalogue_baseline/verify_catalogue.sql` |
| Source | OSM extracts of 2026-12-24 21:21 UTC, rules v5 (`1b98e37ef4f3`), timezones `2026f` |
| Schema head | `0010` or later (`0011` adds only `besttime_*` tables) |
| Authorized location | Release `catalogue-2026-12-26` (id 498192967) in the **private** repository [`TirthC27/ROVA-DEV-DATA`](https://github.com/TirthC27/ROVA-DEV-DATA). Never committed to git history. $0. **Asset upload pending** (§ 2) |

### Content audit (2026-12-26)

The whole dump was decoded to SQL (4.33 GB) and searched:

* **No user data.** No user, auth, session, consent, footprint, wishlist, purchase or crowd-observation table is
  included. `destination_photos` is empty.
* **No BestTime data.** No `besttime_*` table. No BestTime venue ids (`ven_` + hex), no "besttime" text, no keys.
* **No credentials or secrets.** Neither BestTime key value occurs. There are no ROVA secrets, since none are
  stored in these tables.
* **Contact data.** 179 address-like strings are public venue contacts mapped in OSM. They appear in `name` (148
  rows where the mapper typed `@` or an address into the name), `website` (17), `opening_hours_raw` (8), and the
  localized and alternative names. Every one of these columns is already part of the public ODbL OpenData export.
  None of them is ROVA user data.
* Only two `data_sources` rows, both OpenStreetMap (`osm-destinations`, `osm-boundaries`).

### Existing destination references (verified 2026-12-26)

The repository contains 367 distinct UUIDs:

* The 31 in `besttime/coverage_sample.json` all resolve to baseline venues.
* The 330 in Sprint 1 audit records (`venues/b33_refresh_measurements.json`, `corrections_comparison.json`,
  `heritage2_correction.json`, `reproducibility_measurements.json`, `OPEN_DATA_EXPORT_PREVIEW.md`) are Sprint 1
  database ids. They are historical evidence only, and no code or test reads them.
* The rest are test constants, map-region ids or Android fixtures, not venue ids.
* `backend/scripts/ci/tz_db_checks.py` uses deterministic TEST ids that it creates itself.
* No Android build, demo seed or production database references catalogue ids.

Adopting the baseline therefore breaks no reference. From now on, venue ids are those of this dump.

## 2. Publishing status (2026-12-26)

| Step | Status |
|---|---|
| Repository `TirthC27/ROVA-DEV-DATA` created by the founder | Done; **private** (`visibility: private`, verified through the API) |
| Initial commit (`README.md` only; the repository was empty and a release needs a commit to tag) | Done: `f0153e4` |
| Release `catalogue-2026-12-26` (id 498192967) | Created as a **draft**, notes say "PENDING"; **no assets yet** |
| Upload the dump, `.sha256`, `source_checksums.txt`, `verify_catalogue.sql`; re-download; verify sha256; publish | **Blocked.** The Kiro sandbox GitHub connector does not support release asset uploads: the uploads endpoint is not proxied (HTTP 404), direct `uploads.github.com` calls have no credentials (HTTP 401), and `gh release upload` uses GraphQL, which the connector rejects |

To finish:

1. **Founder:** create a fine-grained personal access token on GitHub (Settings → Developer settings → Fine-grained
   tokens) with these settings:
   - resource owner `TirthC27`;
   - **repository access: only `ROVA-DEV-DATA`**;
   - permission **Contents: Read and write**;
   - expiry 7 days.
2. **Founder:** add it to the Kiro environment as the secret `ROVA_DEVDATA_GITHUB_TOKEN`. Do not paste it in chat.
3. **Agent:** run
   `ROVA_DEVDATA_REPO=TirthC27/ROVA-DEV-DATA backend/scripts/publish_catalogue_baseline.sh /projects/sandbox/.runtime/backup/rova_catalogue_sprint2.dump`.
   The script:
   - refuses to upload unless the repository is private;
   - uploads the four assets;
   - downloads the dump again and stops on any checksum mismatch;
   - publishes the release, which stays visible only to repository members.
4. **Founder:** revoke the token once the upload is verified, or keep a read-only variant for future restores.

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

# 2. Download the baseline (about 2 minutes). Needs ROVA_DEVDATA_GITHUB_TOKEN (Contents: read on ROVA-DEV-DATA) in the
#    Kiro environment; the sandbox connector cannot fetch release assets. The token is never printed.
mkdir -p /projects/sandbox/.runtime/backup && cd /projects/sandbox/.runtime/backup
H=(-H "Authorization: Bearer $ROVA_DEVDATA_GITHUB_TOKEN" -H "Accept: application/vnd.github+json")
REL=$(curl -fsS "${H[@]}" "https://api.github.com/repos/TirthC27/ROVA-DEV-DATA/releases/tags/catalogue-2026-12-26")
for name in rova_catalogue_sprint2.dump rova_catalogue_sprint2.dump.sha256; do
  id=$(echo "$REL" | NAME=$name python3 -c 'import json,os,sys; print(next(a["id"] for a in json.load(sys.stdin)["assets"] if a["name"]==os.environ["NAME"]))')
  curl -fsSL -H "Authorization: Bearer $ROVA_DEVDATA_GITHUB_TOKEN" -H "Accept: application/octet-stream" -o "$name" \
    "https://api.github.com/repos/TirthC27/ROVA-DEV-DATA/releases/assets/$id"
done
sha256sum -c rova_catalogue_sprint2.dump.sha256 && cd /projects/sandbox/ROVA/backend

# 3. Restore into an EMPTY database, migrate to head and verify against the baseline checksums (about 150 s).
scripts/with_local_pg.sh scripts/restore_catalogue.sh /projects/sandbox/.runtime/backup/rova_catalogue_sprint2.dump rova
```

`scripts/restore_catalogue.sh` performs these steps:

1. Checks the sha256.
2. Refuses a non-empty target.
3. Runs `alembic upgrade head`.
4. Restores with `pg_restore --data-only --single-transaction --disable-triggers`.
5. Resets the sequences and runs `VACUUM ANALYZE`.
6. Compares `verify_catalogue.sql` with `source_checksums.txt`. It exits non-zero on any mismatch.

It was tested on 2026-12-26: checksum ok, "catalogue identical to the baseline" in 152 s, 1,199,216 active venues.
The scratch database was dropped afterwards.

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
2. Generate new `source_checksums.txt` and `.sha256` files under `venues/catalogue_baseline/`.
3. Publish it as a new release tag. Keep the previous release.
4. Update § 1.
