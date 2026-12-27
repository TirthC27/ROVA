# Sprint 4 crowd benchmark results

Measured in the development sandbox with a **mock provider** (test double, no network, zero BestTime requests) and
synthetic demand. These are sandbox measurements, not production figures or SLAs.

The current result runs the load generator in its own process, against one, two and four API workers. The earlier
single-process run is kept at the end, labelled as a superseded baseline.

Raw numbers: [`benchmark_results_sprint4_multiworker.json`](benchmark_results_sprint4_multiworker.json) (current) and
[`benchmark_results_sprint4.json`](benchmark_results_sprint4.json) (superseded baseline).

## Result labels

The same labels as the cost results in [`COST_RESULTS_SPRINT4.md`](COST_RESULTS_SPRINT4.md):

| Label | Where it applies in this file |
|---|---|
| Measured resource consumption | Latency, throughput, CPU, resident memory, database connections and query counts from these runs |
| Simulated usage | Provider calls, credits and cache results. They come from the mock provider (300 ms per call) and a synthetic demand mix |
| Actual expenditure | None: no BestTime call, balance check or paid resource was used |
| Projected monthly expenses | Not in this file. The monthly projections are in `COST_RESULTS_SPRINT4.md` |

## Current result: separate load generator, 1, 2 and 4 API workers

Code: `5c9d0cb` (query reduction), with the harness committed in `42c2408`. "Before" is `761423d`, the pre-optimization
code, measured with the same harness. Both runs used the same database clone, the same requests and the same mock
provider responses. Each table cell is one run. Multi-worker cells vary by up to 2x between runs, because connections
stay on the worker that accepted them (see the bottleneck notes).

### Conditions

| Item | Value |
|---|---|
| Host | 8 logical CPUs (Intel Xeon Platinum 8488C, 4 cores x 2 threads), 30 GiB RAM, no cgroup CPU limit |
| OS / runtime | Linux 6.1.193 (Amazon Linux 2023), Python 3.12.16, uvicorn 0.58.0, uvloop 0.24.0, httptools 0.9.0, asyncpg 0.32.0, httpx 0.29.0 |
| Database | PostgreSQL 16.10 on the same host; `shared_buffers` 1GB, `work_mem` 64MB, `max_connections` 100 |
| Data | `rova_bench`, a clone of the restored development catalogue, `alembic upgrade head` (0013), `vacuum analyze`; dropped afterwards |
| API server | `uvicorn --app-dir scripts bench_server:app --workers N`, access log off, no `--reload` |
| App settings | `db_pool_size` 10, `db_max_overflow` 10, `besttime_max_concurrency` 4, `besttime_singleflight_wait_seconds` 25, no Redis; scratch credit and trigger limits raised |
| Load generator | separate Python process (asyncio + httpx), one keep-alive connection per virtual user; CPU at most 37 % of one CPU (peak in the resource table below) |
| Mock provider | 300 ms per call (0 ms while warming), live levels about 30 % low / 40 % moderate / 30 % high |
| Demand | 1,400 venues (100 per country in 14 countries), 840 warmed, 20 hot (GB), seed 20261226 |
| Mix | 70 % cached crowd state, 20 % Quiet Nearby `fetch=cache`, 10 % demand on warmed venues; 1,000 requests per level (2,000 at 100) |
| Empty cache | 20 / 50 / 100 / 100 requests at 1 / 10 / 50 / 100 clients. 1 client: cache emptied before each request. Others: emptied once, distinct origins (they are neighbours, so later requests can reuse venues) |
| Commits | after `5c9d0cb`, before `761423d` |

### Reproduce

