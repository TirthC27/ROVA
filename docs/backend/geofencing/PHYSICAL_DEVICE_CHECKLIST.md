# Physical-device execution plan for venue presence (SPEC_V2 §25, directive 2026-12-26 §9)

> **Status: NOT PERFORMED (B-35).** No physical device has run any scenario below. No result exists yet. Nothing in
> the Sprint 3 documents claims device behaviour until a run records it here and in `DEVELOPMENT_STATUS.md`.
> Emulator and host tests do not show real GPS accuracy, background delivery, Doze behaviour, OEM killing or battery use.

This is the plan Kiro Local (or the owner) follows on a real Android phone. Each scenario lists setup, steps, the
expected result and the evidence to keep. A scenario passes only when every expected result holds. Keep failures; do not
change a criterion to fit a result.

## 0. Before the first run

### 0.1 Build and environment

| Item | Requirement |
|---|---|
| Build | An APK from the Sprint 3 Android branch, with the commit recorded. Scenario S11 needs the build that contains the durable pending-withdrawal change (directive §2). Do not run S11 on an older build |
| Variant | `staging` or `debug` build pointed at a developer-run API. `live` is not tested on a device without owner authorization. Use the demo flavour only for UI checks, because the demo backend is an in-app interceptor and cannot exercise server rules (ADR-A400) |
| Backend | One developer-run API on the local network with the restored development catalogue (`ROVA-DEV-DATA`, verified backup, `DATABASE_RESTORE.md`). No production host, no BestTime calls (`ROVA_BESTTIME_*` disabled). Owner authorization is required for any other backend |
| Presence settings | `ROVA_PRESENCE_ASSOCIATED_ENABLED=false` (associated boundaries off). Public display off. Note: `ROVA_PRESENCE_MAX_MONITOR_RADIUS_M` (server default 2,500) is not the device region radius, which is 5,000 m in `PresenceModels.kt`. Record both values in the run log and confirm what the server setting controls before S07 |
| Accounts | Two test accounts (A and B) on the developer API, both with location `granted` and `age_18_or_over` set through the real endpoint, so `adult_confirmed` is true for both |
| Device | One physical phone. Record model, Android version, OEM build, security patch, and whether an OEM battery manager is present. Test at least the lowest supported Android version (the `minSdk` in the Gradle configuration) and one current version. Run at least two devices before release (one stock-like, one with an aggressive OEM battery manager) |
| Clock | Automatic time zone and network time on. Record any manual clock change |
| Mock location | Off. Use real walking, real driving and real trains. A mock-location fix is not a valid test and the app rejects it |

### 0.2 Venues and routes

| Role | Selection | Source |
|---|---|---|
| V1, V2 | Two mapped, eligible venues (a beach or park with a polygon) within one 0.1-degree cell, at least 500 m apart | `GET /api/v1/destinations` and `GET /api/v1/destinations/{id}/boundary` on the developer API |
| V3 | One point-only venue (no polygon) | Same source, check `boundary` is absent |
| V4 | One venue whose category is disabled, or an associated boundary, which must not produce contributions | Same source |
| R1 | A walking route through V1 that can be repeated (for example a loop) | Chosen by the operator; real public places only |
| R2 | An intercity route, for example Mumbai to Goa by road or train | Chosen by the operator; keep it lawful and safe |

Only the selected venue IDs go into the run log. Never write coordinates into notes, logs or screenshots.

### 0.3 Evidence rules (apply to every scenario)

* Record counts, timings, state names, server status codes, the build commit and the date. Do not record coordinates,
  accuracy in metres for a named place, or any map screenshot that shows a route.
* Capture `adb logcat` only with the ROVA presence tags. Before keeping a log, run a check: count decimal numbers with at
  least four fraction digits in the file. The expected count is 0. A non-zero count is a failure of the privacy rule.
