# Sprint 4.5 validation: preparation assets

Stage I (synthetic 100-user traffic), Stage J (benchmark inputs) and Stage L (cost projection) preparations. No
database, backend or Android build is needed to prepare them. The execution steps that use these assets run later.

| Directory | Contents |
|---|---|
| `simulation/` | `synthetic_traffic.py` (plan, run, cleanup), `profiles.json` (Profile A and B parameters and their sources), `fixtures/` (a synthetic ranked venue list for dry runs only) |
| `benchmark/` | `prepare_benchmark_inputs.py`, `workload_mix.json` (request mix and concurrency levels), `previous_measurements.json` (recorded Sprint 3 and Sprint 4 values) |
| `cost/` | `cost_model.py` (projection that reuses the Sprint 4 model and its `pro_usage` function), `cost_inputs.json` (prices and hosting lines with policy section and verification date) |

## Commands

```sh
# Stage I: plan (no network). --venues is the ranked catalogue selection from the venue step.
python3 validation/sprint4_5/simulation/synthetic_traffic.py plan --profile A_concentrated --days 7 \
  --seed 20261227 --venues <ranked-venues.json> --out <run>/evidence/i/plan_A_7d.json

# Stage I: count planned requests without any network call
python3 validation/sprint4_5/simulation/synthetic_traffic.py run --plan <plan.json> --dry-run

# Stage I: replay against a disposable loopback API running the mock provider only
python3 validation/sprint4_5/simulation/synthetic_traffic.py run --plan <plan.json> \
  --base-url http://127.0.0.1:<port> --accounts <accounts.json> --provider-mode mock --workers 4 \
  [--admin-token-file <file>] [--db-snapshot-before <json> --db-snapshot-after <json>] --out <run>/evidence/i/metrics.json

# Stage I: delete the synthetic accounts through the product's own deletion route
python3 validation/sprint4_5/simulation/synthetic_traffic.py cleanup --base-url http://127.0.0.1:<port> \
  --accounts <accounts.json> --out <run>/evidence/i/cleanup.json

# Stage J: recorded previous measurements and the workload mix (reads recorded files only)
python3 validation/sprint4_5/benchmark/prepare_benchmark_inputs.py --repo .

# Stage L: projected monthly expenses at 100, 1,000, 10,000 and 100,000 MAU
python3 validation/sprint4_5/cost/cost_model.py \
  --sprint4-projection docs/backend/crowd-intelligence/cost_projection_sprint4.json \
  --backend-scripts backend/scripts --out <run>/evidence/l/cost_projection.json \
  --md <run>/evidence/l/cost_projection.md [--measured <run>/evidence/i/measured_inputs.json]
```

`<run>` is `/projects/sandbox/.agents/tasks/rova-sprint4-5`. Tokens, raw logs and plan files stay in the run directory.
The replay refuses any provider mode other than `mock` and any non-loopback base URL unless `--allow-non-local` is given.

## Limits

* The venue file, accounts and database snapshots come from other steps. The planner has been checked only against
  the synthetic fixture.
* A compressed replay cannot reproduce hour-based rate limits or time-based cache expiry. See `profiles.json`.
* The Stage J gaps (nearby discovery and presence submissions have no runnable Sprint 3 or Sprint 4 script) are listed
  in `workload_mix.json`.

## Stage I run (executed in phase 2c)

```sh
# Venue ranking from the read-only canonical catalogue (inside backend/scripts/with_local_pg.sh)
cd backend && scripts/with_local_pg.sh bash -c 'cd .. && python3 validation/sprint4_5/simulation/select_venues.py \
  --out <run>/evidence/i/ranked_venues.json'
# Plans (no network), then one end-to-end run per profile and period (creates, replays, cleans up)
python3 validation/sprint4_5/simulation/synthetic_traffic.py plan --profile A_concentrated --days 7 \
  --seed 20261227 --venues <run>/evidence/i/ranked_venues.json --out <run>/evidence/i/plan_A_7d.json
validation/sprint4_5/simulation/run_stage_i.sh A_concentrated 7 <run>
# Measured comparison inputs for the cost model, then the cost model
python3 validation/sprint4_5/simulation/measured_inputs.py --run <run>
python3 validation/sprint4_5/cost/cost_model.py --sprint4-projection docs/backend/crowd-intelligence/cost_projection_sprint4.json \
  --backend-scripts backend/scripts --out <run>/evidence/l/cost_projection.json --md <run>/evidence/l/cost_projection.md \
  --measured <run>/evidence/i/measured_inputs.json
```