From `ROVA/backend`. `with_local_pg.sh` starts and stops PostgreSQL; one database operator at a time.
```bash
export UV_PYTHON_INSTALL_DIR=/projects/sandbox/.runtime/uv-python UV_CACHE_DIR=/projects/sandbox/.runtime/uv-cache
git worktree add --detach ../../.worktrees/rova-s4f-before 761423d   # only for the "before" run
env -u ROVA_BESTTIME_API_KEY_PRIVATE -u ROVA_BESTTIME_API_KEY_PUBLIC scripts/with_local_pg.sh uv run bash -ec '
  export ROVA_BENCH_DATABASE_URL=postgresql+asyncpg://rova@127.0.0.1:55432/rova_bench
  createdb -h 127.0.0.1 -p 55432 -U rova -T rova rova_bench
  ROVA_DATABASE_URL=$ROVA_BENCH_DATABASE_URL alembic upgrade head
  psql -h 127.0.0.1 -p 55432 -U rova -d rova_bench -c "vacuum analyze"
  python scripts/multiworker_budget_check.py --workers 1 2 4 --out /tmp/budget_check.json
  python scripts/multiworker_bench.py --workers 1 --app-dir "$PWD/../../.worktrees/rova-s4f-before/backend" --out /tmp/before.json
  python scripts/multiworker_bench.py --workers 1 2 4 --out /tmp/after.json
  dropdb -h 127.0.0.1 -p 55432 -U rova rova_bench'
git worktree remove ../../.worktrees/rova-s4f-before
```
Duration about 25 minutes. Raw JSON: `docs/backend/crowd-intelligence/benchmark_results_sprint4_multiworker.json`.


## Results against the targets

Targets: cached crowd state P95 below 100 ms, and cache-only Quiet Nearby P95 below 250 ms.

* **Concurrency check: PASSED** for 1, 2 and 4 workers (15 of 15 scenarios, run on the committed harness). No Quiet
  Nearby operation exceeded 12 credits; daily, monthly and total monthly limits were filled exactly and never exceeded.
* **Targets** (cached crowd state P95 < 100 ms, cache-only Quiet Nearby P95 < 250 ms):
  * 1 client: both met at every worker count.
  * 10 clients: both met only with 4 workers (state 30 / 50 ms; Quiet Nearby 247 / 242 ms, little margin). Missed with 1
    worker. With 2 workers missed in the final run; the earlier run met both on concentrated traffic only (58 / 235 ms).
  * 50 and 100 clients: both missed at every worker count.
* **Measured capacity (cached mix):** 1 worker 89-100 req/s at every level from 10 to 100 clients, API process at
  99-100 % of one CPU, no errors. 2 workers 108-187 req/s, 4 workers 112-246 req/s across both runs.


## Mixed traffic: latency, throughput and errors

### Concentrated traffic (20 venues, GB)

| Server | Clients | Requests | Req/s | Errors | Cached crowd state P50/P95/P99 ms | Cache-only Quiet Nearby P50/P95/P99 ms |
|---|---:|---:|---:|---:|---|---|
| before 761423d, 1w | 1 | 1000 | 54 | 0 | 6 / 8 / 9 | 53 / 167 / 175 |
| after, 1w | 1 | 1000 | 57 | 0 | 6 / 8 / 8 | 50 / 165 / 168 |
| after, 2w | 1 | 1000 | 59 | 0 | 5 / 7 / 8 | 49 / 160 / 169 |
| after, 4w | 1 | 1000 | 59 | 0 | 6 / 8 / 8 | 50 / 164 / 168 |
| before 761423d, 1w | 10 | 1000 | 89 | 0 | 44 / 195 / 220 | 209 / 310 / 357 |
| after, 1w | 10 | 1000 | 96 | 0 | 41 / 184 / 213 | 168 / 308 / 347 |
| after, 2w | 10 | 1000 | 108 | 0 | 30 / 175 / 201 | 150 / 280 / 307 |
| after, 4w | 10 | 1000 | 246 | 0 | 9 / 30 / 83 | 86 / 247 / 259 |
| before 761423d, 1w | 50 | 1000 | 83 | 0 | 281 / 1324 / 1886 | 519 / 1559 / 2116 |
| after, 1w | 50 | 1000 | 90 | 0 | 249 / 1388 / 2408 | 491 / 1677 / 2102 |
| after, 2w | 50 | 1000 | 116 | 0 | 199 / 775 / 1379 | 406 / 1196 / 1553 |
| after, 4w | 50 | 1000 | 190 | 0 | 95 / 302 / 361 | 346 / 585 / 759 |
| before 761423d, 1w | 100 | 2000 | 83 | 0 | 358 / 3290 / 5236 | 740 / 3625 / 5029 |
| after, 1w | 100 | 2000 | 92 | 0 | 465 / 2998 / 4498 | 660 / 3060 / 4604 |
| after, 2w | 100 | 2000 | 134 | 0 | 285 / 1675 / 2794 | 523 / 1965 / 2936 |
| after, 4w | 100 | 2000 | 207 | 0 | 221 / 708 / 1090 | 534 / 1072 / 1779 |


