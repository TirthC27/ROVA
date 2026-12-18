# Local Awareness: implementation checked against approved references

References: `ROVA_UI/local awareness/ROVA_Local_Awareness_01_Feed.png`, `02_Filter.png` and `03_Polaroid.png`.

| Element in the reference | Backend support | Status |
|---|---|---|
| Area selector ("South Goa ▾") | `GET /local-awareness?place_id=` (district boundary) or `lat/lon/radius_m` | Implemented. Districts come from OSM; Goa now has three (see GOA_DATA_VALIDATION.md, B-27) |
| Filter: Transport, Expenses, Food | `category=transport\|expenses\|food`, repeatable. `categories[]` is returned in that order | Implemented, matches exactly |
| Card photo | `photo_upload_id` on create; `photo_url` in items (approved photos are public, pending photos are visible to the author only) | **Implemented in 0.3.0** |
| Contributor avatar | `author.display_name` only. No profile photos exist in the spec or data model | Gap. Android should show initials. Profile photos would need an owner decision |
| Title ("Taxi overcharge") | `title`, 3-60 characters | Implemented |
| Body ("Taxi ₹800. Took the bus for ₹50.") | `body`, 3-280 characters | Implemented |
| Location label ("Margao station") | `location_label`, 2-80 characters; location coarsened to about 110 m | Implemented |
| Relative time ("2h ago") | `created_at` (UTC); the client formats it | Implemented |
| Up/down vote | `PUT/DELETE /local-awareness/{id}/vote`; `votes.my_vote` | Implemented; voting on your own tip is blocked |
| Category label on the polaroid ("TRANSPORT") | `category_label` | Implemented |
| Plus restriction | **None in the references or the spec**. Local Awareness is listed as free | Free for everyone; no entitlement check |

## Limits and refresh rules (backend)

| Rule | Value |
|---|---|
| Posting | Signed in, `community_sharing` consent, device fix within 5 km of the subject (fix not stored) |
| Rate | 10 posts per user per day; photo uploads 20 per day |
| Validity | Tips are hidden after 30 days (`valid_until`) |
| Moderation | 3 flags → hidden pending review. A flag with `inappropriate_photo` hides the photo immediately. Admin moderation endpoints exist |
| Freshness | `freshness.max_age_seconds = 120`. Clients may show cached tips offline until `stale_after`, then label them stale. Pull-to-refresh reloads |
| Pagination | newest first, cursor |

## Contract changes for Kiro Local (0.3.0)

Additive only: `LocalAwarenessCreate.photo_upload_id`, `FlagRequest.reason` adds `inappropriate_photo`,
`POST /media` and `GET /media/{id}`. No existing field changed meaning.