* Keep raw evidence in a private folder outside git (for example `.kiro/tasks/sprint3-geofencing/device-runs/`). Put
  only the summary table into `DEVELOPMENT_STATUS.md`.
* Commands below use `<pkg>` for the application ID from `android/app/build.gradle.kts`: `com.rova.app`, with suffix
  `.demo`, `.debug` or `.staging` depending on the variant.

### 0.4 Order of execution

1. Quick checks: S04 (force-stop), S10 (permission revocation) and S13 (duplicates). These need short runs and show whether
   the setup works.
2. Core flow: S01, S02, S03 and S07 at V1 and V2, then S07 at V3 and V4.
3. Settings and system: S05 (reboot), S06 (battery saver) and S12 (account switch and deletion).
4. Network and withdrawal: S09, then S11 (offline withdrawal). Run S11 last among the network tests, after S09 passes.
5. Travel: S08 (intercity), which takes a whole day.
6. Battery: S14 (72 hours of measured runs, three configurations of 24 hours each). Start it after the functional scenarios
   pass, because a failed functional test changes the battery result.

### 0.5 Stop rules

Stop the run and record the failure if any of these happens:

* A crash, ANR, or a ROVA process that restarts without a user action.
* A server accepts a submission from an account after its withdrawal or deletion (any of S10, S11, S12).
* Any log line or stored value contains coordinates (see 0.3).
* A repeated retry loop with no backoff (more than one request per minute to the same endpoint with no change of state).
* A request is sent while the device is offline with no retry plan.

## S01. Screen-off detection

* **Setup.** Account A signed in, location granted, adult confirmed, fine and background permission granted. Stand at V1
  (or 100 m from its edge) with the app opened once so the cell is cached. Note the time.
* **Steps.**
  1. Lock the screen. Wait 30 minutes at V1 without touching the phone. Then walk into V1 and out again, with the
     screen off, if the route allows.
  2. Count the native geofence callbacks for V1 in the captured log (tags only). Count the bounded checks that follow.
* **Expected.** Each callback starts one bounded check (fix age at most 60 s, accuracy at most 50 m for confirmation). No
  foreground service notification appears. The state moves OUTSIDE → CANDIDATE on entry, and CONFIRMED_INSIDE only after a
  second inside fix at least 240 s later.
* **Evidence.** Callback count, check count, state transitions with timestamps, and the notification shade screenshot
  (no map). Note: the screen-off result is meaningless if the ROVA process was killed; record `dumpsys activity processes`
  for the package at the end of the wait.

## S02. Application in the background

* **Setup.** S01 setup. The app is open, then the home button is pressed, so ROVA is in the background, not in recents
  for the first 60 minutes.
* **Steps.**
  1. Wait 60 minutes in the background at V1. Do not open the app.
  2. Check `adb shell dumpsys jobscheduler` for the package: the heartbeat and region jobs, their pending state and last run.
  3. Check that the native geofence registrations exist (the device log records registration counts, not coordinates).
* **Expected.** Registrations persist for the full hour. Jobs run, or they are reported as delayed with a reason. No
  foreground service is shown. Heartbeats occur about every 30 minutes; a delay is recorded, not a failure, because
  the 30-minute interval is best effort (ADR-B032, `PRESENCE_HEARTBEAT.md` §8).
* **Evidence.** Registration count at minute 0, 30 and 60; job timestamps; any delay with the reason reported by the
  system. No coordinates.

## S03. Application removed from recent apps

* **Setup.** S01 setup. Presence is confirmed at V1 (CONFIRMED_INSIDE and ACTIVE_PRESENCE seen in the log).
* **Steps.**
  1. Swipe ROVA out of recent apps. Do not force stop.
  2. Wait 60 minutes at V1 without opening ROVA.
  3. Check the server record for account A at the developer API: one current row for V1 while the device stays inside,
     and the row expires within 45 minutes after the last accepted confirmation after the device leaves.
