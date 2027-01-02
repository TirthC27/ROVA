# Known limitations (as of Phase 0)

K carries these into `AUDIT_LIMITATIONS.md` and adds those found later.

## Orchestration

- Phases 1 to 3 run as parallel branches of one native Kiro workflow in **one shared worktree** with exclusive write paths. Only checkpoint steps commit. Isolation between parallel agents is by convention, not enforced by the file system.
- The Phase 4 reviewer runs in a fresh session.
- Phase 5 reinvestigation runs as **one fresh session acting for the owning investigators**, not as re-spawned original sessions.
- Remote refs were **not fetched**. Remote-tracking refs may be stale; their heads matched GitHub's branch list when queried on 2026-12-30 and 31 (sandbox clock).

## Source

- The snapshot is `main` at `21b66d1`. Open PRs #11 to #14 and the `android/initial` commit `cab2a85` are absent. Findings against `main` may already be fixed on those branches; say so when you know it.
- Uncommitted local work on the owner's machine is invisible. The Android performance optimisation batches, an Android performance audit and a minSdk 33 change were not found in any ref.
- The canonical venue catalogue (a dump in a private repository) was not downloaded. Claims about real destination coverage rest on committed reports, not on inspected data.

## Runtime

- No Android SDK, emulator or device. All Android behaviour is **static analysis only**: no unit tests, builds, UI, navigation or performance measurements.
- No Docker. PostgreSQL 16.10 / PostGIS 3.4 come from conda-forge rather than the CI image.
- `/tmp` does not persist between tool calls, so no database or server stays running across steps.
- No Redis server, no `pmtiles`.
- Outbound network cannot be blocked at the OS level. Providers are kept off by configuration (`ENVIRONMENT_CAPABILITIES.md` §4).
- No external provider is called. BestTime behaviour is checked only against fakes and committed fixtures.
- There is no production or staging deployment in scope. Performance numbers from this sandbox are not production figures.

## Phase 0 itself

- The `FEAT` and `SCREEN` registry was built mechanically from `Routes.kt`, NavHost registrations and the bottom bar: one feature per module that owns a route. It does not yet capture features without a route (for example presence monitoring, offline entitlements, notifications delivery or deep links). D extends it.
- `TerrainRoute` and the two debug routes are declared but no `composable<...>` or `dialog<...>` registration was found for them.
- The `android/initial` differences and the branch summaries come from diffs and commit messages; the branch code was not reviewed or run.