### Dispersed traffic (840 venues, 14 countries)

| Server | Clients | Requests | Req/s | Errors | Cached crowd state P50/P95/P99 ms | Cache-only Quiet Nearby P50/P95/P99 ms |
|---|---:|---:|---:|---:|---|---|
| before 761423d, 1w | 1 | 1000 | 58 | 0 | 6 / 8 / 9 | 43 / 160 / 182 |
| after, 1w | 1 | 1000 | 64 | 0 | 5 / 7 / 8 | 37 / 149 / 157 |
| after, 2w | 1 | 1000 | 65 | 0 | 5 / 8 / 8 | 37 / 153 / 169 |
| after, 4w | 1 | 1000 | 65 | 0 | 5 / 7 / 8 | 40 / 157 / 167 |
| before 761423d, 1w | 10 | 1000 | 88 | 0 | 51 / 201 / 233 | 176 / 326 / 339 |
| after, 1w | 10 | 1000 | 100 | 0 | 42 / 189 / 218 | 151 / 294 / 309 |
| after, 2w | 10 | 1000 | 127 | 0 | 21 / 153 / 183 | 105 / 258 / 281 |
| after, 4w | 10 | 1000 | 186 | 0 | 10 / 50 / 169 | 76 / 242 / 278 |
| before 761423d, 1w | 50 | 1000 | 78 | 0 | 303 / 1457 / 2300 | 564 / 1658 / 3328 |
| after, 1w | 50 | 1000 | 95 | 0 | 262 / 1198 / 2042 | 437 / 1188 / 2055 |
| after, 2w | 50 | 1000 | 141 | 0 | 132 / 448 / 725 | 400 / 835 / 1014 |
| after, 4w | 50 | 1000 | 162 | 0 | 101 / 359 / 454 | 307 / 592 / 662 |
| before 761423d, 1w | 100 | 2000 | 81 | 0 | 378 / 3551 / 5753 | 644 / 3662 / 5733 |
| after, 1w | 100 | 2000 | 93 | 0 | 470 / 3056 / 5277 | 668 / 3328 / 4915 |
| after, 2w | 100 | 2000 | 160 | 0 | 286 / 1341 / 2039 | 474 / 1590 / 2075 |
| after, 4w | 100 | 2000 | 112 | 0 | 225 / 2214 / 3668 | 423 / 2205 / 3174 |


## Empty-cache Quiet Nearby (paid path)


