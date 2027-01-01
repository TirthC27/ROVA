# Presence detection audit

Agent D, 2026-12-31. Code reading (STATICALLY VERIFIED) unless marked. Never run on a device (B-35).

Prefixes: `AP/` = `android/core/data/src/main/kotlin/com/rova/core/data/presence/`; `BE/` = `backend/app/`.

## 1. State machine

`OUTSIDE → CANDIDATE → CONFIRMED_INSIDE → ACTIVE_PRESENCE → OUTSIDE_OR_UNCERTAIN` (`AP/PresenceModels.kt`). One per device. Candidate starts from a geofence ENTER, a bounded recheck or an app open with a fix inside. Dwell confirms after 240 s. Heartbeats every 1,800 s. Server record lasts 1,800 s fresh + 900 s grace.

## 2. Can ROVA determine the six things?

| Question | Answer | Basis and limit |
|---|---|---|
| 1. User is near a destination | Yes | Radius query from the point, or geofence circle |
| 2. User has entered | Partly | Polygon check on the phone; only where a polygon survives the accuracy rule; opt-in users only |
| 3. Briefly passing through | Partly | Speed filter and 240 s two-sample dwell. No path between the samples |
| 4. Likely visiting | Partly | Same evidence; "likely", never proof. The server cannot verify the claim |
| 5. Has left | Locally, late, or never | Exit circle or a failing heartbeat. The server is not told |
| 6. Previous observation expired | Yes | `expires_at`, filtered on read and purged hourly (`BE/domains/crowds/presence.py:105,139-157`) |

A departed user can count for up to 45 minutes.

## 3. Failure modes

| Risk | Handling | Residual |
|---|---|---|
| Duplicate device observations | Event-id hash, one row per account, 600 s minimum interval (`presence.py:88-101`) | One person with several accounts counts several times |
| Multiple devices, one account | Counts once; newer venue wins | |
| Stale records | Server drops events older than 35 minutes; rows expire | Up to 45 minutes of carry-over |
| Entry and exit uncertainty | Uncertain retried once, then dropped | Under-counting |
| Wrong venue | Smallest polygon; ambiguity skipped | Containers absorb unmapped or point-only places (mall restaurant, caves inside sites) |
| Overlapping geofences | 1.5 area ratio | 11 ambiguous pairs in MH |
| GPS drift | Accuracy at most 50 m, edge distance rule | 68 % confidence radius, so some drift still passes |
| Network loss | Queue of 5 events, dropped 35 minutes after the window (`AP/PresenceEngine.kt:632-656`) | Long outages lose the visit; correct choice for freshness |
| Cold start of boundary data | Cells cached up to 30 days, 100 requests per day | First visit in a new area with no network is missed |
| Dense area | Nearest 80 venues monitored; 176 eligible within 5 km of Church Street, 117 of Bandra (ESTIMATED) | The rest wait for a region exit (circle 2 to 5 km) |
| Spoofing | Mock fixes rejected on the client; 30 events per hour per account | A modified client can claim anything. With k = 10, ten controlled accounts could publish a band if display were enabled |
| Consent regrant | On `main`, an event queued before withdrawal can be accepted after a new grant; fixed on PR #11 by consent generation | LOC-012 |

## 4. Operating system restrictions (DOCUMENTED; effect on ROVA not measured)

- Doze stops JobScheduler, and therefore WorkManager, until a maintenance window ([Doze](https://developer.android.com/training/monitoring-device-state/doze-standby)). Dwell, recheck and heartbeat are all WorkManager jobs (`AP/PresenceAndroid.kt:135-159`). A stationary phone in a pocket is the normal state of a visitor. HYPOTHESIS: candidates will often pass the 30-minute timeout (`PresenceEngine.kt:315`) and records will lapse between heartbeats. Only a device run can size this.
- Background apps get location only a few times an hour; geofence events arrive every couple of minutes ([background limits](https://developer.android.com/about/versions/oreo/background-location-limits)). The repository's own note says background fixes often fail the 60 s age rule (`docs/backend/geofencing/ANDROID.md:76-78`).
- Geofence latency is usually under 2 minutes, 2 to 3 in background, up to 6 when stationary; triggering mostly uses network location; 100 geofences per app ([geofencing guide](https://developer.android.com/develop/sensors-and-location/location/geofencing)). ROVA uses at most 90 venues plus one region. Time to first confirmation is therefore about 6 to 10 minutes before any Doze delay (ESTIMATED: latency + 240 s).
- Reboot drops geofences; the boot receiver re-registers. Force stop ends monitoring until the app is opened. Vendor battery managers are untested.
- Revoking background location in Settings stops monitoring at the next run; the server is not told (`docs/backend/geofencing/PRIVACY.md` section 4).

## 5. Can presence produce a useful crowd signal at launch?

Not in the current configuration (LOC-001). Even if display were enabled, a venue needs 10 distinct unexpired contributors. Required concurrent ROVA users at one venue = `10 / (opt-in share × detection yield)`. With **assumed, illustrative** values of 10 % opt-in and 50 % yield, that is 200 ROVA users at the same venue within 45 minutes (SIMULATED; neither rate is known). Plan the launch so that no screen depends on first-party presence. Keep collecting it only if the store-policy cost (see `BATTERY_AND_PRIVACY_AUDIT.md`) is justified by a near-term use.

Even with scale, a count of opted-in adult users is a participation band, not venue occupancy. The contract already words it that way; keep that wording.

## 6. Options

| Option | User-visible effect | Cost and risk |
|---|---|---|
| 1. Ship discovery first, leave venue detection off (no disclosure version set) | No "Venue visit detection" row | Lowest; the background permission should then also leave the release manifest, which is a code change |
| 2. Ship opt-in detection, display off (today's defaults) | Settings toggle with no visible benefit | Play background review likely to fail on user benefit |
| 3. Ship detection with a user-facing benefit | Depends on the benefit | New product work; needs device evidence |

Recommendation: option 1 for the initial launch, with option 3 revisited once device runs exist and a user base can reach the cohort. This changes release scope, so it is the product owner's decision.
