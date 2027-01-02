# Environment capabilities (Phase 0)

Checked 2026-12-30 and 31 (sandbox clock) in the Kiro cloud sandbox. Versions only; no environment values or command lines were recorded.

## 1. Summary

| Capability | Status |
|---|---|
| Backend unit and integration tests against real PostGIS | **Can run** (verified smoke) |
| Alembic migrations on a disposable database | **Can run** |
| Local API server in demo mode with synthetic fixtures | Should run (same stack); not exercised in Phase 0 |
| Android unit tests, lint, APK builds | **Blocked**: no Android SDK; its licence needs a person |
| Android instrumented tests, device or emulator performance | **Blocked**: no `adb`, emulator, `/dev/kvm` or device (0 devices) |
| Docker / Podman | **Unavailable** ("docker is not available in this session") |
| Tests against the restored venue catalogue | Skip: needs `ROVA_CATALOGUE_DATABASE_URL` and a dump held in a private repository (not queried or downloaded) |
| Map package builds (`demo.seed --with-maps`) | Blocked: `pmtiles` not installed |
| Redis-backed paths | Blocked: no Redis server (Redis is optional in the app) |
| Real external providers | **Forbidden** (section 4) |

## 2. Sandbox behaviour every agent must know

1. **`/tmp` is private to each tool call.** A file written in one call is gone in the next. Virtualenv, PostgreSQL, data directories and source exports under `/tmp/rova-audit/` must be rebuilt inside every call that needs them. `tools/audit_run.sh` does this. Copy anything you want to keep to TMP before the call ends.
2. `/root` is read-only for tools that create new directories there (micromamba fails without a `HOME` under `/tmp`).
3. Network namespaces cannot be created (`unshare` is denied), so outbound network access cannot be cut off at the OS level.
4. The shell is root, but `setpriv --reuid=65534` works; PostgreSQL runs that way.
5. A tool call is limited to 30 minutes.

## 3. Versions

| Tool | Version / state |
|---|---|
| OS | Amazon Linux 2023.12, x86_64, 8 vCPU, 30 GiB RAM |
| JDK | default 25.0.5; Corretto **21.0.13** available (required by `gradle-daemon-jvm.properties`); 11, 17, 22 to 24 also installed |
| Gradle wrapper | 9.6.0, starts with JDK 21 (distribution downloaded into `/tmp`). No module was built |
| Android SDK | **absent** (`ANDROID_HOME`, `ANDROID_SDK_ROOT` unset) |
| `adb`, `emulator`, `sdkmanager`, `/dev/kvm` | not found; device count 0 |
| Python | 3.12.13 at `/root/.pyenv/versions/3.12.13/bin/python3.12` (`python3` defaults to 3.11.15) |
| uv | 0.13.13 |
| Backend dependencies | installed from `backend/uv.lock` (`uv sync --frozen --group ingest`) into `/tmp/rova-audit/env`; no repository file changed |
| PostgreSQL / PostGIS | no system binaries; **16.10 / 3.4** installed from conda-forge into `/tmp/rova-audit/pg` (CI uses `postgis/postgis:16-3.4`) |
| Docker / Podman | binaries present, not usable |
| Redis, pmtiles | not found |
| Node | 24.24.0 |
| git / gh | 2.50.1 / 2.95.0. `gh auth status` reports **not authenticated**, yet read-only `gh api` calls for `TirthC27/ROVA` succeeded |
| Package hosts | Google Maven, Maven Central, Gradle plugin portal, services.gradle.org, PyPI, conda-forge and GitHub answered HTTP 200 |

### Why Android is blocked

All 38 modules apply Android Gradle plugins, so none builds without the SDK. `docs/android/CLOUD_SDK_SETUP.md` states that only a person may accept the Android SDK licence, and `android/scripts/cloud-sdk-setup.sh` refuses to run without an interactive terminal. No agent may accept the licence or work around that check. Android test results in this audit are therefore **BLOCKED**, never passing.

A plain Kotlin/JVM harness in `/tmp` that compiles the network DTOs and serializer configuration with `kotlinx-serialization` 1.13.0 looks feasible without the SDK (Agent E). It has not been tried. Check the source files for `android.*` imports before relying on it.

## 4. External providers: how they stay disabled

**Rule: run backend code only through `tools/audit_run.sh`.** Running provider-touching code any other way is forbidden.

The shell has 3 environment variables with a `ROVA_` or `BESTTIME` prefix; their names and values were not inspected. The harness starts from an empty environment (`env -i`) and runs from a `git archive` export, which has no `.env` file, so neither can reach the code.