| Server | Clients | Requests | Req/s | Errors | P50/P95/P99 ms | Queries avg/max | Verified alternative | Requests that paid | Calls | Credits | Max credits/request | Cache hits/misses | Deduplicated |
|---|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---|---:|
| before 761423d, 1w | 1 | 20 | 0.39 | 0 | 2848 / 2911 / 3041 | 150.2 / 180 | 10 | 20 | 142 | 213 | 12 | 2 / 71 | 0 |
| after, 1w | 1 | 20 | 0.4 | 0 | 2786 / 2844 / 2939 | 103.5 / 122 | 10 | 20 | 142 | 213 | 12 | 2 / 71 | 0 |
| after, 2w | 1 | 20 | 0.4 | 0 | 2803 / 2907 / 2926 | 103.5 / 122 | 10 | 20 | 142 | 213 | 12 | 2 / 71 | 0 |
| after, 4w | 1 | 20 | 0.4 | 0 | 2794 / 2934 / 2938 | 103.5 / 122 | 10 | 20 | 142 | 213 | 12 | 2 / 71 | 0 |
| before 761423d, 1w | 10 | 50 | 2.84 | 0 | 1650 / 6227 / 6321 | 101.6 / 202 | 41 | 49 | 216 | 324 | 12 | 3 / 108 | 0 |
| after, 1w | 10 | 50 | 2.86 | 0 | 1813 / 6138 / 6161 | 66.9 / 122 | 42 | 49 | 216 | 324 | 12 | 3 / 108 | 0 |
| after, 2w | 10 | 50 | 4.12 | 0 | 1257 / 4945 / 4972 | 66.9 / 122 | 42 | 49 | 216 | 324 | 12 | 3 / 108 | 0 |
| after, 4w | 10 | 50 | 4.86 | 0 | 932 / 3707 / 3787 | 66.9 / 122 | 40 | 49 | 216 | 324 | 12 | 3 / 108 | 0 |
| before 761423d, 1w | 50 | 100 | 3.42 | 0 | 7520 / 26787 / 27814 | 93.6 / 248 | 99 | 99 | 370 | 555 | 12 | 3 / 193 | 13 |
| after, 1w | 50 | 100 | 3.4 | 0 | 7533 / 26953 / 28053 | 60.2 / 146 | 99 | 97 | 374 | 561 | 12 | 7 / 195 | 12 |
| after, 2w | 50 | 100 | 5.84 | 0 | 5854 / 16212 / 16506 | 57.5 / 127 | 98 | 100 | 356 | 534 | 12 | 4 / 183 | 7 |
| after, 4w | 50 | 100 | 8.28 | 0 | 3009 / 10565 / 11461 | 55.4 / 122 | 97 | 99 | 342 | 513 | 12 | 4 / 173 | 3 |
| before 761423d, 1w | 100 | 100 | 3.13 | 0 | 19307 / 31682 / 31985 | 104.6 / 206 | 100 | 100 | 418 | 627 | 12 | 6 / 219 | 18 |
| after, 1w | 100 | 100 | 3.02 | 0 | 20061 / 32793 / 33081 | 67.5 / 122 | 100 | 100 | 430 | 645 | 12 | 5 / 223 | 14 |
| after, 2w | 100 | 100 | 5.53 | 0 | 10271 / 17778 / 18068 | 61.9 / 123 | 99 | 100 | 390 | 585 | 12 | 4 / 198 | 6 |
| after, 4w | 100 | 100 | 3.96 | 0 | 12623 / 24710 / 24999 | 64.4 / 147 | 94 | 100 | 405 | 608 | 12 | 3 / 209 | 13 |


## Resources and database connections


CPU: 100 % = one logical CPU.

