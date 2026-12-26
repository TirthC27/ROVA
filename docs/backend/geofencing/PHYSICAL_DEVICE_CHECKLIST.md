# Physical-device validation checklist (SPEC_V2 §25)

> **Status: NOT PERFORMED.** No physical Android device was used in Sprint 3. No result below has been recorded, so each entry reads "Not performed (B-35)".
> Emulator and host tests do not show real GPS accuracy, real background behaviour or real battery use.
> For Kiro Local to run on a device, use the build from the Sprint 3 Android branch. Record the device model, Android
> version, OEM build, battery saver setting, date and the build commit for each run.

## Setup for every run

| Item | Record |
|---|---|
| Device model and Android version, OEM build | Not performed (B-35) |
| App build (demo or live flavour) and commit | Not performed (B-35) |
| Permissions: fine, background, authorization granted, adult declaration | Not performed (B-35) |
| Battery saver, adaptive battery and Doze settings as tested | Not performed (B-35) |
| Test venue and route (use real public places and a route you are allowed to take) | Not performed (B-35) |
| Data kept: no raw coordinates in notes or screenshots. Record counts and timings only | Not performed (B-35) |

Live mode is not tested on a device without owner authorization (DEVELOPMENT_STATUS.md). Use the demo backend unless the owner authorizes otherwise.

## 1. Screen-off monitoring

* **Procedure.** Grant fine and background location. Put the screen off for 30 minutes near a registered venue
  (within the 5 km region). Count native geofence callbacks in the device log (no coordinates).
* **Pass.** Callbacks arrive while the screen is off, and each one leads to a bounded check. No foreground service is shown.
* **Status.** Not performed (B-35)

## 2. Background operation

* **Procedure.** Close the app from recents (not force stop). Wait 60 minutes. Check that registrations exist and the
  heartbeat job is queued (`WorkManager` inspector, no coordinates).
* **Pass.** Registrations persist. Background jobs run or are reported as delayed. Nothing requires a foreground service.
* **Status.** Not performed (B-35)

## 3. Real venue entry and exit

* **Procedure.** Walk into a mapped venue (a beach or park with a mapped boundary in the catalogue). Stay for 5 minutes,
  then leave. Repeat at a venue with a point-only or ineligible classification to confirm nothing is registered.
* **Pass.** Entry produces CANDIDATE and, after the second inside fix at least 240 s later, CONFIRMED_INSIDE and one
  `confirmed_presence`. Exit produces OUTSIDE with no upload. Point-only venues produce no contribution.
* **Record.** Time of each callback, fix age, accuracy band and state transitions. No coordinates.
* **Status.** Not performed (B-35)

## 4. Intercity regional switching

* **Procedure.** Travel by road or train from one monitored region to another (for example Mumbai to Goa) with the app
  closed where the platform allows. Record region EXIT callbacks, cell requests and registration counts.
* **Pass.** Registrations switch to the new region without opening the app. Requests stay within the cooldown and the daily cap
  (100 per day). Total registrations stay at or below 81. Where a download cannot happen, coverage is reported unavailable.
* **Status.** Not performed (B-35)

## 5. Battery saver

* **Procedure.** Enable battery saver. Repeat items 1 and 3.
* **Pass.** Behaviour is either unchanged or reported as delayed. Nothing crashes, and no retry loop runs.
* **Status.** Not performed (B-35)

## 6. GPS drift

* **Procedure.** Stand next to a boundary edge and near a hotel outside a polygon for 10 minutes. Record fixes that fail
  the edge-margin or accuracy rules.
* **Pass.** Drifting fixes produce `uncertain`, not CONFIRMED. A fix outside the polygon never confirms, even when it is
  inside the venue circle.
* **Status.** Not performed (B-35)

## 7. Delayed geofence events

* **Procedure.** Record the delay between the physical entry and the ENTER callback, and between the exit and the EXIT
  callback, over at least 10 transitions.
* **Pass.** Delays are recorded. Presence is confirmed only from fixes taken after the callback. A late callback does
  not count the time before it.
* **Status.** Not performed (B-35)

## 8. Delayed 30-minute heartbeat execution

* **Procedure.** Remain inside a confirmed venue for at least 2 hours. Record the scheduled and actual run time of every
  heartbeat job, and the server result of each submission.
* **Pass.** Each run either submits (`accepted`, `too_soon`, `duplicate` or `stale` are all valid server results) or
  reports why it did not. Delays are reported honestly. The record count stays at 1 for the account and venue.
* **Record.** Delay distribution (P50, P95, maximum). This replaces the assumed 30-minute figure.
* **Status.** Not performed (B-35)

## 9. Internet interruption

* **Procedure.** Switch to airplane mode during an active presence for 10 minutes, then restore network.
  Repeat with an outage longer than 45 minutes.
* **Pass.** The queued event is uploaded after the outage if it is still within its window. An expired event is dropped
  on the device and is not counted. No duplicate is counted after the restore.
* **Status.** Not performed (B-35)

## 10. Permission revocation

* **Procedure.** While monitoring, revoke background location in system settings. Then, separately, withdraw
  authorization in the app.
* **Pass.** OS revocation stops monitoring at the next start, resume or job, without a crash. In-app withdrawal removes all
  registrations and cancels work, and the server returns 403 for any later submission. The account's presence row is
  removed at once.
* **Status.** Not performed (B-35)

## 11. Battery consumption measurement

* **Procedure.** Measure battery use over 24 hours with ROVA monitoring in the three configurations: no monitoring,
  region only, and region with venues. Use the system battery usage view and state the method.
* **Pass.** Consumption is recorded per configuration. Results are reported as measured on the named device.
  No battery claim is made from emulator or host tests.
* **Status.** Not performed (B-35)

## Device-only items from the directive (§6)

| Item | Procedure | Status |
|---|---|---|
| Behaviour when the application is not open | Repeat items 1, 2 and 4 with the app never opened after the test starts | Not performed (B-35) |
| Poor connectivity | Items 9 and 4 on a throttled connection (2G-like) | Not performed (B-35) |
| Consent withdrawal and account deletion | Withdraw in the app; delete the account. Confirm no further submissions, no registrations, and that the server rows are gone | Not performed (B-35) |
| Duplicate and delayed events | Re-send an event after a timeout. Confirm `duplicate` and one record | Not performed (B-35) |
| Expired presence records | Leave the venue without an exit and check the count drops at expiry | Not performed (B-35) |
| Automatic registration after intercity travel | Item 4 | Not performed (B-35) |

## Not claimed

Sprint 3 makes no claim that:

* background monitoring works when the app is force-stopped, when permissions are missing, or when Android prevents
  execution;
* the 30-minute heartbeat runs exactly every 30 minutes;
* GPS accuracy meets any particular value, outside the device tests above;
* the server verifies physical location. The server receives a client claim.

## Record of results

Each item needs the device, the build, the date, the pass or fail result, and notes without coordinates. Results go into
DEVELOPMENT_STATUS.md, not into this checklist. Keep failures and do not edit the criteria to fit the results.
