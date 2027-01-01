# Data freshness model (Agent E)

Base `main` at `63bcb0e`, 2026-12-31. Prefixes as in `HYBRID_INTELLIGENCE_STRATEGY.md`.

## 1. Lifetimes today

| Data | Provider guidance | ROVA valid until | ROVA after expiry | Deleted | Evidence |
|---|---|---|---|---|---|
| BestTime live | "Must be refreshed every clock hour" | End of the venue-local hour, at most 60 min; closed up to the next opening, at most 12 h; after 3 "no live" answers, 24 h | Ignored; falls to typical or `no_recent_data` (`CR/besttime/read.py:106`, `112-133`) | 1 day after expiry | DOCUMENTED (`R/03-besttime/OFFICIAL_CAPABILITIES.md` section 6); `R/03-besttime/EXISTING_INTEGRATION_AUDIT.md` section 4 |
| BestTime typical week | New forecast every 2-4 weeks | Refresh due after 14 days (7 if hot); usable to 35 days (`BE/core/config.py:115-118`) | Dropped from conditions; `/typical-week` returns `stale=true` | 60 days after last fetch | Same. Refresh happens only through `typical-week?fetch=demand`, which Android never calls (BT-002) |
| Authorised reading | Feed-defined | `valid_for_minutes` 5-240 (`CR/schemas.py:300`) | Not selected (`CR/engine.py:189-193`) | Not reviewed | STATICALLY VERIFIED |
| Contributor-sample condition | – | 60 min after the window ends (`config.py:75`) | `unavailable`/`stale` (`CR/engine.py:318-319`) | Raw rows 48 h; aggregates 400 days (`BE/workers/tasks.py:43-48`) | STATICALLY VERIFIED |
| Presence record | – | 45 min after the last confirmation (fresh 30 + grace 15) | Not counted | Purged hourly at expiry; event hashes 48 h | `CR/presence.py:105`, `151-157` |
| Prediction windows | – | 48 hours ahead, retrained daily | `outside_prediction_horizon` | – | `CR/engine.py:439-452`; `BE/workers/scheduler.py:17` |
| Response freshness | – | `max_age_seconds = 120` on every crowd response | Client should refetch | – | `CR/router.py:58-66` |
| BestTime mapping | Same venue → same id | Indefinite while matched | – | With the destination row | BT-012 |

## 2. Gaps

| Id | Gap | Effect | Class |
|---|---|---|---|
| CI-07 | Expired provider live is indistinguishable from never fetched; an old typical week from no data | The user cannot see "last live reading 2 h ago" or "forecast out of date". The app says "Crowd data unavailable" | VERIFIED (S4, real code) |
| CI-09 | Typical week usable to 35 days; provider guidance 2-4 weeks; no refresh path | FORECAST, the main Stage 1 signal, decays and then disappears. The closed-hour skip that avoids paid live calls also stops | STATICALLY VERIFIED / DOCUMENTED |
| – | Seasonality: a typical week built from recent weeks does not describe a season it has not seen (`OFFICIAL_CAPABILITIES.md` section 6) | Monsoon changes at Lonavala, Matheran and Mahabaleshwar, and festival peaks, are not in a pre-season forecast | HYPOTHESIS |
| – | A presence record can count for 45 min after a user left | First-party direction lags reality by up to 45 min | STATICALLY VERIFIED |

## 3. Proposed freshness states

Every value moves through the same states. Thresholds come from the provider's guidance or from existing
configuration, not from new numbers.

| State | Meaning | Display | Allowed claims |
|---|---|---|---|
| FRESH | Within `valid_until` | Normal, with "as of" | Full claim for its kind (`CONFIDENCE_MODEL.md` section 3) |
| AGING (FORECAST only) | Older than the provider's 4-week guidance, within ROVA's 35 days | "Usual pattern, updated N days ago" | Usual pattern only; no "vs usual" cue |
| EXPIRED | Past `valid_until`, still stored | "Last live reading at HH:MM" or "Forecast out of date" | **No current claim**; never used for ranking or quieter claims |
| PURGED | Deleted by retention | Same as UNAVAILABLE | None |

EXPIRED needs the server to keep and expose `last_valid_at` for at least the retention it already has (live: 1 day).
That is a contract addition and a product wording decision. It is not done here.

## 4. Refresh policy points (credits are Agent H's)

| Data | Freshness need | Suggested trigger |
|---|---|---|
| Typical week | Within the provider's 2-4 weeks for every launch venue that is mapped | Scheduled background refresh (fixes BT-002); priority by venue demand |
| Live | Only for the current hour, only when a user asks, and only where live has been seen | Existing on-demand path plus the existing no-live cooldown |
| First-party | Not displayed; no refresh question | – |
