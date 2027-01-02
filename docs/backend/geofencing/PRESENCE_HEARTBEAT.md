# Presence heartbeat lifecycle

> **Status: implemented (contract 0.9.0 §5, §6, §10, §11; backend `d6d269d`, Android `00fc40b`, `da820b9`).**
> Server behaviour is measured in the sandbox (§9). Device-side timing is not measured. The physical-device checklist
> is not performed (B-35), so the delay distribution of the 30-minute job is unknown.

The heartbeat keeps one account's venue presence current while the device stays inside an eligible venue. It is
device-initiated. The server never polls devices, never pushes requests for location, and never sends a message to
trigger a check.

## 1. Parameters

All values are configuration keys (`ROVA_PRESENCE_*`, contract §9).

| Parameter | Value | Meaning |
|---|---:|---|
| Minimum dwell | 240 s | Two inside fixes for the same venue at least this far apart confirm presence (range 180-300 s) |
| Heartbeat interval | 1,800 s | Next check after each local inside check. Best effort |
| Fresh window | 1,800 s | A record younger than this counts as `fresh` |
| Grace | 900 s | Expiry = fresh + grace |
| Expiry | 2,700 s (45 min) | Counted until `expires_at = confirmed_at + 2700` |
| Queue expiry | 1,800 s | Server stale limit for a late event |
| Bucket | 300 s | `observation_window` is a multiple of this and is floored from the confirmation time |
| Maximum future skew | 120 s | Windows further ahead are refused (422) |
| Minimum interval | 600 s | Two submissions for one venue closer than this are `too_soon` |
| Maximum accuracy | 50 m | Fixes above this are not confirmations |
| Rate limit | 30 per hour per account | `POST /crowds/presence` |

## 2. Device states

| State | Meaning | Presence contribution |
|---|---|---|
| OUTSIDE | No reliable inside fix | None |
| CANDIDATE | A venue was entered and an inside fix was reliable | None yet. Dwell check scheduled |
| CONFIRMED_INSIDE | Two inside fixes at least 240 s apart | One `confirmed_presence` sent or queued |
| ACTIVE_PRESENCE | The venue is active and heartbeats are scheduled | `presence_heartbeat` after each inside check |
| OUTSIDE_OR_UNCERTAIN | Exit, uncertain check, permission change, or superseded | None. Heartbeat cancelled. Nothing uploaded |

Transitions that matter most:

* OUTSIDE → CANDIDATE on an ENTER callback with a reliable inside fix. The callback alone sends nothing.
* CANDIDATE → OUTSIDE on an outside or uncertain fix, an EXIT, or when no second fix arrives within 30 minutes.
* ACTIVE_PRESENCE → OUTSIDE_OR_UNCERTAIN on an outside or uncertain check, an EXIT, a `superseded` response, a
  permission or consent change, or a venue that is no longer eligible. No exit is uploaded. The server record expires.

## 3. Server outcome for each event

Contract §5 order of checks in one transaction. The per-account lock is taken first.

| Order | Check | Result when it fails |
|---|---|---|
| 1 | Rate limit, contributor secret length, per-account lock, authorization, adult check | 429, 403 (`location_authorization_required`, `age_confirmation_required`) |
| 2 | Window is timezone-aware, a multiple of 300 s, at most 120 s ahead | 422 `observation_time_invalid` |
| 3 | Venue exists and is eligible; boundary version matches | 404, 422 `venue_not_eligible`, 409 `boundary_version_mismatch` |
| 4 | `consent_generation` (omitted = 1) is not the current one; or `confirmed_at = min(now, window)` is older than 2,100 s | 200 `stale` (nothing stored) |
| 5 | Event hash already stored | 200 `duplicate` |
| 6 | Event hash stored | (continue) |
| 7 | Account's current record is at another venue with the same or a later `observation_window` (arrival order does not decide; in the same window the accepted record stays) | 200 `superseded` |
| 8 | Same venue, less than 600 s since its confirmation | 200 `too_soon` |
| 9 | Upsert the account's single record | 200 `accepted` |

Both event types create or update the same record. A heartbeat delayed beyond expiry is therefore accepted.
A failed request (4xx or 5xx) rolls back and does not consume the event id, so a retry is possible.