| Server | Phase | Clients | API CPU % | PostgreSQL CPU % | Load generator CPU % | API RSS peak MB | DB connections peak / active peak |
|---|---|---:|---:|---:|---:|---:|---|
| before 761423d, 1w | mixed_concentrated | 1 | 54 | 30 | 8 | 150 | 8 / 1 |
| after, 1w | mixed_concentrated | 1 | 54 | 31 | 9 | 151 | 8 / 1 |
| after, 2w | mixed_concentrated | 1 | 54 | 31 | 9 | 331 | 8 / 1 |
| after, 4w | mixed_concentrated | 1 | 55 | 31 | 9 | 613 | 9 / 1 |
| before 761423d, 1w | mixed_concentrated | 10 | 100 | 65 | 12 | 162 | 10 / 3 |
| after, 1w | mixed_concentrated | 10 | 100 | 69 | 15 | 160 | 10 / 3 |
| after, 2w | mixed_concentrated | 10 | 110 | 77 | 15 | 345 | 14 / 4 |
| after, 4w | mixed_concentrated | 10 | 306 | 198 | 37 | 637 | 12 / 7 |
| before 761423d, 1w | mixed_concentrated | 50 | 99 | 60 | 12 | 169 | 20 / 5 |
| after, 1w | mixed_concentrated | 50 | 99 | 65 | 13 | 166 | 20 / 7 |
| after, 2w | mixed_concentrated | 50 | 128 | 86 | 18 | 363 | 32 / 7 |
| after, 4w | mixed_concentrated | 50 | 237 | 163 | 29 | 662 | 49 / 14 |
| before 761423d, 1w | mixed_concentrated | 100 | 99 | 59 | 12 | 171 | 20 / 4 |
| after, 1w | mixed_concentrated | 100 | 99 | 62 | 13 | 172 | 20 / 5 |
| after, 2w | mixed_concentrated | 100 | 156 | 104 | 21 | 369 | 40 / 13 |
| after, 4w | mixed_concentrated | 100 | 277 | 180 | 34 | 682 | 68 / 20 |
| before 761423d, 1w | mixed_dispersed | 1 | 63 | 22 | 9 | 170 | 10 / 1 |
| after, 1w | mixed_dispersed | 1 | 61 | 22 | 10 | 171 | 10 / 1 |
| after, 2w | mixed_dispersed | 1 | 61 | 22 | 10 | 369 | 20 / 1 |
| after, 4w | mixed_dispersed | 1 | 64 | 22 | 10 | 680 | 38 / 1 |
| before 761423d, 1w | mixed_dispersed | 10 | 100 | 39 | 13 | 170 | 10 / 3 |
| after, 1w | mixed_dispersed | 10 | 100 | 39 | 14 | 171 | 10 / 3 |
| after, 2w | mixed_dispersed | 10 | 133 | 53 | 18 | 369 | 20 / 2 |
| after, 4w | mixed_dispersed | 10 | 218 | 85 | 30 | 680 | 38 / 3 |
| before 761423d, 1w | mixed_dispersed | 50 | 99 | 37 | 12 | 170 | 20 / 4 |
| after, 1w | mixed_dispersed | 50 | 99 | 40 | 13 | 170 | 20 / 4 |
| after, 2w | mixed_dispersed | 50 | 156 | 70 | 22 | 370 | 40 / 9 |
| after, 4w | mixed_dispersed | 50 | 201 | 83 | 26 | 680 | 55 / 12 |
| before 761423d, 1w | mixed_dispersed | 100 | 99 | 36 | 12 | 171 | 20 / 4 |
| after, 1w | mixed_dispersed | 100 | 99 | 38 | 14 | 171 | 20 / 7 |
| after, 2w | mixed_dispersed | 100 | 179 | 74 | 25 | 370 | 40 / 12 |
| after, 4w | mixed_dispersed | 100 | 136 | 51 | 19 | 683 | 48 / 6 |
| before 761423d, 1w | empty_cache_qn | 1 | 7 | 4 | 1 | 170 | 10 / 1 |
| after, 1w | empty_cache_qn | 1 | 6 | 4 | 1 | 171 | 10 / 1 |
| after, 2w | empty_cache_qn | 1 | 6 | 4 | 1 | 369 | 20 / 1 |
| after, 4w | empty_cache_qn | 1 | 6 | 4 | 2 | 682 | 38 / 1 |
| before 761423d, 1w | empty_cache_qn | 10 | 30 | 13 | 1 | 170 | 10 / 3 |
| after, 1w | empty_cache_qn | 10 | 24 | 11 | 1 | 171 | 10 / 4 |
| after, 2w | empty_cache_qn | 10 | 37 | 17 | 1 | 369 | 20 / 3 |
| after, 4w | empty_cache_qn | 10 | 48 | 19 | 2 | 684 | 38 / 4 |
| before 761423d, 1w | empty_cache_qn | 50 | 35 | 16 | 1 | 172 | 20 / 15 |
| after, 1w | empty_cache_qn | 50 | 28 | 14 | 1 | 199 | 20 / 14 |
| after, 2w | empty_cache_qn | 50 | 45 | 22 | 2 | 385 | 30 / 14 |
| after, 4w | empty_cache_qn | 50 | 68 | 32 | 3 | 690 | 48 / 7 |
| before 761423d, 1w | empty_cache_qn | 100 | 35 | 16 | 1 | 176 | 20 / 19 |
| after, 1w | empty_cache_qn | 100 | 27 | 13 | 1 | 222 | 20 / 14 |
| after, 2w | empty_cache_qn | 100 | 48 | 25 | 2 | 398 | 40 / 30 |
| after, 4w | empty_cache_qn | 100 | 34 | 17 | 2 | 721 | 48 / 27 |


