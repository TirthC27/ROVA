# Image storage requirements (Agent F)

Snapshot `21b66d1`. Static reading unless a test is named.

## 1. Two image paths exist

| | Destination photos | User media |
|---|---|---|
| Table | `destination_photos` (`backend/app/domains/discovery/models.py:199-218`) | `media_uploads` |
| Storage | External URL only (`url` up to 1000 characters, `thumbnail_url`) | API host local disk under `ROVA_LOCAL_STORAGE_DIR` even when `storage_backend = s3` (FINDING-1016; `core/config.py:172-173`) |
| Writers | Wikidata/Commons job (`discovery/ingestion.py:308-315`), demo seed | `POST /media` by signed-in users |
| Licence and attribution | `author`, `license_name`, `attribution_text` NOT NULL; `license_url`, `source_page_url` | None (FINDING-1505) |
| Provenance and idempotency | `source_id`, `source_ref`, unique `(destination_id, source_id, source_ref)` | None |
| Ordering | `position` (service orders by position, then id; first is primary, `discovery/service.py:142-160`) | One photo per footprint or tip |
| Dimensions | `width`, `height` optional | Re-encoded, longest side 2048 px, metadata stripped (`media/service.py:1-60`) |
| Thumbnails | `thumbnail_url` from Commons (`iiurlwidth` 1280, `ingestion.py:178-179,216`) | None generated |
| Moderation | None (licensed sources only) | `pending_review` until approved unless auto-approve (`media/service.py:86`); public after approval (`photo_url`, `media/service.py:109-115`) |
| Limits | n/a | 10 MB input, JPEG/PNG/WebP, 20 uploads per user per day (`core/config.py:187`) |
| Current content | 0 in the live catalogue baseline (FINDING-3000) | none |

## 2. What Android needs

- Photos are shown only with a credit (`Photo.hasCredit`, `feature/quietnearby/.../CrowdFacts.kt:49`). A photo without author or attribution text is hidden.
- Cards use `thumbnail_url`; the destination hero pager loads `url` at original size (FINDING-527).
- Quiet Nearby alternatives carry `primary_photo_url` without attribution, so Android reads destination detail to find a credited photo (FINDING-523).
- User photos while pending cannot be loaded by their owner because image requests carry no token (FINDING-512).

## 3. Requirements for seeded images

| Requirement | For Commons photos (option (a)) | For ROVA-owned editorial images |
|---|---|---|
| Storage | Existing external URL model; no ROVA storage | An object store (R2 is the stated preference in `docs/backend/INFRASTRUCTURE_COST_POLICY.md`, not built for media) or a CDN path; never the API host disk |
| Licence record | Existing fields | Same fields; licence "ROVA, all rights reserved" or the photographer's licence; photographer as author |
| Thumbnails | Commons 1280 px thumbnail; a smaller card size would reduce payload (not measured) | Generate at least a card size and a hero size at import |
| Ordering | `position` 0 = primary | Same |
| Provenance | `data_sources` row "wikimedia-commons" | `data_sources` row per editorial source |
| Removal | Delete by `(source_id, source_ref)` | Same, plus object deletion |
| Privacy | Commons files are public | Strip EXIF and GPS (the media pipeline already does this for uploads) |

## 4. Open risks

- **Hotlinking at scale (HYPOTHESIS).** Commons `url` and `thumbnail_url` point at Wikimedia servers. Whether direct loading from the app at production volume is acceptable under Wikimedia's terms was not checked. If it is not, ROVA needs to host copies, which brings in the storage and licence work of the right-hand column.
- **Media durability.** Any seeded user-type image written through `POST /media` would sit on one API host's disk without backups (FINDING-1016). Do not route seed images through it.
- **Removed content stays public.** FINDING-1501: approved photos remain downloadable after removal. Fix before any editorial content relies on removal.
