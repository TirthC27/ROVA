# Incident 2026-12-26: credentials printed in a Kiro session's tool output

This record contains no secret values. Credentials are named by environment variable only.

## Summary

| Item | Value |
|---|---|
| When | 2026-12-26, about 08:55 UTC (Kiro Cloud session `ae11ce25-5896-4209-a49f-62f18d297ecd`, catalogue baseline rebuild) |
| What was exposed | `ROVA_DEVDATA_GITHUB_TOKEN` (fine-grained, Contents read/write, `TirthC27/ROVA-DEV-DATA` only), `ROVA_BESTTIME_API_KEY_PRIVATE`, `ROVA_BESTTIME_API_KEY_PUBLIC` |
| Where | The output of one shell command in the session transcript, which the founder can see in the chat. **Not** in any git commit, PR text, release asset, catalogue dump, application log or test fixture |
| Cause | While checking the sandbox, the agent ran `cat /proc/1/cmdline`. In the Kiro sandbox, process 1 is the sandbox launcher, and its command line holds every environment variable as `--setenv NAME VALUE`, secrets included |
| Severity | High for the GitHub token: write access to the private backup repository. High for the BestTime private key: it can spend credits. Lower for the public key, which reads forecasts only |
| Reported | In the agent's final report of the same task, about 3 hours later, after the rebuild and upload. It should have been reported in the reply immediately following the exposure. That delay broke the reporting rule now in the steering file |

## Impact check

* **Git and GitHub.** Before commit `a02b1d4`, the staged diff was scanned for the three values with `grep -cF`:
  0 matches each. The same scan found no generic `github_pat_`, `gh?_` or `pri_`/`pub_` key patterns. PR #6
  text was written without values.
* **Catalogue dump.** The decoded dump (4.33 GB SQL) was searched for all three values: 0 matches
  (`DATABASE_RESTORE.md` § 1, content audit).
* **Release assets.** These are the dump, its `.sha256`, `source_checksums.txt` and `verify_catalogue.sql`. None
  contains environment data.
* **Use of the credentials after exposure.**
  - The GitHub token was used for the approved upload, verification and publication only.
  - It was used once more for non-mutating checks: repository and release reads, a download, and a write-permission
    probe with an invalid sha that creates nothing.
  - The BestTime keys were **not used**. No BestTime request was made in the session.
* **No abuse observed** on the ROVA side. The BestTime account balance was not read, because reading it would
  have needed a request with a key.

## Remediation

| Action | Owner | Status |
|---|---|---|
| Revoke the exposed GitHub write token; issue a read-only token (Contents: Read-only, `ROVA-DEV-DATA` only) as `ROVA_DEVDATA_GITHUB_TOKEN` | Founder | Read-only token issued (founder, 2026-12-26). **Open check:** the token visible to the running session was still valid and write-capable afterwards. The write probe returned HTTP 422 (validation), not 403 (permission denied). Most likely, the running session still carries its start-time environment. Confirm in GitHub → Settings → Fine-grained tokens that the old token is revoked. A new session must see a token for which the probe returns 403 |
| Rotate both BestTime keys in the BestTime dashboard and update the Kiro secrets | Founder | Rotation reported by the founder (2026-12-26). The new keys have not been used or verified: no request was made |
| Steering rules on secret handling | Agent | Done: `.kiro/steering/rova-backend-rules.md`, "Secret handling" (also stored as a global Kiro learning) |
| Upload script passes the token through a mode-600 header file, never on the command line | Agent | Done (PR #6, `backend/scripts/publish_catalogue_baseline.sh`) |

## BestTime key rotation: accounting

* ROVA stores no key-derived data: no key hash, key id or per-key cache. The keys are read from the environment
  once per process (`app/core/config.py`, cached `get_settings()`, then held by the client). Rotation therefore
  needs the two new values in the environment and a restart of every API or worker process. No code change,
  migration or data change is needed.
* Rotated keys are expected to stay on the same BestTime account, so the provider credit balance should carry
  over (not yet verified). The last reading,
  2026-12-26, was 9,929 forecast and 9,999 query credits (`besttime/SPRINT2_REPORT.md` § 2). The next
  **approved** reconciliation should confirm it with the free `GET /keys` read.
* **No forecasts are recreated.** The Sprint 2 forecasts and venue matches lived only in the lost sandbox
  database. They are not replayed. Venues are matched again only on real user demand, within the configured
  limits.
* **Ledger gap.** A database restored from the catalogue baseline has an empty `besttime_*` ledger. ROVA's
  monthly counters therefore do not include the 71 forecast and 1 query credits that Sprint 2 spent in December
  2026. If BestTime is enabled again in December 2026, set `ROVA_BESTTIME_FORECAST_MONTHLY_LIMIT=29`,
  `ROVA_BESTTIME_QUERY_MONTHLY_LIMIT=99` and `ROVA_BESTTIME_TOTAL_MONTHLY_LIMIT=128`, the remainder of the
  approved 100 + 100 allowance. Alternatively, keep `ROVA_BESTTIME_ENABLED=false`, the default. Nothing was
  enabled in this session.

## Prevention

Mandatory rules in `.kiro/steering/rova-backend-rules.md`:

* never print environment variables or process command lines;
* never log authentication headers;
* never put secrets in reports, commits or fixtures, and scan with `grep -cF` before commits and uploads;
* report any exposure immediately;
* keep provider testing within approved budgets.