## Database query counts and cache effectiveness


| Server | Traffic | Clients | Avg queries: state / QN cache / demand | Max | Provider calls | Cache hits / misses | Requests per worker |
|---|---|---:|---|---|---:|---|---|
| before 761423d, 1w | concentrated | 1 | 4.0 / 16.0 / 10.0 | 4 / 16 / 10 | 0 | 92 / 0 | [1000] |
| after, 1w | concentrated | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 92 / 0 | [1000] |
| after, 2w | concentrated | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 92 / 0 | [1000] |
| after, 4w | concentrated | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 92 / 0 | [1000] |
| before 761423d, 1w | concentrated | 100 | 4.0 / 16.0 / 10.0 | 4 / 16 / 10 | 0 | 202 / 0 | [2000] |
| after, 1w | concentrated | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 202 / 0 | [2000] |
| after, 2w | concentrated | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 202 / 0 | [1320, 680] |
| after, 4w | concentrated | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 202 / 0 | [680, 680, 480, 160] |
| before 761423d, 1w | dispersed | 1 | 4.0 / 16.0 / 10.0 | 4 / 16 / 10 | 0 | 101 / 0 | [1000] |
| after, 1w | dispersed | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 101 / 0 | [1000] |
| after, 2w | dispersed | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 101 / 0 | [1000] |
| after, 4w | dispersed | 1 | 3.0 / 11.0 / 8.0 | 3 / 11 / 8 | 0 | 101 / 0 | [1000] |
| before 761423d, 1w | dispersed | 100 | 4.0 / 16.0 / 10.1 | 4 / 16 / 25 | 0 | 217 / 0 | [2000] |
| after, 1w | dispersed | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 10 | 0 | 217 / 0 | [2000] |
| after, 2w | dispersed | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 10 | 0 | 217 / 0 | [1120, 880] |
| after, 4w | dispersed | 100 | 3.0 / 11.0 / 8.0 | 3 / 11 / 10 | 0 | 217 / 0 | [1540, 200, 160, 100] |

## Cache, deduplication and operation cap

* Mixed phase: 100 % cache hits for demand requests (0 provider calls, 0 misses). The venues were warmed, so this is by
  construction. Queries per request: cached state 4 -> 3, cache-only Quiet Nearby 16 -> 11, warmed demand 10 -> 8.
* 100 identical concurrent demands, one cold venue: 2 provider calls (3 credits), also with requests spread over 2, 3 and
  4 workers. 50 identical Quiet Nearby demands, one cold origin: 4 calls, 6 credits.
* Empty cache under concurrency: provider calls and credits vary between runs (340-430 calls at 50-100 clients) because
  overlapping origins share venues or miss each other depending on timing. Maximum per request stayed 12.
* Empty cache queries: max 180 -> 122 at 1 client. Under concurrency the maximum reaches 146 (after) and 266 (before),
  as followers poll the single-flight marker every 0.2 s.


100 concurrent paid Quiet Nearby requests per scenario, mock 100 ms per call, each on a fresh server. Credits are read
from `besttime_usage`; per-request credits are attributed by the ledger row id returned to that request.

