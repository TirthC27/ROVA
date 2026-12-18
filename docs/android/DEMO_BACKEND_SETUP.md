# Demo backend on the Windows dev machine (WSL)

Local **demo-mode** backend for testing the Android demo APK. Simulated users, crowds and payments; no live
mode, no real payment credentials. Authoritative backend instructions: `docs/HANDOVER_KIRO_LOCAL.md` §2-5.

## Single command

```powershell
./android/scripts/demo-backend.ps1            # = start
./android/scripts/demo-backend.ps1 status
./android/scripts/demo-backend.ps1 reset      # seed --reset --with-maps (reuses built map files), ~30 s
./android/scripts/demo-backend.ps1 logs       # tail api + worker logs (Ctrl+C)
./android/scripts/demo-backend.ps1 stop
```

The wrapper starts PostgreSQL as root in WSL, runs `android/scripts/demo-backend.sh <cmd>` inside `Ubuntu`, and
then runs `adb reverse tcp:8000 tcp:8000` for every connected device/emulator
(adb: `C:\Users\chuda\AppData\Local\Android\Sdk\platform-tools\adb.exe`). App base URL: `http://127.0.0.1:8000`.

`demo-backend.sh start` is idempotent: it loads `~/rova-demo.env`, runs `uv sync --frozen` only when `uv.lock`
changed, runs `alembic upgrade head`, seeds once if the database has no users, starts uvicorn
(`0.0.0.0:8000`) and the worker unless their pid files point at live processes, then waits for `/readyz`.
`reset` signs every user out (users are re-created); the app must go back to demo sign-in.

## What is installed (one-time setup, already done on this machine)

All inside WSL `Ubuntu` 24.04. Docker is not used.

| Item | Where |
|---|---|
| `postgresql-16`, `postgresql-16-postgis-3` (3.4.2), `postgresql-contrib`, `unzip` (apt, as root) | cluster `16/main`, port 5432, systemd service `postgresql` |
| Role `rova` (LOGIN, not superuser), database `rova_demo` owned by `rova`, extensions `postgis`, `pg_trgm` created by `postgres` | password in `~/.rova-db-password` (mode 600) |
| `uv` 0.14.0 | `~/.local/bin/uv` |
| `pmtiles` go-pmtiles v1.31.2 linux x86_64 | `~/bin/pmtiles` |
| Python venv (outside OneDrive) | `~/rova-backend-venv` (`UV_PROJECT_ENVIRONMENT`) |
| Storage: map packages (~60 MB) and photo uploads | `~/rova-storage` |
| Logs / pid files | `~/rova-logs/{api,worker,seed}.log`, `~/rova-run/{api,worker}.pid` |

To redo the database setup on a new machine (as root in WSL):

```bash
apt-get install -y --no-install-recommends postgresql-16 postgresql-16-postgis-3 postgresql-contrib unzip curl
sudo -u postgres psql -c "CREATE ROLE rova LOGIN PASSWORD '<local password>'"
sudo -u postgres createdb -O rova rova_demo
sudo -u postgres psql -d rova_demo -c "CREATE EXTENSION postgis; CREATE EXTENSION pg_trgm;"
```

The extensions are created by `postgres` because the migration's `CREATE EXTENSION IF NOT EXISTS postgis` needs
superuser rights otherwise.

## Env file `~/rova-demo.env` (WSL home, never in the repo, mode 600)

Keys (values are local; secrets were generated once with `openssl rand` / `openssl genpkey -algorithm ed25519`
and must stay stable, otherwise sessions and download links become invalid):

