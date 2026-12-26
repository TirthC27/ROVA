# Sprint 4 crowd benchmark results

Measured in the development sandbox with a **mock provider** (test double, no network, zero BestTime requests) and
synthetic demand. Raw numbers: [`benchmark_results_sprint4.json`](benchmark_results_sprint4.json). These are sandbox
measurements, not production figures or SLAs.

## Result labels

The same labels as the cost results in [`COST_RESULTS_SPRINT4.md`](COST_RESULTS_SPRINT4.md):

| Label | Where it applies in this file |
|---|---|
| Measured resource consumption | Latency, throughput, CPU seconds, resident memory and database query counts from this run |
| Simulated usage | Provider calls, credits and cache results. They come from the mock provider (300 ms per call) and a synthetic demand mix |
| Actual expenditure | None: no BestTime call, balance check or paid resource was used |
| Projected monthly expenses | Not in this file. The monthly projections are in `COST_RESULTS_SPRINT4.md` |

## Conditions

| Item | Value |
|---|---|
| Date (sandbox clock) | 2026-12-26, run started 22:02 UTC and ended 22:07, inside one clock hour |
| Code | the commit that adds this file |
| Database | `rova_bench`, a clone of the development catalogue (1,199,311 venues, head `0013`); dropped after the run |
| Demand | 1,400 venues: the 100 nearest to one city centre in each of 14 countries (1,395 can reach the provider) |
| Provider | 300 ms simulated per call; live levels about 30 % low, 40 % moderate, 30 % high |
| Host | 8 vCPU (Xeon 8488C), 30 GiB, Python 3.12.16, PostgreSQL 16 local, `shared_buffers` 1 GB |
| App | one process, DB pool 10 + 10 overflow, load generator in the same event loop (ASGITransport) |

## Reproduce

From `ROVA/backend` in this sandbox (the wrapper starts and stops PostgreSQL; only one operator at a time):

```bash
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
env -u ROVA_BESTTIME_API_KEY_PRIVATE -u ROVA_BESTTIME_API_KEY_PUBLIC scripts/with_local_pg.sh bash -c '
  set -e
  createdb -h 127.0.0.1 -p 55432 -U rova -T rova rova_bench
  ROVA_BENCH_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:55432/rova_bench \
    uv run python scripts/crowd_benchmark.py --migrate --out /tmp/crowd_benchmark.json
  cat /tmp/crowd_benchmark.json
  dropdb -h 127.0.0.1 -p 55432 -U rova rova_bench'
```

Start early in a clock hour. Live readings expire on the hour, so a run that crosses it refetches them in phase 2.

## Cached reads and cache-only Quiet Nearby

Mix: 70 % destination crowd state, 20 % Quiet Nearby (`fetch=cache`), 10 % demand on warmed venues. Latency is
P50 / P95 / P99 in ms. There were no errors and no provider calls at any level.

| Traffic | Clients | Requests | Req/s | Destination crowd state | Quiet Nearby cache-only |
|---|---:|---:|---:|---|---|
| Concentrated (20 venues, GB) | 1 | 200 | 57 | 4 / 6 / 7 | 53 / 146 / 160 |
| Concentrated | 10 | 200 | 86 | 46 / 173 / 182 | 236 / 373 / 414 |
| Concentrated | 50 | 1,000 | 82 | 394 / 1,261 / 1,975 | 642 / 1,353 / 1,825 |
| Concentrated | 100 | 2,000 | 81 | 715 / 3,294 / 5,316 | 1,023 / 3,788 / 4,522 |
| Dispersed (840 venues, 14 countries) | 1 | 200 | 58 | 5 / 6 / 7 | 41 / 150 / 161 |
| Dispersed | 10 | 200 | 96 | 47 / 191 / 207 | 169 / 301 / 307 |
| Dispersed | 50 | 1,000 | 81 | 352 / 1,288 / 1,819 | 598 / 1,463 / 1,673 |
| Dispersed | 100 | 2,000 | 81 | 755 / 3,048 / 5,060 | 1,033 / 3,365 / 5,037 |

**Against the sandbox targets** (crowd state P95 < 100 ms, cache-only Quiet Nearby P95 < 250 ms): both are met with
1 client and missed from 10 clients up. Throughput stays between 81 and 96 req/s from 10 to 100 clients, so the added
latency is queueing behind one saturated Python process (which also runs the load generator). The peak observed was
96 req/s. More than one server process was not measured.

## Uncached requests and Quiet Nearby on demand (sequential)

Local processing is wall time minus 300 ms per provider call.

| Scenario (20 requests each) | Wall P50 / P95 (ms) | Local P50 / P95 (ms) | Provider calls | Max credits | Max DB queries |
|---|---|---|---:|---:|---:|
| Uncached destination (forecast + live) | 704 / 711 | 104 / 111 | 40 | 3 | 57 |
| Quiet Nearby, neighbours already cached | 748 / 840 | 148 / 240 | 40 (origin only) | 3 | 71 |
| Quiet Nearby, empty cache (enrichment) | 2,817 / 2,874 | 421 / 474 | 138 | 12 | 180 |

With an empty cache, 11 of 20 requests found a verified alternative. No request exceeded three alternatives or 12
credits.

## Cache, deduplication and budget

| Check | Result |
|---|---|
| Warm-up | 840 venues, 1,638 provider calls |
| Cache-hit ratio, phase 2 demand requests | 100 % (707 requests, 0 calls). The venues were warmed, so this is by construction |
| 100 identical concurrent demands, one cold venue | 0 non-200; 2 calls (one forecast, one live) instead of up to 200 |
| 50 identical concurrent Quiet Nearby demands, one cold origin | 0 non-200; 8 calls, 12 credits: one shared run |
| Forecast budget set to 0, 20 cold venues | 0 calls, 0 non-200; cached provider data still served |

## Storage and resources

| Item | Value |
|---|---|
| BestTime storage after warming 840 venues (table + indexes, approximate) | venues 1.4 KB and mapping 0.6 KB per venue; ledger 0.3 KB per call |
| App + load generator | 131 CPU seconds over the whole run; peak RSS 177 MB |
| PostgreSQL | 53 CPU seconds; summed RSS up to 1.3 GB at the end (counts shared buffers once per process) |

## Fixed: one query per Quiet Nearby alternative

`GET /quiet-nearby` reloaded every alternative with its own query, because the session's identity map is weak and
had already dropped the rows `quiet.rank` loaded. It now loads them in one query. Queries per request fell from 25 to
16 (cache-only, 10 alternatives) and from 80 to 71 (on demand, warm neighbourhood).
`test_quiet_nearby_query_count_does_not_grow_with_the_number_of_alternatives` covers it. No index was added: no query
plan showed a need.

## Not covered and possible follow-ups

* Not covered: network latency, real provider latency, several server processes or hosts, physical devices, and
  100,000 simultaneous users (monthly usage is only simulated, in the cost projections).
* Not changed: `quiet.rank` builds a full summary (places, photos, sources) for up to 200 candidates to read their
  photo URL. It is a likely CPU saving for Quiet Nearby; it was not profiled.
