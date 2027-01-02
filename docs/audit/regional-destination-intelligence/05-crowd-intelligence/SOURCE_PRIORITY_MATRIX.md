# Source priority matrix (Agent E)

Base `main` at `63bcb0e`, 2026-12-31. Prefixes as in `HYBRID_INTELLIGENCE_STRATEGY.md`.

## 1. The sources and their scales

| Source (brief label) | Unit / scale | Comparable across venues? | Documented accuracy or confidence | Fresh for | Evidence |
|---|---|---|---|---|---|
| Authorised count feed (LIVE OBSERVED) | People counted by an operator; level from count ÷ capacity at ROVA cut-offs 0.4 and 0.75 (`CR/engine.py:171-177`), or the feed's own level | Yes when both have counts and capacities. The cut-offs are ROVA's | Depends on the feed; none exists for the launch regions | Feed-given, 5-240 min (`CR/schemas.py:300`) | STATICALLY VERIFIED |
| BestTime live (PROVIDER LIVE) | % of this venue's busiest typical hour, can exceed 100 | **No** (provider unit) | None published | To the end of the venue-local hour, at most 60 min | DOCUMENTED (`R/03-besttime/OFFICIAL_CAPABILITIES.md` section 2); STATICALLY VERIFIED |
| BestTime typical week (FORECAST) | Same scale, for a typical weekday and hour | **No** | None published; "typical week" from recent weeks | Provider: refresh every 2-4 weeks. ROVA: usable to 35 days | DOCUMENTED; `BE/core/config.py:118` |
| ROVA prediction (HISTORICAL ESTIMATE) | Modal ROVA level per weekday-hour | **No** (inherits the percentile scale) | Hold-out accuracy against ROVA's own levels (CI-03) | 48 h horizon, retrained daily | STATICALLY VERIFIED |
| ROVA contributor sample | Percentile of the distinct-contributor count among this venue's publishable windows in 28 days | **No** (venue-relative by construction, `docs/backend/CROWD_METHODOLOGY.md:8`) | None; confidence rule unexplained (CI-08) | 60 min after the window | STATICALLY VERIFIED |
| Venue presence (FIRST-PARTY TREND, future) | Distinct participating accounts, banded 10-24 / 25-99 / 100+ | **No**: depends on each venue's adoption, permission and detection yield | None | 45 min per record | STATICALLY VERIFIED |

## 2. Priority per user question

"1" is used first. A lower row is used only when every higher row is missing. **Rows are never combined into one
number.**

| Question (brief section 2) | 1 | 2 | 3 | 4 | Never |
|---|---|---|---|---|---|
| How crowded is this place now? | LIVE OBSERVED | PROVIDER LIVE | FORECAST, worded as usual pattern | UNAVAILABLE with reason | First-party band as a crowd level; absence as quiet |
| Is this a good time to visit (now or later today)? | FORECAST for the hours asked about | HISTORICAL ESTIMATE only if validated against an independent reference (not true of today's model, CI-03) | UNAVAILABLE | – | Live for a future hour |
| Is it quieter or busier than usual right now? | PROVIDER LIVE vs FORECAST for the same venue and hour | LIVE OBSERVED vs the same feed's history | Validated first-party direction cue (Stage 3, G3/G4) | UNAVAILABLE | Comparing to another venue |
| Is there a quieter alternative nearby? | Two LIVE OBSERVED counts with capacities | A candidate that is low **for itself** (PROVIDER LIVE or FORECAST), worded as such | `unverified` discovery only | – | Cross-venue comparison of venue-relative values (CI-05) |
| Should ROVA spend a credit to refresh? | Typical week says closed → no call (exists) | Recorded no-live streak → no call (exists) | Validated first-party "no change" (Stage 3, G6) → no call | – | Unvalidated first-party signal |

## 3. Today's precedence compared with this matrix

| `conditions_for` rule (`docs/backend/crowd-intelligence/SPRINT4_REPORT.md:62-71`) | Matrix | Gap |
|---|---|---|
| 1 operator/demo row | LIVE OBSERVED first | Same |
| 2 BestTime live | PROVIDER LIVE second | Same |
| 3 ROVA contributor sample | Not shown until validated | Differs: today it is shown when present (S4-10). Off by default, so no live effect yet |
| 4-6 closed, typically closed, typical | FORECAST and closed states | Same |
| 7 unavailable | UNAVAILABLE | Same; EXPIRED is not separated (CI-07) |
| Quiet Nearby `comparable` excludes only `provider_live` (`CR/quiet.py:91`) | Only absolute counts are comparable across venues | CI-05 |
| Heatmap drops a ROVA cell when a provider cell exists (`CR/router.py:290-293`) | Same priority | Disagreement not logged (CI-04) |

## 4. Conflict rules

| Conflict | Rule | Why |
|---|---|---|
| LIVE OBSERVED vs PROVIDER LIVE | Show the count-based level. Add no confidence for agreement. Log both | Different scales. A count source is closer to ground truth, but no feed's accuracy is known |
| PROVIDER LIVE vs FORECAST (same venue, same hour) | Show live. A "vs usual" cue is allowed | Same provider scale for the same venue (`OFFICIAL_CAPABILITIES.md` section 2, docs L963-967) |
| PROVIDER LIVE vs first-party (unvalidated) | Show provider. First-party internal only. Log both | No calibration exists |
| PROVIDER LIVE vs first-party (validated direction cue) | Show provider level. Show the cue only if it agrees in direction with live-vs-typical. If they disagree, show neither cue and keep the level's wording plain | Disagreement lowers what may be claimed (`CONFIDENCE_MODEL.md` section 4) |
| Two venues on venue-relative scales | No "quieter than" claim | Units differ by construction |
| Provider says closed vs first-party presence present | Show "Closed now" from the provider. Log the conflict as a data-quality signal (wrong hours, wrong match, or a spoofed or stale presence) | Presence is a device claim the server cannot verify (`CR/presence.py:3-4`) |
