# Crowd simulation results (Agent E)

**SIMULATED.** Every input is synthetic. These numbers are not real-world evidence about ROVA, BestTime, any venue or
any user. No provider call, database, network request or personal data was used.

| Item | Value |
|---|---|
| Script | `.agents/tasks/rova-regional-destination-audit/agent-e/crowd_sim.py` (SHA-256 `3386636c056d6d2a210ca0043822c90c1b24ceac1d9973898012c3805160b3dd`) |
| Output | `agent-e/crowd_sim_results.json` (SHA-256 `b2fb5255e94e8f393c3fce6493b85530ad254bb2aaafc8658250535af969f0cb`) |
| Command | In the worktree's `backend/`: `env -i PATH=/usr/bin:/bin HOME=/tmp PYTHONDONTWRITEBYTECODE=1 PYTHONHASHSEED=0 PYTHONPATH=. <agent-c venv>/bin/python <script> <output>` (2.8 s) |
| ROVA code exercised | `main` at `63bcb0e`: `besttime.read.live_condition`, `engine.conditions_for`, `presence.community` and `quiet.rank` are the **real functions**, given synthetic inputs and a fake session. `engine.aggregate_window` and `engine.train_destination` are database-bound and were **re-implemented** from `backend/app/domains/crowds/engine.py:102-158` and `381-453` |
| Randomness | Fixed seeds (7, 11, plus a name-derived offset); reruns give the same output |

## S1. What a count of participating users says

Method: an exact (Garwood) 95 % interval for the expected count, divided by **synthetic** participation shares of
0.1 %, 0.5 %, 1 %, 2 % and 5 %. ROVA's real share is UNAVAILABLE. The real `presence.community` was called with a fake
session returning the count.

| Participating users | 95 % interval, expected participants | Implied total people across the synthetic shares | ROVA `main` (default) | ROVA with display on |
|---:|---|---|---|---|
| 1 | 0.03-5.57 | 1 to 5,572 | `insufficient_data` / `display_disabled` | `below_threshold` |
| 5 | 1.62-11.67 | 32 to 11,668 | same | `below_threshold` |
| 10 | 4.80-18.39 | 96 to 18,390 | same | band `10-24` |
| 50 | 37.1-65.9 | 742 to 65,919 | same | band `25-99` |
| 100 | 81.4-121.6 | 1,627 to 121,627 | same | band `100+` |

Reading: the implied total spans a factor of 75 to 11,000 even with only five candidate shares. The share is unknown
and differs by venue (`SAMPLE_BIAS_AUDIT.md`). A count therefore cannot be turned into attendance, by multiplication
or any other way. ROVA's code never tries (CI-10). This includes the brief's example: 15 users do not mean 15 people,
nor 15 × any factor.

## S2. Can two consecutive first-party counts show the direction of a real change?

Method: two windows with independent Poisson counts. Expected count λ before, λ·r after. Exact probabilities, and the
power of an exact one-sided conditional binomial test at α = 0.05. The second table adds window-to-window variation in
participation (gamma, CV 0.5, synthetic) with 20,000 Monte Carlo trials.

| λ before | No change: count rises anyway | Real ×2: count rises | Real ×0.5: count falls | Test power ×2 | Test power ×1.5 |
|---:|---:|---:|---:|---:|---:|
| 1 | 0.346 | 0.606 | 0.470 | 0.021 | 0.007 |
| 5 | 0.436 | 0.880 | 0.769 | 0.276 | 0.110 |
| 10 | 0.455 | 0.961 | 0.880 | 0.513 | 0.203 |
| 50 | 0.480 | 1.000 | 0.998 | 0.992 | 0.695 |
| 100 | 0.486 | 1.000 | 1.000 | 1.000 | 0.929 |

| λ before | ×1.5, true direction | ×1.5, opposite | ×2, true direction | ×2, opposite |
|---:|---:|---:|---:|---:|
| 1 | 0.476 | 0.265 | 0.574 | 0.214 |
| 5 | 0.627 | 0.300 | 0.749 | 0.197 |
| 10 | 0.668 | 0.292 | 0.781 | 0.190 |
| 50 | 0.702 | 0.289 | 0.816 | 0.178 |
| 100 | 0.704 | 0.291 | 0.819 | 0.179 |

