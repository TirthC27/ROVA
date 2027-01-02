# Database capability matrix

Agent A. Code read on `main` at `63bcb0e`. Record counts come from the canonical dump `rova_catalogue_2026-12-26.dump`
(India rows, see `../00-preflight/EXISTING_CATALOGUE_STATUS.md`). MH = Maharashtra (4,231 records). BLR = the five
Bengaluru city corporations (1,130 records).

Paths are relative to `backend/`. `models.py` is `app/domains/discovery/models.py`.

## 1. How a destination is represented

One row in `destinations` (`models.py:67-139`), extended for OpenStreetMap venues by migration
`0008` (`migrations/versions/20261224_0008_venue_catalogue.py`). Related tables:

| Table | Role | Evidence |
|---|---|---|
| `destination_osm_refs` | OSM object to destination alias map (`primary` / `merged`), keeps ids stable across re-imports | `models.py:142-156` |
| `destination_categories` | category, theme (`beach`/`mountain`/null), similarity group | `models.py:58-64` |
| `destination_photos` | licensed photos with author, licence, thumbnail URL, position | `models.py:199-218` |
| `places` | admin areas with point and optional multipolygon | `models.py:33-55` |
| `besttime_venues`, `besttime_venue_mappings` | provider venue and per-destination match state | `app/domains/crowds/besttime/models.py:49-107` |
| `venue_ingestion_runs`, `timezone_areas`, `data_sources` | import history, timezone polygons, licences | `models.py:159-196` |

## 2. Capability and launch classification

"Implemented" means the column or table exists. "Filled" is the VERIFIED population in the launch geography.
The launch class says what the first MH and BLR launch needs, for the **selected launch destinations only**, not
for all 5,361 records.

