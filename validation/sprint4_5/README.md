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