| Scenario | Limit | Workers | Max credits/request | Ledger credits (day = month) | Calls = ledger rows | Blocked reservations | Result |
|---|---|---:|---:|---:|---:|---:|---|
| per_request_cap | none | 1 | 12 | 570 | 380 | 0 | pass |
| same_origin | none | 1 | 12 | 12 | 8 | 0 | pass |
| daily_limit | 37 | 1 | 3 | 37 | 19 | 199 | pass |
| monthly_limit | 31 | 1 | 3 | 31 | 16 | 198 | pass |
| total_monthly_limit | 29 | 1 | 3 | 29 | 15 | 198 | pass |
| per_request_cap | none | 2 | 12 | 564 | 376 | 0 | pass |
| same_origin | none | 2 | 12 | 12 | 8 | 0 | pass |
| daily_limit | 37 | 2 | 3 | 37 | 19 | 195 | pass |
| monthly_limit | 31 | 2 | 3 | 31 | 16 | 196 | pass |
| total_monthly_limit | 29 | 2 | 3 | 29 | 15 | 198 | pass |
| per_request_cap | none | 4 | 12 | 552 | 368 | 0 | pass |
| same_origin | none | 4 | 12 | 12 | 8 | 0 | pass |
| daily_limit | 37 | 4 | 3 | 37 | 20 | 191 | pass |
| monthly_limit | 31 | 4 | 3 | 31 | 16 | 198 | pass |
| total_monthly_limit | 29 | 4 | 3 | 29 | 15 | 193 | pass |

`same_origin` (100 requests for one origin) paid once: 8 calls, 12 credits. All scenarios: 0 errors, and more than one
worker served requests when more than one was configured. In the budget scenarios the day and month sums are equal
because the scratch ledger starts empty, so "monthly limit" proves the month sum is enforced, not a multi-day carry-over.
Memory: API RSS about 170 MB with 1 worker, 370 MB with 2, 680 MB with 4. PostgreSQL summed RSS 1.2-8.8 GB; it counts
shared buffers once per backend, so it overstates real use.


## Query optimization before and after (1 worker)

Final run: throughput is 5-22 % higher after. Median cache-only Quiet Nearby latency is 3-128 ms lower at seven of the
eight traffic x client cells and 24 ms higher at one (dispersed, 100 clients). P95 differences are mostly within
run-to-run variation. Empty-cache latency is unchanged within noise (provider time dominates). No target changes from
missed to met.


## Bottleneck and measured capacity

1. **Cached reads: API CPU.** One worker is pinned at one logical CPU from 10 clients up while PostgreSQL uses 37-72 %,
   so added latency is queueing in the Python event loop. Cache-only Quiet Nearby costs far more than a state read (P50 at
   1 client 37-53 ms against 5-6 ms) and therefore dominates that CPU. It was not profiled in this step.
2. **Scaling is uneven with `uvicorn --workers`.** Workers share one listening socket and a kept-alive connection stays
   on the worker that accepted it. Final run examples: 2 workers, 10 clients: 900 / 100 requests; 4 workers, 100 clients
   dispersed: 1540 / 200 / 160 / 100 (112 req/s, API 136 % CPU). This is why the two runs differ by up to 2x in some
   multi-worker cells. A load balancer that balances per request was not tested.
3. **Shared host (inference):** 8 logical CPUs are 4 physical cores, shared by API, PostgreSQL and load generator. At 4
   workers / 100 clients concentrated, API 277 % + PostgreSQL 180 % + load generator 34 %.
4. **Empty-cache (paid) path: the provider concurrency setting**, not CPU. `besttime_max_concurrency=4` per process at
   300 ms per mock call allows 13.3 calls/s per worker. Measured with 1 worker: 12.4-13.0 calls/s at 10-100 clients, API
   at 24-34 % CPU. More workers raise the ceiling (17.6-22.8 with 2, 16-39 with 4, limited by the same imbalance), which
   also means the total upstream concurrency is 4 x workers.


* Global credit limits, the reservation lock and single-flight markers live in PostgreSQL and held across processes.
* The circuit breaker, the provider semaphore and, without Redis, the in-memory rate limiter (including
  `besttime_user_daily_triggers` and `besttime_ip_hourly_triggers`) are **per process**: with N workers those limits are
  up to N times looser. The benchmark raised the trigger limits, so this is from the code (`app/core/ratelimit.py`), not
  measured. The Dockerfile starts one worker. Set `ROVA_REDIS_URL` before running several.
* Database connections: each worker may open `10 + 10`. With 4 workers the peak was 80 (shared-pool run) against
  PostgreSQL `max_connections=100`; 5 or more workers at these settings could exceed it. At 100 clients 1 worker used
  all 20, with up to 20 idle in transaction at peak (2 workers 36, 4 workers 48).