Reading: with pure sampling noise, a direction claim becomes dependable only at tens of expected participants per
window. When participation itself varies, more users do not fix it: the wrong-direction rate levels off near 18-29 %.
That variation is venue- and season-specific, so a fixed user threshold cannot be correct everywhere. The required
evidence is measured direction skill per venue (G3, G4 in `HYBRID_INTELLIGENCE_STRATEGY.md` section 6).

## S3. ROVA's contributor-sample levels and prediction model

Method: one synthetic attraction open 06:00-22:00, peak about 2,000 people present, weekend uplift 1.6, ±20 % noise,
16 weeks of 15-minute windows. Counts are Poisson(true people × participation share). ROVA's rules were applied
unchanged: suppress below 10; percentile among the previous 28 days' publishable windows; at least 12 of them;
≤ 0.4 low, ≤ 0.8 moderate. The **oracle** applies the same percentile rule to the true occupancy of all open windows.
It is what "relative busyness for that place" (`docs/backend/CROWD_METHODOLOGY.md:8`) would be with perfect
observation. The model step re-implements `train_destination`: weekday × hour mode, 14-day hold-out, ready if
accuracy ≥ 0.6 and above the majority baseline.

| Scenario | Peak expected participants (start → end) | Open windows published (last 4 wk) | "High" share of published levels, weeks 5-8 → last 4 | Agreement with oracle (last 4 wk) | Published "low" that were really moderate/high | Oracle-low windows ever published | Model status | Model accuracy vs ROVA levels / vs oracle |
|---|---|---:|---|---:|---|---|---|---|
| A constant, low share | 8.1 → 8.1 | 2.8 % | 0.236 → 0.280 | 0.32 | 11 of 11 | 0 of 717 | insufficient_data | – |
| B constant, mid share | 24.4 → 24.4 | 39.8 % | 0.218 → 0.224 | 0.385 | 259 of 262 | 3 of 717 | failed_validation | 0.579 / 0.360 |
| C share grows ×4 from low | 8.1 → 32.5 | 47.3 % | 0.350 → 0.262 | 0.525 | 245 of 255 | 10 of 717 | **ready** | 0.626 / **0.408** |
| D share grows ×4 from mid | 24.4 → 97.5 | 70.6 % | 0.343 → 0.289 | 0.705 | 247 of 438 | 191 of 717 | **ready** | 0.769 / 0.640 |
| E constant mid share, real crowd +50 % from week 13 | 24.4 → 36.6 | 54.5 % | 0.223 → 0.329 | 0.501 | 246 of 250 | 4 of 641 | **ready** | 0.615 / **0.326** |

Readings:

1. **Suppression changes what "low" means (CI-02).** Windows that are quiet for the venue rarely reach 10
   contributors, so they are not published and never enter the baseline. "Low" then means "low among the busier
   windows". In B, 259 of 262 published "low" labels fell in windows that were moderate or high for that venue. The
   rule never shows a no-data window as quiet. That part is correct. But it does show busy windows as "low".
2. **Adoption growth is visible in the levels.** With the true crowd unchanged, the "high" share in weeks 5-8 was
   0.343-0.350 under growth (C, D) against 0.218-0.236 without (A, B). A real 50 % crowd rise (E) moved the share by a
   similar amount. From counts alone the two cannot be told apart.
3. **The model's own validation does not detect this (CI-03).** In C and E the model reached `ready` while agreeing
   with the oracle in only 41 % and 33 % of hold-out windows. Its score is measured against ROVA's own labels.
4. Only with many contributors and most windows published (D) does agreement with the oracle reach 0.70. Even then
   247 of 438 published "low" labels were wrong in the busier direction.

Limits: one synthetic venue shape; Poisson sampling without OS deferral or duplicate accounts; no timezone handling.
The direction of each effect follows from the rule. The sizes do not transfer to any real venue.

