# Continuous integration recommendations (Agent T)

Proposals only. No workflow file was changed.

## 1. What CI does today

| Workflow | Triggers on | Runs |
|---|---|---|
| `.github/workflows/backend.yml` | `backend/**`, `contracts/**`, `docs/backend/**` | ruff, contract and route-doc drift, migration up/down/up and `alembic check`, pytest on PostGIS 16-3.4, `pip-audit` |
| `.github/workflows/docker-timezones.yml` | Dockerfile, dependency and timezone files; manual | Production image and timezone validation |

**There is no Android workflow**, so no Android test, lint, contract-pin or build check runs automatically. The local results of those checks at this commit are unknown (TEST-500 to 503).

## 2. Recommendations, in order

| # | Change | Why | Cost and decisions |
|---|---|---|---|
| 1 | Android workflow: unit and Roborazzi tests, lint, `verifyExcludedFeatures`, `verifyContractPin`, both debug builds. Trigger on `android/**` and `contracts/**` | The largest untested surface | CI minutes. A person must decide how the SDK licence is accepted on the runner (`docs/android/CLOUD_SDK_SETUP.md`) |
| 2 | Cross-stack contract job (`CONTRACT_TEST_PLAN.md` layers L1 to L3) | Nothing tests the two halves against each other | Reuses the existing PostGIS service |
| 3 | Add a regression test with each fix, starting with the list in `MISSING_TEST_COVERAGE.md` §3. The audit probes under `.agents/tasks/rova-full-stack-audit/harness/` are starting points, not finished tests | 40 failing probes (39 with a finding, 1 unconfirmed lead) show behaviour no existing test catches | With Workflow 3 |
| 4 | Include the `ingest` group in the dependency audit (`uv export --frozen --no-emit-project --group ingest`) | CI installs `osmium` but does not audit it (TEST-5000) | None |
| 5 | Add secret scanning (GitHub's built-in feature or a scanner step) | The backend workflow has no such step. Repository settings were not inspected | May depend on the GitHub plan |
| 6 | Run `scripts/smoke_demo_http.sh` after the tests | Cheap whole-server check | Its map check needs `pmtiles` and map packages, or a documented way to skip it (TEST-5002) |
| 7 | Optional scheduled job for `pytest -m perf` | Catches query regressions | Track trends only; shared runners give noisy timings |
| 8 | Require the workflows to pass before merging to `main` | Makes the checks binding | Branch protection settings were not inspected |

## 3. Keep out of CI

- `pytest -m live` and `scripts/besttime_coverage.py`: they call real services, and BestTime costs money.
- Production secrets or a real provider key.
- Device performance gates. Run the Nothing Phone (3a) measurements by hand before release (`ANDROID_LOCAL_TEST_HANDOFF.md` §4). Emulator timings would not stand in for them.

## 4. Migration note

CI downgrades only an empty database. A downgrade with data fails (FINDING-1514, TEST-1524). Either test downgrade with seeded rows or state that production rollback means restoring a backup. That is an owner decision for Workflow 2, which adds data.
