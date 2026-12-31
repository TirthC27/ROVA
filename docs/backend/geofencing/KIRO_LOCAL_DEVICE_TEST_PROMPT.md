# Kiro Local physical-device test prompt (Sprint 3 venue presence)

Derived from `PHYSICAL_DEVICE_CHECKLIST.md`, which stays the authoritative plan. Copy the whole block below into
Kiro Local. The block holds no secrets, hosts, tokens or environment values. The owner gives the developer API address
and the test account credentials out of band.

Status: not performed (B-35). A pass on a device does not close any release gate listed at the end.

```text
You are Kiro Local. Run the Sprint 3 physical-device verification for venue presence on one Android phone. The plan is
docs/backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md in the ROVA repository. Read that file first and follow its setup,
steps, expected results, evidence rules and stop rules. If this prompt and that file disagree, stop and ask me.

Scope and limits
- Verification only. Do not change application code, contracts, migrations, pass criteria or the checklist.
- Use only the developer-run backend and a staging or debug build. Do not use the live flavour, a production host or
  any production configuration. Do not start a deployment.
- Do not call BestTime or any other paid or external provider. Do not use mock location. Use real walking, driving and
  trains. A mock fix is not a valid test.
- Never print, log, paste or commit a secret, token, password, auth header, API key or environment value. Refer to the
  developer API and the test accounts by name only ("account A", "account B").
- Do not record coordinates, accuracy in metres for a named place, route maps, or screenshots that show a route.
- Keep raw evidence in a private folder outside git, for example .kiro/tasks/sprint3-geofencing/device-runs/. Write only
  a summary table to docs/DEVELOPMENT_STATUS.md.

Before the first run (checklist section 0)
1. Record the APK source branch and commit. Scenario S11 needs commit 4b47bdc or later. Do not run S11 on an older build.
2. Confirm the developer backend is at migration head 0013. Confirm the associated-boundary presence setting is off and
   public display is off. Compare the server settings with the checklist. Do not record setting values in shared files.
3. Confirm that account A and account B both have location authorization granted and the adult declaration set through
   the real API endpoint, so adult_confirmed is true for both. Do not use any account for automatic background
   contribution tests unless its owner has confirmed it is an adult.
4. Record the device model, Android version, OEM build, security patch, and whether an OEM battery manager is present.
   Test the lowest supported Android version and one current version.
5. Keep automatic time zone and network time on. Record any manual clock change.
6. Choose venues from the developer API destination list and boundary endpoint:
   V1 and V2 are eligible venues with a polygon, at least 500 m apart, in one 0.1-degree cell.
   V3 is a point-only venue. V4 is an ineligible venue or one with an associated boundary.
   R1 is a walking loop through V1. R2 is an intercity route, lawful and safe. V-Goa is a Goa venue chosen before R2.
   Log only venue IDs and region names.

Order of execution (checklist 0.4)
1. Quick checks: S04, S10, S13.
2. Core flow: S01, S02, S03 and S07 at V1 and V2, then S07 at V3 and V4.
3. Settings and system: S05, S06, S12.
4. Network and withdrawal: S09, then S11 last among the network tests.
5. Travel: S08.
6. Battery: S14, only after the functional scenarios pass.

Stop rules (checklist 0.5). Stop, record the failure and tell me if any of these happens:
- A crash, an ANR, or a ROVA process restarts without user action.
- The server accepts a submission from an account after its withdrawal or deletion (S10, S11, S12).
- A log line or stored value contains coordinates.
- A retry loop runs with no backoff: more than one request per minute to the same endpoint with no change of state.
- A request is sent while the device is offline with no retry plan.

Evidence rules (checklist 0.3)
- Capture adb logcat only with the ROVA presence tags.
- Before keeping a log, count decimal numbers with four or more fraction digits. The count must be 0. A non-zero count
  is a privacy failure. Stop and tell me.
- Record counts, timings, state names, server status codes, build commit and date. Event IDs are recorded as a hash only.

Scenarios
S01 Screen-off detection. Account A at V1 with location granted and the app opened once so the cell is cached. Lock the
    screen and wait 30 minutes at V1. Walk in and out with the screen off if the route allows. Expect one bounded check
    per callback (fix age at most 60 s, accuracy at most 50 m for confirmation), no foreground service notification,
    OUTSIDE to CANDIDATE on entry, and CONFIRMED_INSIDE only after a second inside fix at least 240 s later. At the end of
    the wait, record `adb shell dumpsys activity processes` for the package.
S02 Background. Press home with the app open, then leave it in the background for 60 minutes at V1 without opening it.
    Expect registrations to persist and jobs to run or to be reported as delayed. Record registration counts at minutes
    0, 30 and 60, and `adb shell dumpsys jobscheduler` for the package. A delay with a reason is recorded, not failed.
S03 Removed from recents (no force stop). Confirm presence at V1, swipe ROVA out of recents, wait 60 minutes without
    opening it. Expect the server to hold one current row for V1 while the device stays inside, and the row to expire
    within 45 minutes after the device leaves. Record each heartbeat's status and expires_at, without coordinates.
S04 Force stop. Confirm presence at V1, run `adb shell am force-stop <pkg>`, then walk out and back in, or wait 60 minutes
    at V1, without opening ROVA. Open ROVA once and record the time of the first callback after the open. Expect no
    callbacks while force-stopped. That result is an expected pass and documents a platform limit.
S05 Reboot. Confirm registrations, run `adb reboot`, unlock, and do not open ROVA. Record the boot time, the restored
    registration count from the log, and `dumpsys jobscheduler`. Walk into V2, or wait 30 minutes near it, and record the
    first callback. If cell data cannot be fetched, coverage is reported unavailable and no venue is guessed.
S06 Battery-saving modes. For each mode below, run S01 steps 1 and 2 (V1 entry), then one heartbeat check at V1 (wait 30
    minutes, or 40 minutes if the bucket is restricted). Modes: low power (`adb shell settings put global low_power 1`,
    then reset with 0); OEM battery optimisation for ROVA set to restricted or optimise; Doze (`adb shell dumpsys
    deviceidle force-idle`, then `adb shell dumpsys deviceidle unforce`); App Standby bucket restricted (`adb shell am
    set-standby-bucket <pkg> restricted`) for one run. Record the mode, job delay per heartbeat and retry count. The
    stale or uncertain check retries at most once, after 2 minutes. A restricted bucket that stops jobs is a valid
    finding. Record it. Do not change the criterion.
S07 Entry, dwell, heartbeat and exit. Repeat at V1 and V2, then at V3 and V4. Start outside the venue for at least 5
    minutes. Walk in and stay 5 minutes; note the ENTER callback time. Confirm presence with a first inside fix and a
    second inside fix at least 240 s later. Stay at least 2 hours and record each heartbeat's scheduled and actual time and
    server status (accepted, too_soon, duplicate, stale or superseded). Walk out, note the EXIT time, and confirm no
    location and no exit upload leave the device. Expect at V1 and V2 one confirmed_presence, then heartbeats, with the
    server row count for account A at 1 at every check. Expect at V3 and V4 no contribution and a server row count of 0.
    Drift: stand 10 minutes next to a V1 edge and near a building outside the polygon. Uncertain fixes must not confirm,
    and a fix outside the polygon never confirms even inside the native circle. Delayed callbacks: over at least 10
    transitions, record the delay between physical entry and the ENTER callback. Presence counts only fixes taken after
    the callback. Record the delay distribution (P50, P95, maximum) for the 2-hour run.
S08 Intercity without opening ROVA. Confirm account A's presence and registrations in the Mumbai region, then do not open
    ROVA. Travel R2 by road or train with the screen off most of the time. Record region EXIT callbacks, cell request
    count and statuses, the registration count after each switch, and the daily request count (cap 100 per day, 304s
    included). Arrive in Goa and confirm V-Goa gives ENTER and dwell as in S07. Expect total registrations at or below 81
    (80 venues and 1 region), and old-region venues removed by request ID. Record only the start and end region names.
S09 Offline and delayed sync. Turn on airplane mode for 10 minutes inside V1. Restore the network and watch the queue
    drain (at most five items). Repeat with an outage longer than 45 minutes inside V1. Repeat once with a throttled
    2G-like profile for one heartbeat. Expect queued events within the 1,800 s queue expiry to upload, expired events to be
    dropped on the device and not counted, no duplicate after restore, and retries with a 30 s exponential backoff and no
    loop. Record queue length over time, attempts, drop count and the server row count.
S10 Permission revocation. With monitoring running for account A, revoke background location in system settings or with
    `adb shell pm revoke <pkg> android.permission.ACCESS_BACKGROUND_LOCATION`. Reopen the app or wait for the next job.
    Expect registrations removed, no new submission, and no crash. The server is not notified, and its record expires
    within 45 minutes. Grant the permission again without changing the in-app authorization. Then withdraw consent in the
    app while online. Expect success, A's presence row removed at once, and any later submission to return 403
    location_authorization_required. Record the row count after withdrawal, which must be 0.
S11 Offline consent withdrawal (build 4b47bdc or later). Account A at V1 with presence confirmed and one server row.
    (a) Turn on airplane mode and withdraw consent in the app. At once, check that registrations are removed, heartbeats
    are cancelled, and the queue is cleared or marked pending. Record the screen text. It must not claim that server data
    is deleted. (b) Stay at V1 for 40 minutes offline. Expect no callbacks, jobs, registrations or submissions.
    (c) Background ROVA, then run `adb shell am kill <pkg>` (not force-stop). Reopen the app while still offline. Expect the
    withdrawal to still be pending and monitoring to stay off. (d) Turn airplane mode off and wait up to 15 minutes. Expect
    A's presence row for V1 and A's event hashes to be gone, and record the server response. (e) Send the withdrawal once
    more. Expect it to be accepted and to change nothing. (f) Sign in again as A after processing. Grant again only through
    the normal flow. Expect no earlier record to reappear. Check each point against the build commit. Do not mark a point
    passed from the code alone.
S12 Account switching and deletion. Accounts A and B on one phone. (a) While A's withdrawal is pending offline, sign out and
    sign in as B. Expect the pending withdrawal not to be sent under B's session, B's presence unaffected, and B's
    monitoring to follow B's authorization. (b) Sign in as A online. Expect the withdrawal to apply to A only. (c) Delete
    B in the app. Expect B's presence rows and event hashes gone, B unable to submit (401 or 403), and A's rows unchanged.
    (d) Confirm presence for A at V1 again, then delete A. Expect the presence purge to run before deletion and no row to
    remain for A. The device clears its queue and registrations on sign-out and on deletion.
S13 Duplicate prevention. Account A at V1 with presence confirmed and one row. Use a throttled connection with a short client
    timeout so the same event ID is retried. Send the same heartbeat twice within 600 s. Expect each response to be
    duplicate or too_soon, one row for V1, and no visitor counted twice.
S14 Battery over an extended test. Fully charge the device and keep the same configuration (network, brightness, no other
    heavy apps). Run `adb shell dumpsys batterystats --reset` before each run. Three runs of 24 hours each:
    (1) ROVA installed, no monitoring (permission not granted, or withdrawn); (2) region monitoring only, background
    permission granted, no venue presence; (3) venue presence, with the operator inside V1 for 2 hours and at home for the
    rest. Record the start and end battery percentage and ROVA's battery usage share. Save
    `adb shell dumpsys batterystats <pkg>` to the private folder and summarise wakelocks and jobs. Record server counts
    (submissions, heartbeats, requests) for the same 24 hours. No threshold exists yet. Record measured values only. Do not
    judge them, and do not make battery claims from emulator or host tests.

After each run
- Record each scenario in the run log: device, Android version, OEM build, build commit, date, result (pass, fail or
  limitation observed), and the evidence location.
- Add a summary row per scenario to docs/DEVELOPMENT_STATUS.md. Replace "not performed" with a dated result. Keep failures.
- Open a blocker or bug for each failure. Do not change the criteria to make a result pass.

Do not claim that Sprint 3 shows any of these:
- Background monitoring works when the app is force-stopped, when permissions are missing, or when Android prevents execution.
- The 30-minute heartbeat runs exactly every 30 minutes.
- GPS accuracy meets any value outside these device runs.
- The server verifies physical location. It receives a client claim.
- The server has deleted data while a withdrawal is pending on an offline phone.

Release gates that a device pass does not close (listed as open in DEVELOPMENT_STATUS.md)
Google Play background-location declaration; data safety review; privacy disclosure approval and legal review; adults-only
contribution eligibility and age-assurance review; production background-monitoring authorization; hosting selection;
credential rotation before production. Do not treat any device result as approval for these.

Report back with the per-scenario result table (result, build commit, date, evidence location), every stop, and every
blocker.
```