## S4. Source precedence and freshness (real code)

Method: synthetic BestTime mapping and venue objects, and synthetic ROVA condition rows. Passed through the real
`read.live_condition` and the real `engine.conditions_for`, whose provider cache read was replaced by `live_condition`
over the synthetic objects. The typical week is open every hour, and the current venue-local hour has the value 60.
"Proposed" applies the rules of `CONFIDENCE_MODEL.md` (`proposed_label` in the script).

| # | Inputs | `main` output (status / level / basis / reason / typical) | Proposed headline |
|---|---|---|---|
| 01 | Nothing | unavailable / – / – / `no_recent_data` / – | UNAVAILABLE |
| 02 | Live 35 %, fresh | estimated / low / provider_live / – / – | PROVIDER LIVE |
| 03 | Live 130 %, fresh | estimated / high / provider_live / – / – | PROVIDER LIVE |
| 04 | Live 35 % + ROVA sample "high" | estimated / low / provider_live; ROVA row not visible anywhere | PROVIDER LIVE; first-party logged, not compared |
| 05 | Live expired 5 min ago; week 3 days old | unavailable / – / – / `no_recent_data` / moderate 60 | FORECAST (live EXPIRED) |
| 06 | Live never fetched; week 3 days old | **identical to 05** | FORECAST |
| 07 | Live call returned no live data; week fresh | unavailable / – / – / `live_unavailable` / moderate 60 | FORECAST |
| 08 | Live expired; week 40 days old | unavailable / – / – / `no_recent_data` / –, `source=null` | EXPIRED |
| 09 | ROVA sample expired; no provider | unavailable / – / – / `stale` | EXPIRED |
| 10 | Provider outage; ROVA sample "moderate" fresh | estimated / moderate / rova_contributor_sample | UNAVAILABLE (sample unvalidated) |
| 11 | Mapping unsupported | unavailable / `unsupported_venue` | UNAVAILABLE |
| 12 | Operator count "moderate" + live 120 % | observed / moderate / authorized_source / confidence high | LIVE OBSERVED; both logged |
| 13 | ROVA row `insufficient_sample` | unavailable / `insufficient_sample` | INSUFFICIENT DATA |
| 14 | Provider says closed | unavailable / `closed` | CLOSED |

Readings: no input produced a quiet or low value without evidence. That is VERIFIED for these inputs. 05 and 06 are
the same (CI-07). In 04 and 12 one current source is hidden without trace (CI-04). In 10 an unvalidated first-party
level is shown when the provider fails. That is off by default today, because the sample has no feed.

## S5. Quiet Nearby ranking (real code)

Method: the real `quiet.rank` with six synthetic candidates in one category. The origin has a ROVA contributor-sample
level "high". Opening hours are unknown, and crowd lookups return the synthetic conditions.

| Candidate | Synthetic crowd | `verification` | Reason text |
|---|---|---|---|
| B | provider live 35 % ("low") | verified_low | "Quieter than usual for this place right now (BestTime.app)" |
| A | ROVA sample "low" | **verified_quieter** | "Low crowd now vs high at your selected place" |
| F | ROVA sample "moderate" | **verified_quieter** | "Moderate crowd now vs high at your selected place" |
| E | typical "low" only | unverified | "Typically quiet at this hour (usual pattern, not live)" |
| C | no data | unverified | "No current crowd data; shown as a nearby alternative only" |
| D | provider live "high" | excluded | – |

Readings: A and F are compared across venues on venue-relative percentiles (CI-05). B's text claims "quieter than
usual" from a level cut-off; whether 35 % is below usual depends on that hour's typical value, which is not consulted
(CI-06). C and E are correctly not claimed as quieter. The same `comparable` rule is on `perf-batch3`
(`backend/app/domains/crowds/quiet.py:154` on that branch).

## Not simulated

Real BestTime coverage and live availability (REQUIRES AUTHORISED PROVIDER VALIDATION). OS deferral, battery and
geofence latency (needs devices, B-35). Real participation rates (UNAVAILABLE). Credit and cost effects (Agent H).