```
ROVA_MODE=demo
ROVA_ENVIRONMENT=development
ROVA_DATABASE_URL=postgresql+asyncpg://rova:<password>@localhost:5432/rova_demo
ROVA_API_BASE_URL=http://127.0.0.1:8000
ROVA_JWT_SIGNING_KEY=<secret>
ROVA_CONTRIBUTOR_HASH_SECRET=<secret>
ROVA_DOWNLOAD_SIGNING_KEY=<secret>
ROVA_ENTITLEMENT_SIGNING_KEY_PEM="<ed25519 private key PEM, multi-line>"
ROVA_STORAGE_BACKEND=local
ROVA_LOCAL_STORAGE_DIR=/home/chudasamatirth/rova-storage
ROVA_MEDIA_AUTO_APPROVE=true
ROVA_WIKIDATA_INGESTION_ENABLED=false
PMTILES_BIN=/home/chudasamatirth/bin/pmtiles
UV_PROJECT_ENVIRONMENT=/home/chudasamatirth/rova-backend-venv
UV_LINK_MODE=copy
```

Optional: `ROVA_DEMO_MAPS_BUILD_DATE` (default `20261216`) is passed to `seed --build-date`. It only matters when
map files have to be downloaded again (empty storage); Protomaps keeps only recent builds
(`https://build-metadata.protomaps.dev/builds.json`). Google/Play/FCM keys stay unset in demo.

## Verification (2026-12-18, run from Windows PowerShell)

| Check | Result |
|---|---|
| `GET /readyz` | 200 `{"status":"ready","migration":"0003","mode":"demo"}`, header `X-ROVA-Mode: demo` |
| `GET /api/v1/environment` | 200, `mode=demo`, `simulated_data=true`, `contract_version=0.3.0`, accounts traveller, plus, creator, newcomer, admin |
| `POST /api/v1/auth/demo {"account":"traveller"}` | 200, `access_token` + `refresh_token`, user "Asha (demo)" |
| `GET /api/v1/maps/regions?q=goa` | 200, 3 regions (goa, north-goa, south-goa), each with `basemap_2d` v1 + `terrain_3d` v1 (Kushavati does not match `q=goa`) |
| South Goa manifest + tiles asset with `Range: bytes=0-1023` | 200 manifest (5 assets); asset 206, 1024 bytes, starts with `PMTiles` |
| `backend/scripts/smoke_demo_http.sh` with `SMOKE_BASE_URL=http://127.0.0.1:8000` (in WSL) | 8/8 ok, exit 0 |

Seed summary: destinations 303, photos 71, hidden_gems 10, community_users 60, simulated_crowd_destinations 136,
prediction_models ready 136, conditions 136, local_awareness 13, footprints 50, map packages for goa, north-goa,
south-goa, kushavati (2D + terrain each). First seed with map build: about 25 min; `reset` afterwards: about 26 s.

## Troubleshooting

* **CRLF line endings.** `core.autocrlf=true` checks `.sh` files out with CRLF (there is no `*.sh eol=lf` rule).
  `backend/scripts/smoke_demo_http.sh` is CRLF in this checkout and does not run in bash as-is; run an LF copy, e.g.
  `sed 's/\r$//' backend/scripts/smoke_demo_http.sh > /tmp/rova-smoke/backend/scripts/smoke_demo_http.sh` plus
  `contracts/openapi.sha256` copied to `/tmp/rova-smoke/contracts/`, then run it from `backend/`. The `.ps1` wrapper
  converts `demo-backend.sh` to LF automatically before calling it.
* **Quoting through `wsl.exe`.** Inline `bash -lc '...'` commands with spaces, `$` or parentheses from PowerShell get
  mangled (the repo path contains a space). Put commands in a script file and run `wsl -d Ubuntu -- bash <file>`.
* **PostgreSQL not running** after a WSL restart: `wsl -d Ubuntu -u root -- systemctl start postgresql` (the wrapper
  does this). The service is enabled, so it normally starts with the distro.
* **Backend stops when WSL shuts down** (`wsl --shutdown`, reboot). Run `./android/scripts/demo-backend.ps1` again.
* **Port 8000 busy** with a process not started by the script: `start` refuses. Find it with `ss -ltnp | grep 8000`
  in WSL.
* **401 `session_revoked` / `invalid_token`** in the app after `reset`: expected, sign in again.
* **Empty storage + old build date**: if `seed --with-maps` fails to download, set `ROVA_DEMO_MAPS_BUILD_DATE` to
  a date listed in `builds.json` and run `reset`.