* **Expected.** Geofence callbacks and jobs still run, as in S02, or the delay is recorded. The server record refreshes
  while inside, and expires after leaving. The account has at most one current venue.
* **Evidence.** Server response summary (status values and `expires_at` values, no coordinates) for each heartbeat, and
  the device log summary for the same period.

## S04. Force-stop limitations

* **Setup.** S01 setup. Presence confirmed at V1.
* **Steps.**
  1. Run `adb shell am force-stop <pkg>`.
  2. Walk out of V1 and back in, or wait 60 minutes at V1, with ROVA not opened.
  3. Open ROVA once and check the state. Record the time of the first callback after the open.
* **Expected.** The app does not run until it is opened again. This is platform behaviour (`ANDROID.md` §5 and §7). The app
  does not claim it works while force-stopped, and no registrations are restored before the app opens, except what the
  boot receiver restores on a reboot (S05). Record what actually happened. This scenario documents a limit, so a result
  "no callbacks while force-stopped" is an expected pass.
* **Evidence.** Times of the force stop, the first callback after it, and the first app open. A statement of what the
  limit looked like on this device.

## S05. Device reboot

* **Setup.** S01 setup, registrations present.
* **Steps.**
  1. Run `adb reboot`. Unlock the device (the boot receiver runs after the first unlock on the platform).
  2. Without opening ROVA, check the registration count with the log, and check `dumpsys jobscheduler`.
  3. Walk into V2 (or wait 30 minutes near it) and check the callback.
* **Expected.** `PresenceBootReceiver` restores the registration on `BOOT_COMPLETED` and on `MY_PACKAGE_REPLACED` (`PresenceReceivers.kt`). Registrations match the persisted set. If a restore cannot happen (no network for cell data), coverage is reported as
  unavailable for the missing cells and no venue is guessed.
* **Evidence.** Boot time, restored registration count, first callback after boot, and the coverage state in the log.

## S06. Battery-saving modes

Run S01 and S07 (V1 entry, dwell, one heartbeat) under each mode. Record the mode for each run.

* **Setup.** Battery saver (`adb shell settings put global low_power 1`, reset with `0`) and, separately, the OEM
  battery optimisation setting for ROVA set to "restricted" or "optimise". Also run Doze with
  `adb shell dumpsys deviceidle force-idle` and end it with `adb shell dumpsys deviceidle unforce`. Set the App Standby bucket
  with `adb shell am set-standby-bucket <pkg> restricted` for one run.
* **Steps.** For each mode: S01 steps 1 and 2 (V1 entry), then one heartbeat check at V1 (wait 30 minutes or 40 minutes
  if the device is restricted). Record the job delay.
* **Expected.** Behaviour is either unchanged or reported as delayed. Nothing crashes. No retry loop runs: the stale or
  uncertain check retries at most once after 2 minutes (`PRESENCE_HEARTBEAT.md` §5).
* **Evidence.** Mode, delay per heartbeat, retry count, and any system message. A restricted bucket that stops jobs is a
  valid finding, so record it and do not fix the criterion.

## S07. Entry, dwell, heartbeat and exit

Repeat at V1 and V2. Then run the same steps at V3 (point-only) and V4 (ineligible).

* **Setup.** Account A, registrations present, the phone outside V1 for at least 5 minutes before the run.
* **Steps.**
  1. Walk into V1 and stay inside for 5 minutes. Note the ENTER callback time.
  2. Confirm presence: the first inside fix, then a second inside fix at least 240 s later.
  3. Stay inside for at least 2 hours. Note the scheduled and actual run time of every heartbeat job, and each server
     status (`accepted`, `too_soon`, `duplicate`, `stale`, `superseded`).
  4. Walk out. Record the EXIT callback time. Confirm that no location leaves the device and no exit is uploaded.
  5. Repeat step 1 to 4 at V3 and V4, staying the same time at each.
  6. GPS drift: stand next to a V1 edge and near a building outside the polygon for 10 minutes. Record fixes that were
     uncertain (not CONFIRMED). A fix outside the polygon never confirms, even inside the native circle.
  7. Delayed callbacks: over at least 10 transitions, record the delay between the physical entry and the ENTER callback.
