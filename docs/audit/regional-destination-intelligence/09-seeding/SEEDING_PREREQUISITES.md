# Seeding prerequisites

Agent I. Nothing here was executed. "Blocks" names the first plan step (`DESTINATION_SEEDING_PLAN.md` section 2) that cannot start without the item.

## 1. Product-owner decisions

| # | Decision | Recommendation | Blocks |
|---|---|---|---|
| D1 | Launch wave A (54) or A plus B (113) | A; B behind gates (`R/02-geography`) | 3 |
| D2 | How to publish a selected set: curation table or status toggling | Curation table (`DESTINATION_SCHEMA_MAPPING.md` section 3) | 5 |
| D3 | Add streets as destinations (Church Street, MG Road and Brigade Road, Colaba Causeway) | Yes, as point records | 5 |
| D4 | Publish religious sites | Selected ones; they never take first-party crowd contribution | 5 |
| D5 | May a destination publish without a photo | No for wave A | 12 |
| D6 | Bengaluru excursions | Hold; 11 shortlist rows | 5 |
| D7 | What unreviewed OSM hours show | Unknown until reviewed | 9 |
| D8 | Seeded community accounts and "Nearby Favourites" | Exclude them from the count | 13 |
| D9 | Ship if BestTime coverage is poor | Decide after the validation | 12 |
| D10 | Does a curated list exist outside GitHub | It takes precedence over this shortlist (`R/00-preflight/MISSING_DATA_DEPENDENCIES.md` section 3) | 5 |

## 2. Approvals, rights and money

| Item | State | Evidence | Blocks |
|---|---|---|---|
| BestTime credit allowance for validation (core cap 36 credits) | Not approved | `R/03-besttime/CONTROLLED_VALIDATION_PLAN.md` | 10 |
| BestTime retention and caching terms | Open (S4-B4) | `docs/BLOCKERS.md:158` | 10, promotion between environments |
| Live destination data loading (B-08) | Open | `docs/BLOCKERS.md:22` | production |
| Photo licences or own photography; venue and ASI permissions | None obtained | `R/07-enrichment/CONTENT_SOURCING_STRATEGY.md` | 7 |
| Contributor photos as destination covers need a separate opt-in | Not drafted | same, section 4 | 7 (optional) |
| Photo credit on list surfaces | Not shown by the app | `R/07-enrichment/PHOTO_REQUIREMENTS.md` section 4 | 12 for licences that require credit |
| ODbL position for enriched data | Legal sign-off outstanding | `R/01-catalogue/DATABASE_CAPABILITY_MATRIX.md` section 4 | production |
| Hosting and object storage for photos | No editorial upload path; media storage is local disk, S3 not built | `backend/app/core/config.py:172-187`; `docs/BLOCKERS.md:32` | 7 |

## 3. Implementation work (later phase, not done here)

| # | Item | Why | Needed by stage |
|---|---|---|---|
| I1 | Import command with dry run, pre-image, verify, rollback | No write path for content | 1 pilot |
| I2 | Publication filter on all read paths | No allow-list | 1 |
| I3 | Explore renders destinations (FINDING-510) | The first screen shows none | 2 |
| I4 | Area picker: supported areas, aliases, sensible centres | "Bangalore" finds no Bengaluru record | 2 |
| I5 | Outside-area and empty states | No concept of a supported area | 2 |
| I6 | Unreviewed hours not served as verified (FINDING-1006) | False "Open now" | 2 |
| I7 | Search over `alt_names` and `localized_names` | Common names not findable | 2 |
| I8 | Distance labelled with its reference (FINDING-3500); same-place suppression (FINDING-3501) | Misleading alternatives | 3 |

Items owned by other agents (crowd wording, ranking, request cost) are not repeated here.

## 4. Environment

| Item | Requirement |
|---|---|
| Database | PostgreSQL 16 with PostGIS; empty target. `backend/scripts/restore_catalogue.sh` refuses a non-empty database |
| Dump | `rova_catalogue_2026-12-26.dump`, sha256 `6b9c2fa9...f79db5`, private repository `TirthC27/ROVA-DEV-DATA` (`docs/backend/DATABASE_RESTORE.md`) |
| Configuration | `ROVA_MODE=live` for real content; BestTime disabled unless running the approved validation |
| Secrets | From the environment or a vault. None in the import file |
| Backup | Before every batch in a shared or production database |
| Ledger | A restored database has an empty BestTime credit ledger; check the account balance before any paid call |

## 5. People

| Role | Task |
|---|---|
| Content reviewer | Names, categories, descriptions, hours, duplicates |
| Photographer or rights clearer | Photos and licence proof |
| Field checker | Pins, entrances, boundaries, especially open and linear places |
| Closure owner | Switches records off and on for monsoon, festival and police restrictions |

## 6. Minimum "before seeding" list

D1 to D4 decided; dump restored in a non-production database; I1 and I2 built; three data sources registered; photo hosting chosen; reviewer named.
