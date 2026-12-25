# Docker timezone validation (blocker B-34)

**Result: PASS.** The production image built from `backend/Dockerfile` contains a usable and current IANA tz
database (tzdb **2026f**). All checks below passed in GitHub Actions. No change to the Dockerfile or to the Python
dependencies was needed.

| | |
|---|---|
| Workflow | [`.github/workflows/docker-timezones.yml`](../../../.github/workflows/docker-timezones.yml) |
| Helpers | [`backend/scripts/ci/`](../../../backend/scripts/ci/) (mounted into the container; `scripts/` is not in the image) |
| Run | [51778480986](https://github.com/TirthC27/ROVA/actions/runs/51778480986), job 160072106728, event `push`, commit `cf7d986`, 2026-12-25 11:33–11:36 UTC |
| Artifact | `docker-timezones-summary` (`summary.json` plus one JSON file per step, the restore fingerprints and the API container log), kept 30 days |
| Runner | ubuntu-24.04, service `postgis/postgis:16-3.4` |

What the run validated, in order:

1. The image: its size, Python version and tz database. Every one of the 419 tzids in the timezone-boundary-builder
   release must load with `zoneinfo`. UTC offsets at 145 fixed instants must match hard-coded IANA values, and the
   `open_now` daylight-saving assertions must pass against the image's own code.
2. A fresh database migrated by the image. The 2026f timezone release is loaded with `timezones.load()`. Then 36
   TEST venues are inserted, `timezones.backfill()` runs, and every venue's timezone is asserted.
3. Backup and restore: `pg_dump -Fc --data-only` of the venue tables, restored into a second database migrated by
   the image. The run checks that the fingerprints are identical and that a lookup on the restored database works.
4. The API container from the image running against the restored database: health checks, list near New York,
   and details with verified opening hours, comparing `opening_hours.timezone` and `open_now`.
5. A JSON summary, printed in the log and uploaded as an artifact.

## Image

| Property | Value |
|---|---|
| Image id | `sha256:2f3e99b8a76b17cb7de24d2cdcdaf7aadf0d101181cc6c51a20df47e6b76f806` |
| Size (uncompressed, `docker image inspect`) | 513,974,695 bytes (490.2 MiB) |
| Base / OS | `python:3.12-slim` → Debian GNU/Linux 13 (trixie) |
| Python | 3.12.16 |
| Runtime user | `rova` (uid 10001) |
| tz database | `/usr/share/zoneinfo/tzdata.zi` = **2026f**. The Debian package is `tzdata 2026f-0+deb13u1` (trixie-updates). The PyPI `tzdata` package is not installed. |
| `zoneinfo.TZPATH` | `/usr/share/zoneinfo`, `/usr/lib/zoneinfo`, `/usr/share/lib/zoneinfo`, `/etc/zoneinfo` |
| `zoneinfo.available_timezones()` | 486 |
| Dataset tzids (2026f release) | 419. All 419 load, all are found in `/usr/share/zoneinfo`, and 0 are missing from `available_timezones()`. |

The official `python:3.12-slim` image installs Debian's `tzdata` explicitly in its own Dockerfile. Debian 13 no
longer ships it in the base system. Adding the PyPI `tzdata` package would not change anything here: `zoneinfo`
reads `TZPATH` first and uses the package only for keys that `TZPATH` does not have. If the system database ever went
stale, the package alone would therefore not fix it. You would also need `PYTHONTZPATH=` or a refreshed base image.

The 486 zones (598 with a full tzdata including the `backward` links) match Debian 13, which moved legacy aliases
such as `US/Eastern` to the separate `tzdata-legacy` package, not installed here. This has no impact today. Every tz
id in the 2026f dataset, in `venues/config/countries.yaml` and in `app/` is present in the image (checked). A legacy
alias supplied from outside would fail in the image, though.

### Why the version matters in December 2026

tzdb 2026b to 2026f changed current offsets. **British Columbia** (2026b), **Alberta** (2026c), **Northwest
Territories** (2026d) and **Manitoba** (2026e) stay on summer time permanently. **Cuba** (2026f) did not fall back
on 2026-11-01, and **Morocco** (2026c) moved to permanent +00. An image with an older tz database would compute
`open_now` one hour wrong for Vancouver, Edmonton, Inuvik, Winnipeg, Havana and Casablanca right now. The workflow
therefore fails if the image's tz database is older than 2026f (`MIN_TZDB_VERSION` in `tz_expectations.py`).

**Negative control** (local, not CI): the same `tz_image_checks.py` run against tzdata **2025b** (PyPI
`tzdata==2025.2`, `PYTHONTZPATH=`) fails 12 checks: the version gate, six December offsets (Winnipeg, Edmonton,
Inuvik, Vancouver, Havana, Casablanca), three non-transitions on 2026-11-01, and the Vancouver and Edmonton `open_now`
cases. So the checks do detect a stale database.

## DST and offset checks (zoneinfo in the image)

The expected values are hard-coded in `backend/scripts/ci/tz_expectations.py` from the IANA rules. The module
docstring lists each rule with its source release. Before committing them, they were cross-checked against a tzdb
2026f build: 0 mismatches over 167 values, plus the API offset timelines compared every 30 minutes over
2026–2027. **All 145 checks passed in the image** (123 seasonal and 22 transition checks).

### Fixed instants (expected / observed)

| Zone | 2026-01-15 12:00Z | 2026-07-15 12:00Z | 2026-12-15 12:00Z | OK |
|---|---|---|---|---|
| America/New_York | -05:00 / -05:00 | -04:00 / -04:00 | -05:00 / -05:00 | yes |
| America/Chicago | -06:00 / -06:00 | -05:00 / -05:00 | -06:00 / -06:00 | yes |
| America/Denver | -07:00 / -07:00 | -06:00 / -06:00 | -07:00 / -07:00 | yes |
| America/Phoenix (no DST) | -07:00 / -07:00 | -07:00 / -07:00 | -07:00 / -07:00 | yes |
| America/Los_Angeles | -08:00 / -08:00 | -07:00 / -07:00 | -08:00 / -08:00 | yes |
| America/Anchorage | -09:00 / -09:00 | -08:00 / -08:00 | -09:00 / -09:00 | yes |
| Pacific/Honolulu | -10:00 / -10:00 | -10:00 / -10:00 | -10:00 / -10:00 | yes |
| America/St_Johns | -03:30 / -03:30 | -02:30 / -02:30 | -03:30 / -03:30 | yes |
| America/Halifax | -04:00 / -04:00 | -03:00 / -03:00 | -04:00 / -04:00 | yes |
| America/Toronto | -05:00 / -05:00 | -04:00 / -04:00 | -05:00 / -05:00 | yes |
| America/Winnipeg (2026e) | -06:00 / -06:00 | -05:00 / -05:00 | -05:00 / -05:00 | yes |
| America/Regina | -06:00 / -06:00 | -06:00 / -06:00 | -06:00 / -06:00 | yes |
| America/Edmonton (2026c) | -07:00 / -07:00 | -06:00 / -06:00 | -06:00 / -06:00 | yes |
| America/Inuvik (2026d) | -07:00 / -07:00 | -06:00 / -06:00 | -06:00 / -06:00 | yes |
| America/Vancouver (2026b) | -08:00 / -08:00 | -07:00 / -07:00 | -07:00 / -07:00 | yes |
| America/Whitehorse | -07:00 / -07:00 | -07:00 / -07:00 | -07:00 / -07:00 | yes |
| America/Havana (2026f) | -05:00 / -05:00 | -04:00 / -04:00 | -04:00 / -04:00 | yes |
| Africa/Casablanca (2026c) | +01:00 / +01:00 | +01:00 / +01:00 | +00:00 / +00:00 | yes |
| Australia/Sydney | +11:00 / +11:00 | +10:00 / +10:00 | +11:00 / +11:00 | yes |
| Australia/Brisbane (no DST) | +10:00 / +10:00 | +10:00 / +10:00 | +10:00 / +10:00 | yes |
| Australia/Adelaide | +10:30 / +10:30 | +09:30 / +09:30 | +10:30 / +10:30 | yes |
| Australia/Broken_Hill | +10:30 / +10:30 | +09:30 / +09:30 | +10:30 / +10:30 | yes |
| Australia/Darwin | +09:30 / +09:30 | +09:30 / +09:30 | +09:30 / +09:30 | yes |
| Australia/Perth | +08:00 / +08:00 | +08:00 / +08:00 | +08:00 / +08:00 | yes |
| Australia/Eucla | +08:45 / +08:45 | +08:45 / +08:45 | +08:45 / +08:45 | yes |
| Australia/Lord_Howe (30-min DST) | +11:00 / +11:00 | +10:30 / +10:30 | +11:00 / +11:00 | yes |
| Europe/Berlin | +01:00 / +01:00 | +02:00 / +02:00 | +01:00 / +01:00 | yes |
| Europe/London | +00:00 / +00:00 | +01:00 / +01:00 | +00:00 / +00:00 | yes |
| Europe/Paris | +01:00 / +01:00 | +02:00 / +02:00 | +01:00 / +01:00 | yes |
| Europe/Madrid | +01:00 / +01:00 | +02:00 / +02:00 | +01:00 / +01:00 | yes |
| Atlantic/Canary | +00:00 / +00:00 | +01:00 / +01:00 | +00:00 / +00:00 | yes |
| Indian/Reunion | +04:00 / +04:00 | +04:00 / +04:00 | +04:00 / +04:00 | yes |
| America/Martinique | -04:00 / -04:00 | -04:00 / -04:00 | -04:00 / -04:00 | yes |
| Asia/Kolkata | +05:30 / +05:30 | +05:30 / +05:30 | +05:30 / +05:30 | yes |
| Asia/Kathmandu | +05:45 / +05:45 | +05:45 / +05:45 | +05:45 / +05:45 | yes |
| Asia/Singapore | +08:00 / +08:00 | +08:00 / +08:00 | +08:00 / +08:00 | yes |
| Asia/Dubai | +04:00 / +04:00 | +04:00 / +04:00 | +04:00 / +04:00 | yes |
| Asia/Manila | +08:00 / +08:00 | +08:00 / +08:00 | +08:00 / +08:00 | yes |
| Indian/Kerguelen | +05:00 / +05:00 | +05:00 / +05:00 | +05:00 / +05:00 | yes |
| Etc/GMT-5 | +05:00 / +05:00 | +05:00 / +05:00 | +05:00 / +05:00 | yes |
| Etc/GMT-8 | +08:00 / +08:00 | +08:00 / +08:00 | +08:00 / +08:00 | yes |

### 2026 transitions (offset 1 s before → at the instant)

| Zone | Instant (UTC) | Rule | Expected | Observed | OK |
|---|---|---|---|---|---|
| America/New_York | 2026-03-08 07:00 | US spring forward 02:00 EST | -05:00 → -04:00 | -05:00 → -04:00 | yes |
| America/New_York | 2026-11-01 06:00 | US fall back 02:00 EDT | -04:00 → -05:00 | -04:00 → -05:00 | yes |
| America/Los_Angeles | 2026-03-08 10:00 | US spring forward 02:00 PST | -08:00 → -07:00 | -08:00 → -07:00 | yes |
| America/Los_Angeles | 2026-11-01 09:00 | US fall back 02:00 PDT | -07:00 → -08:00 | -07:00 → -08:00 | yes |
| America/Phoenix | 2026-03-08 09:00 | Arizona: no DST (Denver changes here) | -07:00 → -07:00 | -07:00 → -07:00 | yes |
| America/St_Johns | 2026-03-08 05:30 | Newfoundland spring forward 02:00 NST | -03:30 → -02:30 | -03:30 → -02:30 | yes |
| America/St_Johns | 2026-11-01 04:30 | Newfoundland fall back 02:00 NDT | -02:30 → -03:30 | -02:30 → -03:30 | yes |
| America/Vancouver | 2026-03-08 10:00 | BC last spring forward | -08:00 → -07:00 | -08:00 → -07:00 | yes |
| America/Vancouver | 2026-11-01 09:00 | BC no fall back (2026b) | -07:00 → -07:00 | -07:00 → -07:00 | yes |
| America/Edmonton | 2026-11-01 08:00 | Alberta no fall back (2026c) | -06:00 → -06:00 | -06:00 → -06:00 | yes |
| America/Winnipeg | 2026-11-01 07:00 | Manitoba no fall back (2026e) | -05:00 → -05:00 | -05:00 → -05:00 | yes |
| Europe/Berlin | 2026-03-29 01:00 | EU spring forward 01:00 UTC | +01:00 → +02:00 | +01:00 → +02:00 | yes |
| Europe/Berlin | 2026-10-25 01:00 | EU fall back 01:00 UTC | +02:00 → +01:00 | +02:00 → +01:00 | yes |
| Europe/London | 2026-03-29 01:00 | UK spring forward 01:00 UTC | +00:00 → +01:00 | +00:00 → +01:00 | yes |
| Europe/London | 2026-10-25 01:00 | UK fall back 01:00 UTC | +01:00 → +00:00 | +01:00 → +00:00 | yes |
| Australia/Sydney | 2026-04-04 16:00 | DST ends 03:00 AEDT 2026-04-05 | +11:00 → +10:00 | +11:00 → +10:00 | yes |
| Australia/Sydney | 2026-10-03 16:00 | DST starts 02:00 AEST 2026-10-04 | +10:00 → +11:00 | +10:00 → +11:00 | yes |
| Australia/Adelaide | 2026-04-04 16:30 | DST ends 03:00 ACDT | +10:30 → +09:30 | +10:30 → +09:30 | yes |
| Australia/Adelaide | 2026-10-03 16:30 | DST starts 02:00 ACST | +09:30 → +10:30 | +09:30 → +10:30 | yes |
| Australia/Brisbane | 2026-04-04 16:00 | Queensland: no DST | +10:00 → +10:00 | +10:00 → +10:00 | yes |
| Australia/Lord_Howe | 2026-04-04 15:00 | DST ends 02:00 +11 | +11:00 → +10:30 | +11:00 → +10:30 | yes |
| Australia/Lord_Howe | 2026-10-03 15:30 | DST starts 02:00 +10:30 | +10:30 → +11:00 | +10:30 → +11:00 | yes |

### `open_now` daylight-saving cases (the image's `service.opening_hours()`)

The pytest dev dependencies are not in the image, so the four assertions of
`tests/test_venue_corrections.py::test_open_now_follows_daylight_saving_time` are re-implemented in
`tz_image_checks.py`, together with cases for the 2026 changes and for hours that cross midnight. The checks call
the image's own `app.domains.discovery.service.opening_hours()`. **9 of 9 cases passed.**

| Zone | UTC instant | Local time | Expected | Observed |
|---|---|---|---|---|
| America/New_York (Thu 09:00–17:00) | 2026-01-15 14:30 | 09:30 EST | open | open |
| America/New_York | 2026-01-15 13:30 | 08:30 EST | closed | closed |
| America/New_York | 2026-07-16 13:30 | 09:30 EDT | open | open |
| America/New_York | 2026-07-16 21:30 | 17:30 EDT | closed | closed |
| America/Vancouver (Thu 09:00–17:00) | 2026-12-17 16:30 | 09:30 MST (stale tzdb: 08:30, closed) | open | open |
| America/Edmonton (Thu 09:00–17:00) | 2026-12-17 23:30 | 17:30 CST (stale tzdb: 16:30, open) | closed | closed |
| Australia/Sydney (Sun 10:00–11:00) | 2026-01-17 23:30 | Sun 10:30 AEDT | open | open |
| Australia/Sydney | 2026-07-18 23:30 | Sun 09:30 AEST | closed | closed |
| Australia/Lord_Howe (Fri 22:00–01:00) | 2026-07-17 13:45 | Sat 00:15 (+10:30) | open | open |

## Coordinate → timezone lookup (DB1)

Steps: `alembic upgrade head` in the image (1 s). Then `timezones.load()` of the 2026f release
(`timezones.geojson.zip`, sha256 `2d160501…ac20c3`, verified) took 72 s including container start and parsing
173 MB of JSON. It loaded 419 zones into 71,531 subdivided `timezone_areas` parts, all with release `2026f`. Next,
36 TEST venues were inserted through SQL. The data source is `test-ci-timezones` (not simulated), every name starts
with `TEST`, and the ids are deterministic uuid5 values. Finally `timezones.backfill()` ran: 32 venues matched by
polygon, 0 by the nearest polygon within 25 km, 32 rows changed and 4 stayed unresolved, exactly as expected.
**36 of 36 assertions passed.**

| Country | Venue (TEST) | lat, lon | Expected | Observed |
|---|---|---|---|---|
| US | New York Times Square | 40.7580, -73.9855 | America/New_York | America/New_York |
| US | Chicago Loop | 41.8781, -87.6298 | America/Chicago | America/Chicago |
| US | Denver Civic Center | 39.7392, -104.9903 | America/Denver | America/Denver |
| US | Phoenix Downtown | 33.4484, -112.0740 | America/Phoenix | America/Phoenix |
| US | Los Angeles City Hall | 34.0522, -118.2437 | America/Los_Angeles | America/Los_Angeles |
| US | Anchorage Downtown | 61.2181, -149.9003 | America/Anchorage | America/Anchorage |
| US | Honolulu Downtown | 21.3069, -157.8583 | Pacific/Honolulu | Pacific/Honolulu |
| CA | St. John's Downtown | 47.5615, -52.7126 | America/St_Johns | America/St_Johns |
| CA | Halifax Downtown | 44.6488, -63.5752 | America/Halifax | America/Halifax |
| CA | Toronto City Hall | 43.6532, -79.3832 | America/Toronto | America/Toronto |
| CA | Winnipeg Downtown | 49.8951, -97.1384 | America/Winnipeg | America/Winnipeg |
| CA | Regina Downtown | 50.4452, -104.6189 | America/Regina | America/Regina |
| CA | Edmonton Downtown | 53.5461, -113.4938 | America/Edmonton | America/Edmonton |
| CA | Vancouver Downtown | 49.2827, -123.1207 | America/Vancouver | America/Vancouver |
| CA | Whitehorse Downtown | 60.7212, -135.0568 | America/Whitehorse | America/Whitehorse |
| AU | Sydney Opera House | -33.8568, 151.2153 | Australia/Sydney | Australia/Sydney |
| AU | Brisbane CBD | -27.4698, 153.0251 | Australia/Brisbane | Australia/Brisbane |
| AU | Adelaide CBD | -34.9285, 138.6007 | Australia/Adelaide | Australia/Adelaide |
| AU | Darwin CBD | -12.4634, 130.8456 | Australia/Darwin | Australia/Darwin |
| AU | Perth CBD | -31.9505, 115.8605 | Australia/Perth | Australia/Perth |
| AU | Eucla | -31.6772, 128.8833 | Australia/Eucla | Australia/Eucla |
| AU | Lord Howe Island | -31.5553, 159.0821 | Australia/Lord_Howe | Australia/Lord_Howe |
| AU | Broken Hill | -31.9539, 141.4539 | Australia/Broken_Hill | Australia/Broken_Hill |
| FR | Paris Eiffel Tower | 48.8584, 2.2945 | Europe/Paris | Europe/Paris |
| RE | Saint-Denis Réunion | -20.8789, 55.4481 | Indian/Reunion | Indian/Reunion |
| MQ | Fort-de-France Martinique | 14.6161, -61.0588 | America/Martinique | America/Martinique |
| ES | Madrid Puerta del Sol | 40.4168, -3.7038 | Europe/Madrid | Europe/Madrid |
| ES | Las Palmas de Gran Canaria | 28.1235, -15.4363 | Atlantic/Canary | Atlantic/Canary |
| IN | Panaji Goa (control) | 15.4909, 73.8278 | Asia/Kolkata | Asia/Kolkata |
| SG | Singapore Marina Bay (control) | 1.2868, 103.8545 | Asia/Singapore | Asia/Singapore |
| AE | Dubai Downtown (control) | 25.1972, 55.2744 | Asia/Dubai | Asia/Dubai |
| PH | Manila (control) | 14.5995, 120.9842 | Asia/Manila | Asia/Manila |
| HM | Heard Island | -53.1, 73.5 | NULL | NULL |
| HM | McDonald Islands | -53.03, 72.6 | NULL | NULL |
| AU | Ashmore Reef West Islet | -12.24, 122.96 | NULL | NULL |
| AU | Cartier Island | -12.53, 123.55 | NULL | NULL |

## Remote islands: what happens and why NULL is correct

| Venue | Lookup result | Nearest land polygon (PostGIS, CI) | `with-oceans` 2026f would give |
|---|---|---|---|
| Heard Island | NULL (no polygon within 25 km) | Indian/Kerguelen, 419.3 km | Etc/GMT-5 (UTC+5) |
| McDonald Islands | NULL | Indian/Kerguelen, 382.4 km | Etc/GMT-5 (UTC+5) |
| Ashmore Reef West Islet | NULL | **Asia/Makassar (Indonesia)**, 114.4 km | Etc/GMT-8 (UTC+8) |
| Cartier Island | NULL | Australia/Perth, 151.5 km | Etc/GMT-8 (UTC+8) |

The `with-oceans` column comes from a local point-in-polygon evaluation of `timezones-with-oceans.geojson.zip`
2026f (sha256 `838b3c9161e09ee944edb64cc4d9e4d2eb3ad0a3ec3d8d6a1520a5f8f6e21ac9`, 444 zones), not from CI.

Why NULL is geographically legitimate:

* **No polygon exists by design.** The timezone-boundary-builder README says "Some uninhabited islands are omitted
  from this project" and that the ocean data "strictly uses territorial waters and not Exclusive Economic Zones".
  None of the four points lies inside any land polygon, and the nearest one is 114–419 km away, far beyond the
  loader's 25 km fallback.
* **The tz database assigns them no civil time.** tzdb `antarctica` says "Heard Island, McDonald Islands
  (uninhabited)", and its only evidence is a 1999 report "that they're UT +05, with no DST; presumably this is when
  they have visitors". tzdb `australasia` says "Ashmore Is, Cartier — no indigenous inhabitants; only seasonal
  caretakers — no times are set". Neither territory has an entry in `zone.tab`.
* **`Etc/GMT-5` and `Etc/GMT-8` in the with-oceans dataset are nautical time.** They are 15° longitude bands for
  open sea, not a civil time anyone observes there. `Indian/Kerguelen` is a different territory (French Southern
  Lands), about 400 km away.
* **Widening the 25 km fallback would be wrong.** Ashmore Reef's nearest polygon is Asia/Makassar, a zone of
  another country (Indonesia). The offset (+08) happens to match Perth, but the IANA id would be wrong.

**Recommendation: keep NULL**, which is the current behaviour, and document the reason (this section). The API
already handles NULL safely. In the CI API check, TEST Heard Island with verified hours returned
`opening_hours.timezone = null` and `open_now = null`, so no time is guessed. Do not switch the lookup to the
with-oceans dataset. It would add 25 Etc zones and 12 MB of JSON, and it would only change results for points
outside territorial waters. Those are exactly the cases where tzdb says no civil time applies. Offshore points
between 12 nm and 25 km from land would also start getting Etc zones instead of the nearest land zone. If the
product ever needs a value for these territories, add an explicit, reviewed per-territory override: `HM →
Etc/GMT-5` based on the 1999 report, and none for Ashmore and Cartier, where tzdb says no times are set. Do not make
a dataset-wide change. `venues/config/countries.yaml` has `AU: timezone: null`, so the import pipeline does not
fill these points from a country default either.

## Backup and restore (DB1 → DB2)

`pg_dump -Fc --data-only` of `data_sources`, `places`, `destinations`, `destination_osm_refs` and `timezone_areas`
ran inside the PostGIS service container (client version = server version). The run then created `rova_db2`,
migrated it with the image (`alembic upgrade head`) and ran `pg_restore --data-only --single-transaction
--disable-triggers --exit-on-error`. Reference data that migrations seed (categories, plans) is not dumped, so it
cannot conflict.

| Measure | Value |
|---|---|
| Dump size | 107,825,967 bytes (102.8 MiB) |
| Dump time / restore time | 9 s / 3 s |
| `timezone_areas` | 71,531 rows, 419 tzids, release 2026f, md5 `44965655fb50fba3dfa9e4aa92f6e6df` on both databases |
| TEST destinations | 36 rows, 32 with a timezone, md5 `6b666e1c05ff7887e5128eea4a7bd628` on both databases |
| `data_sources` | 1 row (`test-ci-timezones`), md5 `fb8961b37bb8a4e68f733efdedee0112` on both databases |
| Fingerprints identical | **yes** (`backend/scripts/ci/tz_fingerprint.sql`: per-row id, tzid, release and md5 of the WKB geometry) |
| `backfill()` on DB2 | 32 by polygon, **0 changed**, 4 unresolved. All 36 venue assertions pass again. |
| New point lookup on DB2 | Tokyo Station (35.6812, 139.7671) → `Asia/Tokyo` |

## API container (against DB2)

The container ran as `docker run -d --network host` with `ROVA_ENVIRONMENT=development` and `ROVA_MODE=live`
(the image's default mode). Throwaway `ROVA_JWT_SIGNING_KEY`, `ROVA_DOWNLOAD_SIGNING_KEY` and
`ROVA_CONTRIBUTOR_HASH_SECRET` values came from `openssl rand` and were masked in the log. Startup ran
`ensure_mode`, which stamped DB2 as `live` and found no demo artefacts.

* Ready after 2 s. `GET /healthz` returned `{"status":"ok"}`. `GET /readyz` returned
  `{"status":"ready","migration":"0009","mode":"live"}`.
* `GET /api/v1/destinations?lat=40.7580&lon=-73.9855&radius_m=2000` returned 200 with exactly
  `["TEST New York Times Square"]` and the header `X-ROVA-Mode: live`.
* Verified opening hours were set just before the calls (`hours_source_id` = the TEST source,
  `hours_verified_at = now()`). The expected `open_now` was computed on the runner, outside the image, by
  `tz_api_checks.py`. That script uses the hard-coded IANA offset timelines and a stdlib re-implementation of the
  service rule. Each venue gets a 60-minute window that starts 20 minutes before its local time (open), or one
  that starts 3 hours after it (closed). The expectation therefore holds for 20 minutes or more. Check time:
  2026-12-25 11:36 UTC, a Friday.

| Venue | Hours (local) | Expected local time | `opening_hours.timezone` | `open_now` expected / observed |
|---|---|---|---|---|
| TEST Vancouver Downtown | Fri 04:16–05:16 | 04:36 (-07:00). With tzdb older than 2026b: 03:36, closed | America/Vancouver | true / **true** |
| TEST New York Times Square | Fri 09:36–10:36 | 06:36 (-05:00) | America/New_York | false / **false** |
| TEST Sydney Opera House | Fri 22:16–23:16 | 22:36 (+11:00) | Australia/Sydney | true / **true** |
| TEST Panaji Goa | Fri 16:46–17:46 | 17:06 (+05:30) | Asia/Kolkata | true / **true** |
| TEST Heard Island | Fri 11:16–12:16 | unknown | null | null / **null** |

All 5 details returned 200 with `status: verified`. **All API assertions passed.**

## CI minutes

| Run | Trigger | Job duration | Billed (rounded up per job) |
|---|---|---|---|
| docker-timezones [51778480986](https://github.com/TirthC27/ROVA/actions/runs/51778480986) | push of the workflow | 2 min 58 s | 3 min |
| backend [51778485746](https://github.com/TirthC27/ROVA/actions/runs/51778485746) | `pull_request` on PR #4, started by the same push | 2 min 17 s | 3 min |

Total: **6 billed minutes**. The `backend` run was a side effect. Its `pull_request` path filter is evaluated
against the whole PR diff, so any push to PR #4 starts it. Its Lint step, which covers `backend/scripts/ci/`,
passed. Its Tests step failed. The same step also failed on the previous head `e249cc4`, before this work, and
this work adds no app or test code. The helper-script commit and this report were pushed with `[skip ci]` to avoid further runs.

Step timings for the docker-timezones job:

| Step | Seconds |
|---|---|
| set up, service container and checkout | 31 |
| buildx setup | 9 |
| image build (cold; GitHub Actions layer cache written) | 33 |
| image facts and release download | 1 |
| 1. zoneinfo checks | 5 |
| 2. migrate, load, seed, backfill | 75 |
| 3. dump, migrate DB2, restore, fingerprints, recheck | 16 |
| 4. API | 3 |
| summary, upload, cleanup | 4 |

## How to re-run

* **Manually:** `gh api -X POST repos/TirthC27/ROVA/actions/workflows/docker-timezones.yml/dispatches -f
  ref=<branch>`. After merge, you can also use **Run workflow** in the Actions tab.
* **Automatically:** pushes that touch `backend/Dockerfile`, `backend/pyproject.toml`, `backend/uv.lock`,
  `backend/app/domains/discovery/venues/timezones.py`, `backend/scripts/ci/**` or the workflow file.
* **Results:** the job log prints `summary.json`. The `docker-timezones-summary` artifact holds every step's JSON.
* **New timezone release or tzdb version:** update `TZ_RELEASE` and `TZ_SHA256` in the workflow, `TZ_RELEASE`,
  `TZDB_VERSION` and `MIN_TZDB_VERSION` in `tz_expectations.py`, and any changed rules. The `TIMELINES` used by the
  API check are valid until 2028-01-01. After that the check refuses to run until they are extended.

## Limitations

* **The base image tag floats.** The tz database comes from whatever `python:3.12-slim` build is pulled. The
  workflow catches a stale database (version gate plus offsets), but only when it runs. It has no schedule. Options,
  not done here: pin the base image by digest and bump it deliberately, or add a weekly schedule (about 3
  minutes per run).
* **The legacy tz aliases are absent** (Debian 13 without `tzdata-legacy`). No current code or data uses them.
* **The validation covers committed code at `cf7d986`.** Changes to `service.opening_hours()`, the loader or the
  Dockerfile made later should be re-validated. Changes to the loader and the Dockerfile re-run the workflow
  automatically; changes to `service.py` need a manual dispatch.
* **The with-oceans comparison ran locally,** not in CI.