* **Expected.**
  * V1 and V2: one `confirmed_presence` after dwell, then heartbeats. The server row count for account A is 1 at every
    check. Heartbeat results are one of the valid server statuses, and each delay is recorded.
  * V3 and V4: no contribution and no submission. The server row count for account A stays 0 for those venues.
  * EXIT: no upload. The record expires within 45 minutes after the last confirmation.
  * Drift: uncertain fixes lead to no confirmation.
  * Delayed callbacks: presence is confirmed only from fixes taken after the callback. The time before a late callback is not counted.
* **Evidence.** Times of callbacks, the state transitions, the heartbeat table (scheduled, actual, server status), delay
  distribution (P50, P95, maximum) for the 2-hour run, drift counts, and the server row count per check. No coordinates.

## S08. Intercity movement without opening ROVA

* **Setup.** Account A, presence and registrations present. Start at a location in the Mumbai region (choose a cell with
  cached venues). The app is not opened after the setup. Phone on a stable charger or battery at least 60 percent.
* **Steps.**
  1. Travel the route R2 by road or train, with the screen off most of the time, without opening ROVA.
  2. Record region EXIT callbacks, cell requests (count and status), the registration count after each region switch, and the
     time the new venues were registered.
  3. Check the daily request count against the cap (100 per day, with 304 responses included).
  4. Arrive in the Goa region. Confirm a venue there (V-Goa, chosen before the trip) produces ENTER and dwell as in S07.
* **Expected.** Registrations switch to the new region without opening the app (`ANDROID.md` §8). Requests stay within
  the 15-minute cooldown and the daily cap. Total registrations stay at or below 81 (80 venues and 1 region). Where a
  download cannot happen (no network), coverage is reported unavailable. The old region's venues are removed by request ID.
* **Evidence.** Cell request count and statuses, registration counts per switch, daily request count, and the outcome for
  V-Goa. The route itself is not recorded in the evidence. Record only the start and end regions by name.

## S09. Offline operation and delayed synchronization

* **Setup.** S07 setup at V1 with presence confirmed. Account A.
* **Steps.**
  1. Turn on airplane mode for 10 minutes while inside V1. Heartbeats are queued (at most five items, one per venue).
  2. Restore the network. Watch the queue drain.
  3. Repeat with an outage longer than 45 minutes while inside V1 (the server window is 45 minutes after confirmation).
  4. Repeat once with a throttled connection (2G-like profile) for one heartbeat.
* **Expected.** Queued events upload after the restore if they are still within their window (queue expiry 1,800 s). Expired
  events are dropped on the device and not counted. No duplicate is counted after the restore (duplicate status or single row).
  Upload retries use the network constraint and exponential backoff from 30 s, with no loop.
* **Evidence.** Queue length over time, the upload attempts with their status and backoff, the drop count for expired
  events, and the server row count. No coordinates.

## S10. Permission revocation

* **Setup.** S07 setup. Account A with monitoring running.
* **Steps.**
  1. Revoke background location in system settings (or `adb shell pm revoke <pkg> android.permission.ACCESS_BACKGROUND_LOCATION`).
     Reopen the app or wait for the next job.
  2. Check that registrations are removed and no new submission is sent.
  3. Grant the permission again. Do not change the in-app authorization.
  4. Separately, withdraw consent in the app with the phone online. Check that the server returns success, the account's
     presence row is removed at once, and any later submission returns 403 (`location_authorization_required`).
* **Expected.**
  * OS revocation stops monitoring at the next start, resume or job, without a crash. The server is not notified in that case,
    and the server record expires within 45 minutes (`PRIVACY.md` §4).
  * In-app withdrawal while online removes all registrations, cancels work and purges the queue. The server returns 403 for any
    later submission.