| Provider | Cost | How it is off |
|---|---|---|
| BestTime | **paid credits** | `ROVA_BESTTIME_ENABLED=false` (default is false); both keys empty; base URL `http://127.0.0.1:9/disabled`. `service.configured()` returns false (verified). `BestTimeClient._key` raises `not_configured` before sending when a key is empty (`backend/app/domains/crowds/besttime/client.py:458`). Tests use `service.set_client(FakeClient())` or `httpx.MockTransport` |
| Google sign-in keys (JWKS) | free | tests install `StaticJwks` |
| Google Play Developer API | real account | unconfigured; tests use `set_play_client` |
| Firebase Cloud Messaging | real account | unconfigured; tests use `set_sender` |
| S3 / R2 storage | metered | `ROVA_STORAGE_BACKEND=local` |
| Wikidata, Wikimedia Commons, OSM, Geofabrik, Protomaps | free public | `ROVA_WIKIDATA_INGESTION_ENABLED=false`; the `live` pytest marker is deselected by default. Never run `-m live`, ingestion CLIs or `--with-maps` |
| MapTiler (Android satellite layer) | metered | needs a running Android app, which is blocked |

The harness also points every proxy variable at a closed local port. That is a second safeguard only: a client that ignores proxy variables could still reach the network.

Never run `backend/scripts/besttime_coverage.py`; it calls the real provider. Do not run any other file in `backend/scripts/` or `validation/` that mentions BestTime until you have read it and confirmed it uses a fake client or a local stub. Never copy an API key into the harness.

## 5. Harness

```bash
H=/projects/sandbox/ROVA/.worktrees/full-stack-audit/.agents/tasks/rova-full-stack-audit/tools/audit_run.sh
bash "$H" <letter> [--no-db] -- <command>
```

It exports the audited commit (backend, contracts, deploy, android, .github, docs/backend, validation) to `/tmp/rova-audit/<letter>/src`, syncs the locked virtualenv, installs PostgreSQL/PostGIS, creates `rova_audit_<letter>` on that agent's port, and runs the command in `src/backend`. A smoke run (install, database, collection, 7 tests) took 28 s. The header of the script lists the variables the command receives.

## 6. Test suites

`H` is the harness above. "Phase 0" says what this step actually ran.

| Suite | Safe command | Owner | Phase 0 |
|---|---|---|---|
| Backend tests (545 selected) | `bash $H B -- pytest -p no:cacheprovider -q` | B (Phase 1) | collected; `tests/test_contract.py` run: 7 passed |
| Backend lint | `bash $H B --no-db -- ruff check --no-cache app tests scripts migrations` | B | not run |
| Contract drift | `bash $H B --no-db -- python scripts/export_openapi.py --check` | B | not run |
| Route doc drift | `bash $H B --no-db -- python scripts/gen_api_docs.py --check` | B | not run |
| Migration up/down/up and model drift | `bash $H C -- bash -c 'alembic upgrade head && alembic downgrade base && alembic upgrade head && alembic check'` | C (Phase 1) | not run (test setup runs `upgrade head`) |
| Android unit tests (and Roborazzi) | `sh ./gradlew testDebugUnitTest :app:testDemoDebugUnitTest :app:testLiveDebugUnitTest` (flags in `CLOUD_SDK_SETUP.md`) | A (Phase 1) | **BLOCKED** |
| Android lint and contract pin | `sh ./gradlew lintDebug verifyExcludedFeatures :core:network:verifyContractPin` | A | **BLOCKED** |
| Android debug APKs | `sh ./gradlew :app:assembleDemoDebug` / `:app:assembleLiveDebug` | A | **BLOCKED** |
| Android instrumented tests (13 annotations) | `connectedAndroidTest` | A | **BLOCKED** |
| Contract harness (backend payloads parsed by Android DTOs) | to be written in TMP/E, run through `bash $H E ...` | E (Phase 2) | does not exist yet |
| End-to-end runtime (demo API, synthetic fixtures) | `bash $H G -- bash -c 'alembic upgrade head && ROVA_MODE=demo python -m app.demo.seed --reset && ...'` (add the test signing values and `uvicorn` inside the same call) | G (Phase 3) | not run |
| Catalogue validation (`test_sprint4_5_catalogue.py`, `test_catalogue_geofences.py`) | needs a restored catalogue | none | skipped by design without it |
| Perf benchmarks (`-m perf`) | `bash $H H -- pytest -p no:cacheprovider -q -m perf` | H, optional | not run; sandbox figures only |
| Live provider tests (`-m live`) | **forbidden** | none | not run |
| Dependency audit (`pip-audit`, CI step) | needs vulnerability service access | T, optional | not run |
| Any safe suite nobody ran | as above with `T` | T | |

If Android builds ever become possible, build from a copy under `/tmp`, not in the worktree.
