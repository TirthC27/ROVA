# Sprint 4 benchmark results (template)

Fill this in during Stage E. Do not enter numbers that did not come from a run. Paste the run metadata from the JSON
written by `backend/scripts/crowd_benchmark.py`, not from memory.

**Conditions for a valid run**

| Item | Value |
|---|---|
| Date and time (UTC) | |
| Git commit of the backend under test | |
| Target database name (must be scratch: contains `test` or `bench`) | |
| Catalogue sample: venues, countries (from `catalogue_sample`) | |
| Provider | FakeClient (test double). Zero BestTime requests. Confirm: `provider_calls` only from FakeClient |
| Simulated provider latency (ms) | |
| Concurrency levels run | 1, 10, 50, 100 clients |
| Host CPU, memory, Python version | |
| Command line (without URLs) | |

## Phase 2: cached reads and cache-only Quiet Nearby

Traffic: concentrated (20 hot venues in one country) and dispersed (all seeded venues, 14 countries). Mix: 70 %
conditions (cache), 20 % Quiet Nearby (`fetch=cache`), 10 % demand on warmed venues (must add zero provider calls).

| Traffic | Clients | Requests | Errors | Throughput (req/s) | Conditions P50 / P95 / P99 (ms) | Quiet Nearby cache P50 / P95 / P99 (ms) | Provider calls | Credits charged | DB queries per request |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|
| Concentrated | 1 | | | | | | | | |
| Concentrated | 10 | | | | | | | | |
| Concentrated | 50 | | | | | | | | |
| Concentrated | 100 | | | | | | | | |
| Dispersed | 1 | | | | | | | | |
| Dispersed | 10 | | | | | | | | |
| Dispersed | 50 | | | | | | | | |
| Dispersed | 100 | | | | | | | | |

Target (not an SLA): cached destination state P95 under 100 ms; cache-only Quiet Nearby P95 under 250 ms.

## Phase 3: uncached orchestration (sequential)

| Samples | Wall P50 / P95 (ms) | Local processing P50 / P95 (ms) | Simulated provider time per call (ms) | Provider calls | DB queries per request |
|---:|---|---|---:|---:|---:|
| | | | | | |

## Phase 4: Quiet Nearby with limited enrichment (sequential, cold origins)

| Requests | Wall P50 / P95 (ms) | Provider calls total | Max credits per request | Cap 12 respected | Credits total |
|---:|---|---:|---:|---|---:|
| | | | | | |

## Phase 5: deduplication (100 identical concurrent demands, one cold venue)

| Requests | Non-200 | Provider calls | Expected | Deduplication effective |
|---:|---:|---:|---:|---|
| 100 | | | 2 (one forecast, one live) | |

## Phase 6: budget exhaustion

| Demanded cold requests | Non-200 | Provider calls | Cached read still 200 |
|---:|---:|---:|---|
| | | | |

## Phase 1 and 7: warm-up, storage and resources

| Item | Value |
|---|---|
| Warm-up provider calls | |
| Cache-hit ratio (computed as 1 minus provider calls divided by demand requests in phase 2) | |
| Provider calls avoided by the shared cache (phase 2 demand requests versus calls) | |
| BestTime table bytes after seeding (venues, mappings, ledger) | |
| BestTime table bytes after the run | |
| Process CPU seconds | |
| Peak RSS (KB) | |

## Interpretation

Write only what the tables show. Separate measured values (this table), simulated values (cost projections in
`INFRASTRUCTURE_COST_POLICY.md` § 14.4) and projected values. State any failed or skipped phase.
Not covered: physical Android devices, network latency to real users, 100,000 simultaneous users, real provider latency.