* **Evidence.** The revocation time, the time monitoring stopped, the server status for each later submission, and the row count
  after withdrawal (should be 0).

## S11. Offline consent withdrawal and later synchronization

This scenario needs a build with the durable pending-withdrawal change (directive §2, commit `4b47bdc` or later). It
checks the implemented behaviour below on a device. Verify each point against the build commit and record it. Do not mark a point passed from the code alone.

Expected behaviour (directive §2):

* Local withdrawal is immediate: monitoring, heartbeats and pending presence uploads stop on the phone at once.
* The withdrawal is persisted across app restarts and retried by WorkManager when the network returns, with bounded
  exponential backoff.
* Monitoring does not resume while the withdrawal is pending.
* The server processes the withdrawal idempotently. It deletes the account's presence row and event hashes when it processes
  the request, not when the phone goes offline.
* Until the server confirms, the privacy screen says contribution is off on this device and ROVA's servers are not
  updated yet. It does not say the data is deleted from the server.

* **Setup.** Account A at V1 with presence confirmed and one row on the server.
* **Steps.**
  1. Turn on airplane mode. Withdraw consent in the app.
  2. Check the device at once: registrations removed, heartbeats cancelled, queue cleared or marked pending, and the screen
     text (record it).
  3. Stay at V1 for 40 minutes offline. Confirm no monitoring resumed (no callbacks, no jobs, no registrations), and no
     presence submission was sent.
  4. Put ROVA in the background, then kill its process with `adb shell am kill <pkg>` (this does not force stop). Reopen the app while offline. Confirm the pending withdrawal is still
     pending (monitoring still off).
  5. Turn off airplane mode. Wait up to 15 minutes. Check the server: the account's presence row for V1 is gone, and the
     event hashes for the account are gone. Check the server response of the withdrawal request.
  6. Repeat step 5 once more with a second withdrawal request (retry). Confirm the server accepts it and changes nothing
     (idempotent).
  7. Sign in again with the same account after the withdrawal is processed. Grant again only through the normal flow.
     Confirm no earlier record reappears.
* **Expected.**
  * Step 2: monitoring and heartbeats stop immediately, the pending state is shown, and no text claims server deletion.
  * Step 3: no monitoring and no submission while pending.
  * Step 4: pending state survives the restart.
  * Step 5: the server row and event hashes are removed when the request is processed. The number of attributable rows for
    account A is 0.
  * Step 6: the second request is accepted and changes nothing.
  * Step 7: no record from before the withdrawal reappears, and the account can grant again only through the normal flow.
* **Evidence.** Screen text at step 2 and step 5 (no coordinates), the server response statuses for each request, the row
  counts before and after, the timestamps of the network restore and the server processing, and the build commit.

## S12. Account switching and deletion

* **Setup.** Accounts A and B on the same phone. Account A with presence confirmed at V1 and one server row.
* **Steps.**
  1. With A's withdrawal still pending (repeat the S11 start, offline), sign out, then sign in as B. Check that the pending
     withdrawal is not sent under B's session, that B's own presence (if any) is unaffected, and that monitoring for B
     follows B's own authorization.
  2. Sign back in as A once the network is available. Check that the withdrawal is applied to A and only to A.
  3. Delete account B through the app. Check the server: B's presence and event hashes are gone, and the account cannot submit
     (401 or 403). Account A's rows are unchanged.
  4. Delete account A after a fresh presence confirmation at V1. Check that the presence purge runs before the account is deleted
     (the same account lock is used, `PRIVACY.md` §4) and that no row remains for A.
* **Expected.** A pending withdrawal is never applied to a different account. Deletion removes all presence rows and event
  hashes for that account and nothing else. The device clears its queue and registrations on sign-out and on deletion.
* **Evidence.** Session states, server responses, row counts per account before and after each step, and the sign-out time.

## S13. Duplicate prevention