Files: `simulation/select_venues.py` (read-only selection), `simulation/support.py` (synthetic accounts, snapshots,
integrity), `simulation/run_stage_i.sh` (one profile and period on the disposable harness), `simulation/measured_inputs.py`
(derives the cost comparison inputs). The replay uses the mock provider only and leaves the canonical database untouched.
Limits: rate limits are off during the replay, the daily budget is wall-clock, and the mock supports every venue it finds.

## Sprint 4.5 correction: DEF-06 and DEF-07 reproduction

Each command below runs on the disposable harness database `rova_s45`. The canonical `rova` database is never written.
Run `run_stage_i.sh` and `run_quiet_diagnostic.sh` one at a time: they share the harness database and the PostgreSQL
instance. Harness state and logs go to `<run>/harness`, so the preserved `evidence/e2e` logs are not overwritten.

```sh
RUN=/projects/sandbox/.agents/tasks/rova-sprint4-5-fix/def06
SRC_PLAN=/projects/sandbox/.agents/tasks/rova-sprint4-5/evidence/i/plan_A_30d.json

# DEF-06 replay with the Quiet Nearby funnel measured before cleanup. Variants:
#   as_planned        the validation plan as generated
#   budget_unlimited  same plan; BestTime daily and monthly limits raised (sensitivity)
#   hero_demand       same plan; every Quiet Nearby request sends fetch=demand (sensitivity)
#   unlimited_hero    hero_demand plus the unlimited budget (sensitivity)
validation/sprint4_5/simulation/run_quiet_diagnostic.sh "$RUN/as_planned" as_planned   # ~3 min, mock provider only

# DEF-07 split of 604,905 flagged venues into the 581,922 served (read-only, after the run above)
cd backend && scripts/with_local_pg.sh bash -c 'PYTHONPATH=$PWD ROVA_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:55432/rova_s45 \
  .venv/bin/python ../validation/sprint4_5/simulation/geofence_eligibility_split.py --out "$RUN/geofence_eligibility_split.json"'
```

`quiet_funnel.py` is read-only. It applies the application's ranking and fetch-eligibility functions to the cache at
the end of the replay. The cache changes during the run. Live readings expire at the end of their local hour, so a
replay that crosses an hour boundary (for example 18:59 to 19:01 UTC) shows fewer readings at the end than at request
time. Compare replays that stay inside one hour.

Measured planning values, recorded beside the planning assumptions in `simulation/profiles.json` (Sprint 4.5 DEF-19):

| Quantity | Planned | Measured (replay, Profile A, 30 days) |
|---|---|---|
| Geofence cell 304 share (HTTP cache hits) | Cache hit 0.9 (A), 0.5 (B) | 0.075 (A), 0.056 (B); 7-day runs 0.011 |
| BestTime cache hit ratio, all operations | 0.9 (A), 0.5 (B) | 0.971 (A), 0.321 (B) |
| Provider support of Quiet Nearby candidates | 0.6 | 0 of 128 eligible candidates per request matched; the mock supports every matched venue |
| Daily forecast credits | 50 per day (`ROVA_BESTTIME_FORECAST_DAILY_LIMIT`) | 50 used in the first 9 s of the replay (see `def06_analysis.md`) |

## Limits of the validation harness (Sprint 4.5)

* Resolved (Sprint 4.5 final). The harness clock now moves every app module that reads `app.core.db.utcnow`, and the
  replay runs in simulated-time order with `--simulated-clock` (see below). The production code path is unchanged.
* The Ruff configuration of `backend/pyproject.toml` applies to this tree only when run with `--config`. Lint runs
  outside CI. The 32 remaining findings are E501 long string literals and security-rule hits on deliberate local
  commands and constant SQL in the harness. See `docs/validation/SPRINT4_5_INTEGRATED_VALIDATION_REPORT.md`, DEF-18.

## Sprint 4.5 final: simulated clock, rate-limit replay, budget allocation

```sh
# 30-day Profile A or B on the simulated clock, demand-based Quiet Nearby (Android hero), mock provider only
validation/sprint4_5/simulation/run_simulated_replay.sh <run> A 0      # A or B; protected share 0, 0.25, 0.5, 0.75
# E-06 rate-limit replay: rate limits on, one X-Forwarded-For address per user, trusted proxy 127.0.0.1
validation/sprint4_5/simulation/run_ratelimit_replay.sh <run>
```

Each run writes `besttime_usage.csv` (simulated timestamps, trigger, status, credits) before cleanup. Cleanup and integrity
checks follow. Set `EVIDENCE` (or `SRC_PLAN`) to the validation evidence directory, which holds the plans.
The harness default state directory is `$ROVA_HARNESS_WORKDIR` (default `rova-sprint4-5-fix/harness`), never `evidence/e2e`.
