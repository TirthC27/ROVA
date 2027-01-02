# Missing data dependencies (Phase 0)

The catalogue itself can be inspected from Kiro Cloud, so no catalogue file is needed from the owner. The items below are absent or cannot be seen from here.

## 1. Absent from the catalogue (VERIFIED; see `EXISTING_CATALOGUE_STATUS.md`)

| Data | State for Maharashtra / Bengaluru | Needed for |
|---|---|---|
| Curated launch destination list | None found | Launch scope, seeding, content |
| Named launch areas with boundaries | None named. Some clusters have no `places` record | Geographic filtering, Explore, maps |
| Popularity or quality signal to rank venues | No column for it in `destinations` | Choosing which of 4,231 and 1,130 records to launch |
| Photos | 0 / 0 | Premium first session |
| Descriptions | 0 / 0 | Destination detail |
| Reviewed opening hours | 358 / 71 parsed from OSM, none reviewed by a person | "Open now" (see FINDING-1006) |
| BestTime venue ids and coverage results | None / none | Crowd forecasts |
| Crowd observations | None in the catalogue; no live database exists | Crowd levels, quiet alternatives |
| Accessibility, parking, entry fee, temporary closure | No columns in `destinations` | To be decided by agents A and G |

## 2. Needs authorised provider validation

| Question | Why it cannot be answered now |
|---|---|
| Which Maharashtra and Bengaluru venues BestTime covers, and whether live data exists for them | The only recorded probe (`docs/backend/besttime/coverage_sample.json`) holds no venue in either region. A new probe spends credits and needs a founder-approved allowance (`.kiro/steering/rova-backend-rules.md`) |
| Credits already used this month | A restored database has an empty BestTime ledger (`docs/backend/DATABASE_RESTORE.md`, section 3). The account balance was not queried |
| Whether storing BestTime venue ids and forecasts is permitted | Open with the provider (`docs/BLOCKERS.md:158`, S4-B4) |

## 3. Local-only or owner-held information (UNAVAILABLE from Cloud)

| Needed from the owner or Kiro Local | Purpose |
|---|---|
| Any curated Maharashtra or Bengaluru list, spreadsheet, map or note held outside GitHub, or confirmation that none exists | So that curated choices are not replaced by generic ones (brief, section 3) |
| Uncommitted local work, if any, touching catalogue, location or recommendations | The integration audit noted that local changes are invisible to cloud sessions |
| Physical-device geofencing, battery and accuracy results | Not performed anywhere recorded (`docs/BLOCKERS.md:142`, B-35; `docs/backend/geofencing/PHYSICAL_DEVICE_CHECKLIST.md`) |
| Approval state of the location disclosure text | Draft, not approved (`docs/LOCATION_DISCLOSURE_DRAFT.md:3`); first-party crowd data depends on it |
| Whether the exposed ROVA-DEV-DATA write token was revoked | Open check in `docs/backend/security/INCIDENT_2026-12-26_CREDENTIAL_EXPOSURE.md:37`. This phase sent only GET requests and did not probe the token's permissions |

## 4. Environment access for later phases

Restoring into PostgreSQL/PostGIS is needed only for database-level checks (indexes, query plans). No PostgreSQL server or Docker is installed here; the integration audit used conda-forge PostgreSQL 16 and PostGIS. A restore must go into an empty, disposable local database with `backend/scripts/restore_catalogue.sh`. Re-importing from Geofabrik instead would change every venue UUID.