* **Setup.** Account A at V1 with presence confirmed and one server row.
* **Steps.**
  1. Let the app resend the same event after a timeout: enable the network with a delayed response (for example a throttled
     connection with a short client timeout) so the request is retried with the same event ID.
  2. Send the same heartbeat twice within 600 seconds (the device may do this when a retry is queued).
  3. Check the server responses and the account's row count.
* **Expected.** The repeated event returns `duplicate` or `too_soon`, the account has one row for V1, and no visitor is
  counted twice (heartbeats never add a visitor, `PRESENCE_HEARTBEAT.md` §6).
* **Evidence.** The response statuses for each send, the row count, and the event IDs as a hash only (no raw values).

## S14. Battery consumption over an extended test

* **Setup.** One device, fully charged, the same configuration (Wi-Fi or mobile data, brightness, no other heavy apps). Reset
  battery statistics before each run with `adb shell dumpsys batterystats --reset`. Three runs of 24 hours each:
  * Configuration 1: ROVA installed, no monitoring (permission not granted, or the user has withdrawn).
  * Configuration 2: region monitoring only (foreground not used, background permission granted, no venue presence).
  * Configuration 3: region monitoring with venues (presence active, operator inside V1 for 2 hours, the rest at home).
* **Steps.**
  1. Run each configuration for 24 hours with the phone otherwise unused. Record the battery percentage at the start and at
     the end, and the battery usage view for ROVA (Settings > Battery).
  2. At the end of each run, save `adb shell dumpsys batterystats <pkg>` output to the private evidence folder. Read the
     summary for wakelocks and jobs only.
  3. Keep the server statistics (count of submissions, heartbeats, requests) for the same 24 hours.
* **Expected.** The three consumption figures are recorded per configuration. No threshold exists in the spec yet. The
  owner sets the acceptance threshold before the result is judged. Until then, the scenario records measured values only.
  No battery claim is made from emulator or host tests.
* **Evidence.** Start and end battery percentages, the ROVA battery usage share, wakelock and job counts from the
  batterystats summary, device model, OS build, and the server counts. Each run is a separate row.

## After a run

* Record each scenario in the run log with: device, Android version, OEM build, build commit, date, result (pass, fail, or
  limitation observed), and the evidence file location.
* Put a summary row for each scenario in `DEVELOPMENT_STATUS.md` (Not performed becomes a dated result). Failures stay in
  the summary.
* Open a new blocker or a bug for every failure. Do not change the criteria in this file to make a result pass.

## Not claimed by Sprint 3

Sprint 3 makes no claim that:

* background monitoring works when the app is force-stopped, when permissions are missing, or when Android prevents execution;
* the 30-minute heartbeat runs exactly every 30 minutes;
* GPS accuracy meets any value outside the device runs above;
* the server verifies physical location (the server receives a client claim);
* the server has deleted any data while a withdrawal is pending on an offline phone.

## Device checks not covered by a scenario above

| Item | Where it is covered |
|---|---|
| App not open | S02, S03, S08 |
| Poor connectivity | S09 (throttled profile) |
| Consent withdrawal and account deletion | S10, S11, S12 |
| Duplicate and delayed events | S13 |
| Expired presence records | S07 (EXIT, expiry check), S09 (outage longer than 45 minutes) |
| Automatic registration after intercity travel | S08 |

## Visual verification (Kiro Local, Sprint 4, not performed)

No emulator or physical device has shown the Sprint 4 crowd states. Fixed-height cards may clip longer labels (BLOCKERS
S4-B1). Every item below is open. Mark an item only after a recorded run on a device or emulator.

- [ ] Beach theme: Quiet Nearby, Crowd Insights and destination cards show crowd states without clipping or overlap, in light and dark appearance.
- [ ] Mountain theme: the same screens match the approved Beach layout, with no layout drift, in light and dark appearance.
- [ ] Unknown, typical and live crowd labels stay legible in both themes at the largest font scale.
