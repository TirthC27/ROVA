# Contract test fixtures (Agent E, Phase 2)

All fixtures were produced by real runs at snapshot `21b66d1`.

- **Data source:** synthetic, TEST-prefixed records in a disposable PostGIS database (`rova_audit_e`, created and dropped inside each run).
- **Redaction:** token, e-mail and signature values are replaced by `[REDACTED]`, `redacted@example.invalid` or `[REDACTED-JWT]`.
- **Not included:** production data and provider responses. BestTime values are synthetic cache rows.

## Files

| File | Content | Produced by |
|---|---|---|
| `crowd_conditions_all_states.json` | `GET /crowds/conditions` for 9 crowd states: observed with count, contributor estimate, BestTime live, typical only, expired, closed, typically closed, unsupported, no data | TEST-2502 |
| `destination_detail_observed_crowd.json`, `..._provider_live.json`, `..._typical_only.json`, `..._no_data.json` | `GET /destinations/{id}` per crowd state | TEST-2502 |
| `explore_with_location.json`, `explore_no_location.json`, `explore_no_coverage.json` | Explore: populated, without location, and outside coverage | TEST-2502 |
| `destinations_page.json`, `search_results.json`, `wishlist_since_with_tombstone.json`, `community_footprints.json`, `local_awareness_feed.json`, `typical_week.json`, `media_upload_pending.json`, `environment_live.json` | Representative success payloads | TEST-2502 |
| `quiet_nearby_by_destination.json`, `quiet_nearby_no_candidates.json` | Quiet Nearby, including the uncredited `primary_photo_url` (CONTRACT-2700) | TEST-2502 |
| `error_envelopes.json` | 36 error responses, with the Android `RovaError` each one maps to | TEST-2502 + TEST-2508 |
| `android_requests.json` | 85 HTTP requests encoded by the compiled Android client, with placeholder IDs | TEST-2504 (recorder) |
| `android_request_replay_results.json` | Backend status and classification for each replayed Android request | TEST-2504 |
| `decode_results.json` | The Android decode and mapping outcome for every captured backend response | TEST-2503 |

## How to re-run (sandbox, no Android SDK)

```bash
WT=/projects/sandbox/ROVA/.worktrees/full-stack-audit
T=$WT/.agents/tasks/rova-full-stack-audit
H=$T/tools/audit_run.sh
# 1. Backend responses (disposable DB, providers disabled)
bash $H E -- bash -c 'cp $AUDIT_TMP/harness/E/backend/test_agente_capture.py tests/ && pytest -p no:cacheprovider -q -s tests/test_agente_capture.py'
# 2. Android: compile :core:model/:core:common/:core:network on plain JVM, run the repository's :core:network tests,
#    dump descriptors, decode step 1's payloads, and record Android requests
bash $T/harness/E/run_kotlin.sh
# 3. Replay the recorded Android requests to the backend; check the documented contract and cursor round trips
bash $H E -- bash -c 'cp $AUDIT_TMP/harness/E/backend/test_agente_replay.py tests/ && pytest -p no:cacheprovider -q -s tests/test_agente_replay.py'
bash $H E -- bash -c 'cp $AUDIT_TMP/harness/E/backend/test_agente_pages.py tests/ && pytest -p no:cacheprovider -q -s tests/test_agente_pages.py'
# 4. Rebuild the deliverables
python3 $T/harness/E/gen/gen_matrix.py && python3 $T/harness/E/gen/gen_matrix_md.py
```

Outputs are written to `$T/E/`. Everything else is rebuilt under `/tmp/rova-audit/E/` and discarded.

## How to verify on a developer machine with the Android SDK (handoff)

The fixtures can drive the real AGP build. This was not done here (TEST-2509 BLOCKED). Do it on a branch, never in this audit:

1. Copy `harness/E/kotlin/src/test/kotlin/com/rova/audit/e/BackendPayloadDecodeTest.kt` into `android/core/network/src/test/kotlin/...`. Pass `-Drova.audit.captures=<path to a backend_captures.json>` and `-Drova.audit.out=<dir>`. Then run `./gradlew :core:network:testDebugUnitTest`.
2. For UI checks, serve these fixtures from `MockWebServer` in the live flavour. Point `rova.api.baseUrl.debug` at it. Check on a Nothing Phone (3a):
   - Quiet Nearby: alternative photos, and the crowd labels Live, Typical, Closed and Unavailable.
   - Destination detail: opening hours and crowd card.
   - Explore: the empty states for the `no_location` and `no_coverage` fixtures.
3. **Expected results:** the decode outcomes in `decode_results.json`, and the display states listed in `TMP/crowd/E_CROWD_CONTRACT_NOTES.md` section 2.
