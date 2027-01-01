# Crowd engine methodology (Quiet Nearby)

## What ROVA can and cannot claim

| Status | Source | Claim | Never claimed |
|---|---|---|---|
| `observed` | Authorized source with real counts (operator gate counts, etc.) | Level from count/capacity (or the source's level); `estimated_visitors` = the reported count | Counts for places the source does not cover |
| `estimated` | ROVA users with a current location authorization (legacy window pipeline) | **Relative busyness at this place compared with its own recent history**. Not published by default (Sprint 3, see below) | Visitor numbers, percentages of capacity, whole-venue attendance |
| `predicted` | Validated historical model (Plus) | Expected level per hour plus best time to visit | Predictions for places without enough validated history |
| `unavailable` | — | "We don't have reliable information right now" | **Quiet, empty or zero visitors** |

## Pipeline

1. **Authorization**: fixes are accepted only from users whose unified location authorization is `granted` under the current disclosure version (AUTHENTICATION.md). Contribution is automatic while location is authorized; revoking location stops it and deletes retained raw fixes. _(Superseded 2026-12-17: the separate optional `location_contribution` consent.)_
2. **Validation**: fixes older than 10 min, more than 1 min in the future, or with accuracy worse than 100 m are discarded.
3. **Minimisation**: each fix is matched to one publicly eligible destination, or to none when that is uncertain. A
   usable boundary must hold the whole accuracy circle (the smallest containing one wins; it is uncertain if the next is
   under 1.5 times its area); without a boundary match, exactly one geofence radius must hold it. Religious sites,
   memorials and places reviewed as `private_residence` or `not_visitor` take no crowd data. Sprint 3 disables
   this coordinate route by default (`LEGACY_COORDINATE_OBSERVATIONS_ENABLED=false`, 503 when off). Venue presence
   (section below) replaces it for the app. Unmatched
   fixes are discarded and never stored. What is stored is `(destination, 15-min window, HMAC(secret, user id, date))`.
   There are no coordinates and no user id. The hash changes every day, so contributors cannot be linked
   across days. The row is deleted after 48 h.
4. **De-duplication**: the unique key `(destination, window, hash)` counts each contributor once per window,
   at one destination per window (the latest fix wins).
   Rate limit: 60 fixes per user per hour.
5. **Aggregation** (every 5 min, last two completed windows): distinct contributors per destination and window.
   **Counts below k = 10 are suppressed** (stored as NULL, never published). Sprint 3 raised k from 5 to 10
   (`CROWD_MIN_COHORT`, one threshold for all ROVA community data).
6. **Level**: the percentile of the current count within the destination's publishable (≥ k) windows of the
   last 28 days. Suppressed windows are excluded (ADR-B019). At least 12 such windows are required. Thresholds: ≤ 40th percentile = low,
   ≤ 80th = moderate, otherwise high.
7. **Confidence**: high when count ≥ 4k and ≥ 200 baseline windows; medium when ≥ 2k and ≥ 48; otherwise low.
   Clients receive `sample_size_band` internally only. The public response has no counts.
8. **Publication**: `crowd_conditions` is valid for 60 min after the window ends (`valid_until`). After that the
   API reports `unavailable` with reason `stale`.

## Venue presence (Sprint 3)

Presence is a separate input from the window pipeline above. It is specified in contract 0.9.0 and documented in
[geofencing/PRESENCE_HEARTBEAT.md](geofencing/PRESENCE_HEARTBEAT.md).

* **Unit of count.** Distinct accounts with an unexpired current record at the venue. One account counts at one venue
  at a time. Heartbeats update that record and never add a visitor.
* **Expiry.** A record stops counting 45 minutes after its last accepted confirmation (fresh 30 min, grace 15 min).
  A missed heartbeat is not an exit. It only means that presence can no longer be confirmed.
* **Threshold.** Fewer than 10 distinct contributors returns `insufficient_data` (`below_threshold`). No count, identity
  or per-user time is returned.
* **Bands.** `contributor_band` is `10-24`, `25-99` or `100+`. `freshness` is `fresh` when at least 10 contributors were
  confirmed in the last 30 minutes, otherwise `recent`.
* **Display.** Off by default (`PRESENCE_PUBLIC_ENABLED=false`, response `display_disabled`).
* **Meaning.** Counts describe participating ROVA users only. They are not the total number of people at the place, not
  a footfall multiplier, and not a prediction. No venue is classified as quiet because it has no participating user.
* **Storage.** Presence never writes `crowd_aggregates` or `crowd_conditions`, so it does not change BestTime values or
  the heatmap.

## Sampling bias and calibration

* ROVA contributors are not a random sample. They skew toward smartphone users who installed ROVA and allowed location,
  and adoption varies by place and season. That is why the engine publishes only relative levels against the
  same place's own history, never absolute numbers.
* Growth in ROVA adoption inflates recent counts relative to older history, which biases levels upward over time.
  The 28-day baseline window limits this drift.
* **Calibration** to visitor estimates needs an authorized ground-truth source for the same venue. Until such
  a source exists, `estimated_visitors` stays null for contributor-based data, and the database enforces this
  (`CHECK estimated_visitors IS NULL OR status = 'observed'`).

## Predictions (Plus)

* Model `weekday_hour_mode_v1`: for each (weekday, local hour), the most frequent level over the last 12 weeks.
* Validation: a time-based hold-out of the last 14 days. A model is `ready` only if training covers at least
  6 weeks, the hold-out has at least 30 windows, accuracy is at least 0.6, and the model **beats a
  majority-class baseline**. Otherwise its status is `insufficient_data` or `failed_validation`, and the API
  returns `unavailable`.
* Tests cover both a strong-pattern series (accepted) and random noise (rejected).

## Quiet Nearby ranking

See `app/domains/crowds/quiet.py`. In short:

* `verified_quieter`: both places have a current authorized-source reading and the alternative's level is lower.
  Contributor, BestTime and demo levels are relative to each place, so they are not compared between places and give
  at most `verified_low`.
* `verified_low`: there is no origin evidence, but the alternative has current low evidence.
* `unverified`: the alternative has no current evidence. It is shown only as a nearby alternative, with reason
  `unverified_crowd` and no "less crowded" claim.
* Places known to be as busy or busier are excluded, and so are places with verified hours that are closed now.
* Score = 0.45 crowd + 0.25 proximity + 0.20 category similarity + 0.10 theme match. Every reason shown is backed
  by data.

## Coverage

No claim of national coverage is made. Conditions exist only where enough location-authorized contributors or an
authorized source report data.

## Demo simulation

In the demo environment, `app/demo/simulation.py` generates synthetic contributors: deterministic hourly
curves per category (beaches peak 16-18 h, forts late morning, temples early morning and evening, waterfalls
midday) with a weekend uplift and ±25 % noise. It writes 10 weeks of hourly aggregate history plus live
observations every 5 minutes. Everything downstream is the production engine. Published conditions carry
`basis: "simulated"`. About 30 % of eligible demo destinations have no simulated data, so the unavailable
states remain visible.
