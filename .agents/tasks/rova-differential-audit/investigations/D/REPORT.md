# Investigation D: database and content readiness reconciliation

Scope: the 34 baseline findings with layer `database` or `content`, a seeding impact (`blocksSeeding` true or UNKNOWN), or a source in 03-database / 06-data-readiness. This report also covers migrations 0014–0017 on the PR stack and seeding readiness for about 100 profiles.

Per Addendum 1, every finding is classified twice:
- **Baseline A**: Android main 63bcb0e with backend main (contract 0.11.0).
- **Baseline B**: Android main with the backend/perf-batch3 stack head 68cbe70 (#11 → #13 → #14 → #15, contract 0.14.0).

The "local backend stash" is b9abaf9's backend. It is used only for historical comparison. Where a conclusion would differ under it, the finding carries `differs_with_b9abaf9_backend`. No conclusion depends on an unavailable stash.

Deliverables: `finding_evidence.json`, `new_findings_candidates.json`, `testing_record.md`. Raw evidence is in `evidence/` and the harness copies are in `harness/`.

## Conclusions

1. **The database layer is the same on main as at the baseline, and the database-related baseline findings reproduce.** backend/ and contracts/ are byte-identical between 21b66d1 and 63bcb0e (TEST-D-001). Fresh migration, `alembic check`, the down/up cycle and the ORM drift check on main all give the baseline's results (TEST-D-002). All 24 re-run behaviour probes match the baseline on main (TEST-D-008).
2. **The PR stack changes none of the in-scope database or content behaviour.** The probes give identical results on #15 (TEST-D-009). The schema delta from main to #15 contains only additions:
   - `user_consents.generation` (0014)
   - `trigger_counters` (0015)
   - `besttime_venues.week_hours` with its trigger and two functions (0016)
   - `ix_destinations_name_trgm_gist` (0017)

   No profile, content, provenance, media-licence or retention change is on any PR (TEST-D-005).
3. **Migrations 0014–0017 are sound.** They form a linear chain on main's head 0013, and the files do not conflict: `git merge-tree` of main and 68cbe70 reports no conflicted paths, and the merged backend equals 68cbe70 (TEST-D-017). Results on synthetic data:
   - Fresh upgrade, `alembic check` and a down/up cycle with an identical catalog pass on #14 and on #15.
   - The upgrade from main's 0013 through #14 to #15 keeps all rows.
   - Downgrading 0017 to 0013 with data passes and removes every new object.
   - The 0017 KNN query uses the GiST index.
   - An interrupted 0017 build (index marked invalid) recovers when the upgrade is re-run.
4. **Two P3 candidates on the stack** (new_findings_candidates.json):
   - **NEW-D-001:** the 0016 SQL function and its Python twin round .5 differently. No current impact, because the parser stores only integers from 0 to 100.
   - **NEW-D-002:** #14's 0016 is not re-runnable (`DuplicateFunctionError`). #15 fixes this by editing the published revision 0016. Do not deploy #14 on its own.
5. **Old downgrades still fail on a populated database (FINDING-1514).** On main and on #15, the downgrade stops at 0002 with an FK violation (TEST-D-010, TEST-D-006). The new migrations do not change this.
6. **Android main changes two in-scope items.**
   - FINDING-3503 is partially resolved: the onboarding copy no longer promises live crowd insight, but the Quiet Nearby subtitle still says "real-time".
   - FINDING-3501 got a wider impact: Android now shows up to 10 Quiet Nearby alternatives instead of 3, without deduplication.
7. **On the stack, FINDING-1520 is partially resolved.** The schema document now lists trigger_counters, week_hours and the 0017 index. The reward and other BestTime tables are still missing.

## Classification counts (34 findings)

| Classification | Baseline A | Baseline B |
|---|---|---|
| STILL VALID | 33 | 32 |
| PARTIALLY RESOLVED | 1 (FINDING-3503, main) | 2 (FINDING-3503 main; FINDING-1520 PR #14) |
| Other classes | 0 | 0 |

`proposed_classification` and `resolution_location` in finding_evidence.json carry the Baseline A values. The Baseline B values are in `baseline_B_*`.

P1 findings in scope that remain STILL VALID on both baselines:
- FINDING-503
- FINDING-508
- FINDING-1001 (runtime 500 reproduced on both)
- FINDING-1501 (runtime reproduced on both)
- FINDING-1502
- FINDING-1503
- FINDING-3000
- FINDING-3001

FINDING-1501 has a related fix that is on no current ref. Commit cab2a85 contained a photo-deletion fix, but 9302111 restored backend/ from main, so the fix is not on main or any PR. It covered deletion only, not consent revocation.

Findings marked `differs_with_b9abaf9_backend`:
- FINDING-1502: b9abaf9 requires both creator social handles at the API, but adds no profile fields.
- FINDING-1504: b9abaf9 removes the "(demo)" labels from demo names and renames the source to "ROVA private test".
- FINDING-1024: b9abaf9's stricter handle rule narrows the referral path further.

None of these changes is on main or the stack. Main keeps "at least one handle" (creators/router.py:40-52 and the DB CHECK `ck_creator_applications_one_social`), and the demo seed on main keeps "(demo)" labels.

## Seeding readiness (about 100 profiles)

**Verdict: NOT READY on Baseline A or on Baseline B.** The schema gap is unchanged from the baseline, and the PR stack adds nothing to seeding. The checks below were run against current code. Nothing was seeded.

| Requirement | State on main = state on 68cbe70 | Findings |
|---|---|---|
| Profile fields (handle, bio, avatar, interests, home region) | `users` has id, display_name(60), status, market and onboarding_completed_at only. Android EditProfile edits the display name only ("No photo in the contract", EditProfileScreen.kt:41) | 1502 |
| Account type for editorial or creator profiles | auth_identities.provider is limited to google and demo by a CHECK (probe: rejected), and live refuses demo. A user without an identity can be inserted (probe: accepted), but it would have no account-type marker | 1502 |
| Profile photo | media_uploads.purpose is limited to footprint and local_awareness ('avatar' rejected) | 1502, 1505 |
| Creator profiles | creator_applications needs full_name, contact_email, audience_range, terms_version and at least one handle (DB CHECK). Codes are issued only on approval, and applications return 503 until creator terms are published. b9abaf9's "both handles required" rule is not on main or the stack | 1024 |
| Posts and community content | No post entity. Community footprints must be location-verified (CHECK, probe: rejected) and are anonymous. Tips expire after 30 days (local_awareness.py:59, 272) | 1503, 508 |
| Provenance and idempotent seeding | No source or batch key on users, footprints, tips or media. The only seed command is the demo seed, which truncates and refuses non-demo targets (seed.py:127). Repeated footprint POSTs without an Idempotency-Key create duplicates (probe: 2 rows) | 1504, 1511 |
| Media storage and licensing | Local disk only, also when storage is S3 (media/service.py:62-90). No licence columns on media_uploads. destination_photos accepts only external URLs | 1016, 1505 |
| Catalogue prerequisite | A fresh database has 0 destinations, places, data_sources, users and timezone_areas on all three refs (TEST-D-002..004). The catalogue has to load first, either from the venue pipeline or from the private dump (restore not testable: BLOCKED) | 1518, 3000 |
| Venue ingestion and incremental updates | Pipeline code is unchanged on the stack apart from operator timeout lifting (#13). The existing pipeline, refresh, OSM, corrections and classification tests pass on main, #14 and #15 (209/237/240 passed, 0 failed; TEST-D-011..013). OSM hours are still published as "verified". Deactivated or merged places leave saves and footprints on dead rows, and GET /footprints then returns 500 | 1006, 1508, 1001 |
| Photos and descriptions for destinations | Only the Wikidata/Commons job writes them. It is off by default (config.py:156 on main, :186 on #15) and creates duplicates after OSM (probe: 2 rows) | 3000, 1507, 3501 |
| Community-signal surfaces | Nearby Favourites need 3 distinct users per place (config.py:147 / :177). It considers only the 200 nearest candidates (probe: a favourite 5 km away was dropped). The Quiet Nearby hero depends on favourites. Truthful seeding cannot fill these | 3001, 1506 |
| Launch geography | Still not defined anywhere. The only statement is "first market is India" (INFRASTRUCTURE_COST_POLICY.md:140) | 3002 |
| Consent/policy version | Android still sends "pending-b13" | 503 |

**What still blocks seeding:**
- Schema support for profiles (fields, an account-type marker, an avatar purpose) and for editorial content that does not claim a verified visit.
- A provenance key with an idempotent, live-safe import command.
- Managed media storage with licence metadata.
- A defined launch geography.
- A loaded catalogue with photos and descriptions.
- Product decisions on how editorial accounts are labelled. Production content must not present synthetic accounts as real.

On the b9abaf9 labels: if its unlabelled demo names were adopted, synthetic demo accounts would no longer be marked as demo in display names. On main, Android now shows the crowd label "Test data" instead of "Simulated" (quietnearby strings).

## Database migration dependencies and merge order (Addendum items 7 and 8, D view)

- Order: main is at head 0013. #11 adds 0014, #13 adds 0015, #14 adds 0016, #15 adds 0017. Each `down_revision` points to the previous revision. #15 also edits 0016.
- Main has no migration after 0013, so the stack applies on top of main without a revision conflict.
- b9abaf9 has only 0001–0007, from an older lineage. It is historical only and must not be merged.
- Recommended order for the database: merge #11 → #13 → #14 → #15 in sequence, and deploy #14 and #15 together (NEW-D-002).
- 0016 backfills in committed batches of 2,000 rows. 0017 builds its index CONCURRENTLY outside a transaction. Both ran correctly under Alembic here, on a database with only a few rows. The lock and duration figures in the migration docstrings (50,000 rows, 1.2 M venues) were not re-measured.
- Downgrade of 0014 drops `generation`, which removes the withdrawn-consent protection until the next upgrade. On re-upgrade, a not-granted location consent gets generation 2 again (TEST-D-006).
- Expected git conflicts: `git merge-tree` of main and 68cbe70 shows none. For the merged Android contract pin, see the TEST-D-017 note, handed to Investigation C. Main and b9abaf9 conflict in backend/app/domains/crowds/router.py and contracts/openapi.sha256.

## Method

- Static: git diff, show and grep against main and each PR head, recorded per evidence entry.
- Runtime: a disposable PostgreSQL 16.10 / PostGIS 3.4.3 instance on port 55444, data under scratch/D, run from my own detached worktrees, with synthetic fixtures and providers disabled.
- The baseline's database probes (harness/C probes.py, probes2.py, catalog.py, drift.py) were copied and run unchanged except for output paths.
- The upgrade-path harness (`harness/upg.py`) was written for this investigation.
- The existing ingestion and catalogue tests were run.

## Blocked or not executed checks, and why

- Restore of the canonical catalogue dump and real photo/description counts (FINDING-3000/1518): the dump is in a private repository. BLOCKED.
- Demo seed run: prohibited (no seeding). tests/test_demo_live.py was excluded. NOT EXECUTED.
- Map package build (FINDING-3003): needs pmtiles and external tile sources. NOT EXECUTED.
- Merge path of duplicate destinations (FINDING-1508): no merge code exists to execute.
- Quiet Nearby duplicate sweep on the Goa fixture (FINDING-3501, baseline TEST-3512): not re-run. The conclusion is static (no deduplication code on any ref).
- Android build and tests: no Android SDK in this sandbox. Owner-reported results stay external evidence.
- Migration lock and duration measurements at production scale: not reproduced.
- Live-default crowd unavailability (FINDING-3503 runtime part): Investigation E's scope, not re-run here.

## Cleanup and safety

No application source, schema, config or dependency was changed. Nothing was committed, staged, stashed or checked out in the audit worktree. Cleanup results are appended below.

### Cleanup results (recorded after the work finished)
- All 10 disposable databases were dropped (`drop database ... with (force)`), leaving 0 `d_*` databases. The instance was stopped. No `postgres` process remains (`ps -eo comm | grep -c '^postgres$'` → 0), and nothing listens on 55444.
- `scratch/D` was deleted, including the PostgreSQL install, its data directory and the virtualenv.
- `git worktree remove` succeeded for `.worktrees/diffaudit-d-main`, `-pr14` and `-pr15`. Each had 0 changes before removal.
- Secret scan (`harness/secret_scan_counts.py investigations/D`, counts only): private_key 0, aws_access_key 0, google_api_key 0, jwt 0, bearer_literal 0, rova_secret_assignment 0, password_in_url 0, total 0. `harness/probes.py` and `harness/probes2.py` contain synthetic placeholder signing values copied from the baseline harness (3 per file, e.g. `"audit-signing-key-" + "x" * 40`). These are not credentials.
