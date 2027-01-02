# Batch 3 follow-up: open decisions and launch blockers

Branch `backend/production-readiness-batch3`, verified at `3ad0d58`. Contract 0.16.0 (`5032e8a6…252c`) and migration
head `mrg01` are unchanged, so `ANDROID_INTEGRATION_HANDOFF_0_16_0.md` stays current. Finding status:
`BATCH3_FINDING_STATUS.json`. This batch prepares production; it does not make ROVA production-ready.

## Product decisions (brief section 17, not decided here)

- BestTime subscription and monthly budget. Until the five `ROVA_BESTTIME_*_LIMIT` values are set, paid calls stay
  disabled (FINDING-1002, FINDING-1003).
- Hosting provider, production credentials and the off-VM storage target for `ROVA_BACKUP_OFFSITE_DIR` and
  `ROVA_DELETION_LEDGER_MIRROR_DIR`.
- Final Terms and Privacy URLs, versions and the approved location disclosure version (FINDING-509).
- What to do when no deletion ledger copy survives. Today the service stays in restricted recovery mode; there is no
  override, because that is a legal and retention decision.

## Launch blockers outside the repository

- No deployment has happened. `docker compose config` and Caddyfile validation were not run in this environment
  (no Docker); the compose test is skipped here and runs where Docker is installed.
- Restore timing is known only for the synthetic fixture (backup 0.15 s, restore 2.29 s). Run `python -m app.ops.backup
  drill` on a staging copy of realistic size.
- After any restore, reconcile BestTime spend against the provider balance before lifting
  `ROVA_BESTTIME_PAID_CALLS_SUSPENDED` (RDI:COST-09).
- Android still pins contract 0.12.0. `.github/workflows/android-contract.yml` is manual-only and is expected to fail
  `verifyContractPin` until Android moves to 0.16.0; activation is described in `docs/android/CONTRACT_COORDINATION.md`.
  Gradle was not executed here (no Android SDK).