Responses carry `status`, `expires_at` (current record for this venue, else null), `next_heartbeat_seconds` (1800),
and `server_time`. Duplicates and retries are successful responses, not errors.

## 4. Device handling of each response

| Response | Device action |
|---|---|
| 200 `accepted`, `duplicate`, `too_soon` | Remove from queue. Stay ACTIVE_PRESENCE |
| 200 `stale` | Remove from queue. The next heartbeat decides |
| 200 `superseded` | Remove from queue. OUTSIDE_OR_UNCERTAIN. Heartbeat cancelled, because another device holds the account's presence |
| 409 `boundary_version_mismatch` | Drop event, refetch the cell within budget, re-check at the next check |
| 404, 422 `venue_not_eligible` | Drop event and remove the venue |
| 422 `observation_time_invalid` | Drop event and discard the stored clock offset. Keep the venue |
| 422 `validation_failed` | Drop event. Record a local diagnostic with no coordinates |
| 401 | Refresh the session. Keep the item until expiry |
| 403 | Purge the queue and stop monitoring |
| 429, 5xx, offline | Keep until expiry. Honour `Retry-After` |

State changes apply only when the event's venue is the active or candidate venue. Otherwise the event is removed from
the queue and nothing else changes.

## 5. Scheduling

* The next heartbeat is scheduled after every local inside check, whether the event was sent or queued. It is not
  rescheduled after `superseded`, an outside check or an uncertain check.
* One heartbeat check per active venue. A stale or uncertain check retries once after 2 minutes, then stops.
* Heartbeats are one-time unique WorkManager jobs. They are not periodic work and not exact alarms.
* After a process restart, the state resumes from DataStore. States older than the expiry are dropped.

## 6. Expiry and counting

* Reads filter on `expires_at > now()`. There are no per-user timers on the server. The hourly `crowd_purge` deletes
  expired rows and events older than 48 hours.
* Heartbeat events are never counted as visitors. Distinct contributors are counted from current records.
* A missed heartbeat does not prove that the user left. The count drops only when the record expires, which happens at
  most 45 minutes after the last accepted confirmation (5 minutes earlier at most, because `confirmed_at` is floored to
  the window).
* Counts below 10 distinct contributors return `insufficient_data`. Public display is off by default.

## 7. Test coverage

The timed cases in `backend/tests/fixtures/geofencing/presence_heartbeat.json` (21 timelines) cover every item of
SPEC_V2 §24 "Heartbeat tests". They are replayed against the contract rules by `check_fixtures.py` and used by the
backend and Android tests. See [TEST_AND_MEASUREMENT.md](TEST_AND_MEASUREMENT.md).

## 8. Background limits

The 30-minute interval is a target. Doze, App Standby, battery optimisation, OEM restrictions and user settings can
delay a job for hours, or stop it. Background fixes may also fail the 60-second age rule. A delayed heartbeat is
accepted if it is still within the record's rules. A missing heartbeat only means that presence cannot currently be
confirmed. It is not a confirmed exit.

## 9. Measured server behaviour (sandbox, not production hardware)

Source: `measurements.md` in the run folder (not committed), head `30a380b`, restored catalogue, 1 API worker,
no Redis. Users are synthetic, each with a real session and consent. Labels: measured.

| Behaviour | Result |
|---|---|
| 600 replayed events | 600 `duplicate`, no rows added |
| 100 heartbeats sent too soon | 100 `too_soon` |
| 100 events with a window 1 h old | 100 `stale`, nothing stored |
| 100,000 expired records | Not counted (`below_threshold`). The hourly purge removed them in 79 ms |
| Paced submissions at 10 requests per second, 600 requests | P50 16.3 ms, P95 18.7 ms, P99 19.5 ms |
| Closed loop, 20 in flight, 100,000 users | About 200 requests per second on one worker. Latency is queueing latency |

The 21 heartbeat timelines in `presence_heartbeat.json` replay against PostGIS and against the Kotlin engine with the
same results. Five users who keep heartbeating stay five rows, and two devices on one account leave one row.
Device-side results (delay between scheduled and actual job, server result per run) are not measured.