## Superseded baseline: one process, load generator in the same event loop

This run is superseded by the current result above. It is kept for comparison only. The load generator ran in the
same Python event loop as the API, and its numbers are not comparable with the multi-worker tables. Its
"not covered" list is partly answered by the current result: separate processes were measured. Network latency,
real provider latency, physical devices and 100,000 simultaneous users were still not measured.

### Conditions

| Item | Value |
|---|---|
| Date (sandbox clock) | 2026-12-26, run started 22:02 UTC and ended 22:07, inside one clock hour |
| Code | the commit that adds this file |
| Database | `rova_bench`, a clone of the development catalogue (1,199,311 venues, head `0013`); dropped after the run |
| Demand | 1,400 venues: the 100 nearest to one city centre in each of 14 countries (1,395 can reach the provider) |
| Provider | 300 ms simulated per call; live levels about 30 % low, 40 % moderate, 30 % high |
| Host | 8 vCPU (Xeon 8488C), 30 GiB, Python 3.12.16, PostgreSQL 16 local, `shared_buffers` 1 GB |
| App | one process, DB pool 10 + 10 overflow, load generator in the same event loop (ASGITransport) |

### Reproduce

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

### Cached reads and cache-only Quiet Nearby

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

### Uncached requests and Quiet Nearby on demand (sequential)

Local processing is wall time minus 300 ms per provider call.

| Scenario (20 requests each) | Wall P50 / P95 (ms) | Local P50 / P95 (ms) | Provider calls | Max credits | Max DB queries |
|---|---|---|---:|---:|---:|
| Uncached destination (forecast + live) | 704 / 711 | 104 / 111 | 40 | 3 | 57 |
| Quiet Nearby, neighbours already cached | 748 / 840 | 148 / 240 | 40 (origin only) | 3 | 71 |
| Quiet Nearby, empty cache (enrichment) | 2,817 / 2,874 | 421 / 474 | 138 | 12 | 180 |

With an empty cache, 11 of 20 requests found a verified alternative. No request exceeded three alternatives or 12
credits.

### Cache, deduplication and budget

| Check | Result |
|---|---|
| Warm-up | 840 venues, 1,638 provider calls |
| Cache-hit ratio, phase 2 demand requests | 100 % (707 requests, 0 calls). The venues were warmed, so this is by construction |
| 100 identical concurrent demands, one cold venue | 0 non-200; 2 calls (one forecast, one live) instead of up to 200 |
| 50 identical concurrent Quiet Nearby demands, one cold origin | 0 non-200; 8 calls, 12 credits: one shared run |
| Forecast budget set to 0, 20 cold venues | 0 calls, 0 non-200; cached provider data still served |

### Storage and resources

| Item | Value |
|---|---|
| BestTime storage after warming 840 venues (table + indexes, approximate) | venues 1.4 KB and mapping 0.6 KB per venue; ledger 0.3 KB per call |
| App + load generator | 131 CPU seconds over the whole run; peak RSS 177 MB |
| PostgreSQL | 53 CPU seconds; summed RSS up to 1.3 GB at the end (counts shared buffers once per process) |

### Fixed: one query per Quiet Nearby alternative

`GET /quiet-nearby` reloaded every alternative with its own query, because the session's identity map is weak and
had already dropped the rows `quiet.rank` loaded. It now loads them in one query. Queries per request fell from 25 to
16 (cache-only, 10 alternatives) and from 80 to 71 (on demand, warm neighbourhood).
`test_quiet_nearby_query_count_does_not_grow_with_the_number_of_alternatives` covers it. No index was added: no query
plan showed a need.

### Not covered and possible follow-ups

* Not covered: network latency, real provider latency, several server processes or hosts, physical devices, and
  100,000 simultaneous users (monthly usage is only simulated, in the cost projections).
* Not changed: `quiet.rank` builds a full summary (places, photos, sources) for up to 200 candidates to read their
  photo URL. It is a likely CPU saving for Quiet Nearby; it was not profiled.