| Capability | Implemented | Filled (MH / BLR) | Launch class | Note |
|---|---|---|---|---|
| Stable internal id | Yes, UUID | 100 % / 100 % | ALREADY IMPLEMENTED | Stable only if loaded from the dump; a fresh OSM import creates new UUIDs (`docs/backend/DATABASE_RESTORE.md`) |
| Canonical name | Yes, `name` | 100 % | ALREADY IMPLEMENTED | The OSM primary name, whatever its script (83 records have no Latin letters) |
| Alternative names | Yes, `alt_names` | 117 / 91 records | ALREADY IMPLEMENTED (storage); search use **REQUIRED FOR LAUNCH** | Search ignores it (`app/domains/discovery/service.py:484-505`) |
| Local-language names | Yes, `localized_names` | MH: `en` 315, `mr` 312, `hi` 83. BLR: `kn` 346, `en` 27 | ALREADY IMPLEMENTED (storage); search use **REQUIRED FOR LAUNCH** | Same search gap |
| Category | Yes, FK | 100 % | ALREADY IMPLEMENTED | Parks are 45 % / 49 % |
| Subcategory | Yes | 380 / 341 | OPTIONAL | |
| Description + source | Yes | **0 / 0** | **REQUIRED FOR LAUNCH** | Column exists; content does not |
| Street address | **No** | - | RECOMMENDED FOR LAUNCH (launch set) | BestTime match queries are built from name, locality and region only (`app/domains/crowds/besttime/matching.py:322-328`) |
| City | `locality` | 2,140 / 1,130 | **REQUIRED FOR LAUNCH** (normalised) | MH: 2,091 null (49 %); casing variants such as `Pune`, `pune`, `PUNE` |
| District | No column | derivable from `places` polygons | OPTIONAL | The inventory CSV derives it |
| State / country | `admin_region`, `country_code` | 100 % | ALREADY IMPLEMENTED | 6 MH records fall outside the state polygon (coastal tolerance) |
| Latitude, longitude, point | `location` geography(Point,4326) | 100 % | ALREADY IMPLEMENTED | |
| Polygon / multipolygon | `boundary` geography(MultiPolygon,4326) with type and confidence | 2,718 / 931 | ALREADY IMPLEMENTED | |
| Launch area / cluster membership | **No** | - | **REQUIRED FOR LAUNCH** | Needed to scope Explore and seeding. A config list of ids would do; a column is not required |
| Configurable geofence radius | `geofence_radius_m`, 25-3000 (`models.py:75,135`) | defaults only: 200 m or 400 m | ALREADY IMPLEMENTED; review values for the launch set | No admin or API path edits it |
| Opening hours | `opening_hours`, `opening_hours_raw`, `hours_source_id`, `hours_verified_at` | parsed 358 / 71 | **REQUIRED FOR LAUNCH** (reviewed) | The importer marks parsed OSM values verified (`venues/upsert.py:211-212`) |
| Time zone | `timezone` | 100 % `Asia/Kolkata` | ALREADY IMPLEMENTED | |
| Photos, thumbnails | `destination_photos` | **0 rows** | **REQUIRED FOR LAUNCH** (launch set) | Genuine licensed photos only (`models.py:200`) |
| Accessibility | No | - | FUTURE | |
| External provider ids | `destination_osm_refs`, `source_ref` | 100 % OSM | ALREADY IMPLEMENTED | Wikidata QID is not stored on OSM venues |
| BestTime venue id | `besttime_venue_mappings` | **0 rows** | **REQUIRED FOR LAUNCH** for venues that show BestTime data | Creating mappings spends credits (REQUIRES AUTHORISED PROVIDER VALIDATION) |
| Source attribution | `source_id`, `source_url`, `data_sources` | 100 % | ALREADY IMPLEMENTED | ODbL 1.0 |
| Data freshness | `source_updated_at`, `last_synced_at` | 100 % | ALREADY IMPLEMENTED | |
| Source confidence | `boundary_confidence` only | boundaries only | OPTIONAL | |
| Verification / editorial review status | `hours_verified_at` only | - | **REQUIRED FOR LAUNCH** (a reviewed flag or list) | No record-level review state exists |
| Active / inactive | `status`, `inactive_reason` | all active | ALREADY IMPLEMENTED | An admin deactivation survives re-imports (`venues/upsert.py:249`) |
| Temporarily closed | No | - | RECOMMENDED FOR LAUNCH | Matters for monsoon closures and renovations; `inactive` would hide the place entirely |
| Permanently closed | `status = inactive` (no closure reason) | - | ALREADY IMPLEMENTED (enough for launch) | `inactive_reason` allows only `source_removed`, `merged` (`models.py:131-133`) |
| Duplicate relationships | `destination_osm_refs.role = merged` at import; nothing at read time | 513 India-wide merges in run 5 | ALREADY IMPLEMENTED (import); deactivate the rest in curation | |
| Parent-child relationships | No | - | FUTURE | For launch, deactivate or exclude child records (124 numbered caves and stones) |
| Popularity / quality ranking | **No** | - | **REQUIRED FOR LAUNCH** (an editorial pick or priority) | Nothing ranks 5,361 records except distance |
| Crowd contribution eligibility | `crowd_contribution_eligible` | false on 294 / 288 | ALREADY IMPLEMENTED | Rewritten by re-imports |
| Entry fee, parking | No | - | OPTIONAL | |

## 3. Curation paths that exist today

| Action | Path | Evidence | Survives an OSM refresh |
|---|---|---|---|
| Hidden Gem flag (deferred feature) | `PATCH /admin/destinations/{id}` | `app/domains/admin/router.py:288-319` | Yes |
| Deactivate / reactivate | same endpoint | same | Yes for deactivation |
| Edit name, category, location | none | - | A manual SQL edit is overwritten when the OSM object changes (`venues/upsert.py:266-292`) |
| Edit description, photos, geofence radius | no API | - | Not in the upsert `SET` list, so preserved |
| Edit opening hours | no API | - | Preserved only if `hours_source_id` is a different source (`venues/upsert.py:272-277`) |
| Wikidata/Commons enrichment | `POST /admin/ingestion/wikidata` (disabled by default) | `app/domains/admin/router.py:685-716`, `app/domains/discovery/ingestion.py:282-307` | Creates separate rows; see `DUPLICATION_AUDIT.md` section 5 |

## 4. Licensing note for enrichment

The venue records are OpenStreetMap data (ODbL 1.0). Content added into the same database can fall under the ODbL
share-alike terms for derived databases; the repository already implements an open-data export for this
(`docs/backend/venues/OSM_LICENSING.md`, `ROVA_OPEN_DATA_URL` unset). Legal sign-off is recorded as outstanding
(`docs/backend/venues/SPRINT1_CLOSURE.md:46`). This is not a legal opinion.
