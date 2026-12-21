# Screen spec: Quiet Nearby, destination details, crowd insights, map discovery, Wishlist

Owner modules: `feature/quietnearby` (tab, crowd insights, crowd alerts), `feature/destination` (destination details, map discovery), `feature/wishlist` (saved places, Lane H). Crowd colours are semantic tokens in `core/designsystem` (Lane B).

Inventory IDs:
- INV-QN-01 Quiet Nearby tab (Beach)
- INV-QN-01M Quiet Nearby tab (Mountain variant of INV-QN-01, not a separate screen)
- INV-QN-02 Destination details
- INV-QN-03 Crowd insights
- INV-QN-04 Wishlist (saved places), populated
- INV-QN-05 Route preview to a destination
- INV-QN-06 Crowd map (map discovery)



References (all 1024 × 1536 boards, phone screen about 620 px wide, about 0.58 dp per px at 360 dp):
- `ROVA_UI/main_screen/Quiet Nearby at Cola Beach-3.png` (Beach tab)
- `ROVA_UI/Mountain Theme/Mountain theme.png` (Mountain tab, dated 2026-12-17 16:31, the newest reference that shows a main tab; the Setup boards at 16:59 and the logo preview at 17:03 are newer but show no main tab)
- `ROVA_UI/Quiet Nearby UI/Cola Beach destination details-2.png`
- `ROVA_UI/Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png`
- `ROVA_UI/Quiet Nearby UI/ROVA saved beaches in South Goa-3.png`
- `ROVA_UI/Quiet Nearby UI/ROVA route to Cola Beach-1.png`
- `ROVA_UI/Quiet Nearby UI/ROVA South Goa crowd map-1.png`
 
Model sources: `android/core/model/.../Crowd.kt` (`CrowdCondition`, `CrowdLevel` LOW/MODERATE/HIGH/UNKNOWN, `CrowdClassification` OBSERVED/ESTIMATED/PREDICTED/UNAVAILABLE, `ConfidenceLevel`, `QuietAlternative`, `QuietNearbyResult`, `CrowdPrediction`, `CrowdHeatCell`, `CrowdAlertSubscription`) and `Destinations.kt` (`DestinationSummary`, `Destination`, `WishlistItem`).

### Canonical contract mapping (0.2.0, revised 2026-12-17)

The per-screen "Backend fields" sections below now name the canonical schemas in `contracts/openapi.yaml` 0.2.0. Earlier drafts of this spec assumed fields that the contract does not have. Summary of the differences:

| Earlier assumption | Canonical contract | Effect on the UI |
|---|---|---|
| `crowd.classification` | `CrowdCondition.status` (`observed` \| `estimated` \| `predicted` \| `unavailable`) plus `basis` and `reason` | Rename only |
| `crowd.level` with UNKNOWN | `level` (`low` \| `moderate` \| `high`) is **null** when `status = unavailable` | Unavailable is never LOW |
| `occupancy_percent` | None. Only `estimated_visitors` for `observed` data from an authorized source with a real count | No percentage is ever shown (CC-06) |
| `travel_minutes` ("(24 min)") | None anywhere | Hidden (CC-11) |
| `best_time_text` (free) | `PredictionResponse.best_time {start, end, level}` only, from `GET /crowds/predictions` (`plus`) | "Best time" is a Plus value. Free users do not see the stat (CC-11). |
| `relative_reduction_percent`, `extra_travel_minutes` ("68% less crowded · +18 min") | None. `QuietAlternative.verification` and `reasons[] {code, text}` | The detail row shows server `reasons[].text`; no invented numbers (CC-11) |
| `reference` place with name and photo in the Quiet Nearby response | `QuietNearbyResponse {origin, origin_destination_id, origin_crowd, alternatives[], availability, freshness}` has no reference name or photo | Hero source changed (INV-QN-01) |
| `insufficient_evidence` | `QuietNearbyResponse.availability` (`available` \| `unverified_only` \| `no_candidates`) and `CrowdCondition.reason` | Map these to the insufficient-evidence state |
| `nearby_favourites[]` in the Quiet Nearby response | `ExploreResponse.sections[key = nearby_favourites]` from `GET /explore` | Second request on the tab |
| `is_wishlisted` on summaries | `DestinationDetail.in_wishlist` only (null when anonymous) | Summaries use the locally synced wishlist |
| `POST /wishlist` | `PUT /api/v1/wishlist/{destination_id}` and `DELETE …` | Method change |
| `region_name` | `DestinationSummary.place` (`PlaceRef {name, admin_name, country_code, kind}`) | "South Goa, India" = `place.name` + country name from `country_code` |
| `cover_photo` / `photos[]{license, alt_text}` | `primary_photo` / `photos[]` = `Photo {id, url, thumbnail_url, width, height, author, attribution {source_name, license_name, license_url, text, source_url}}` | Attribution text must be shown (A-INV-04) |
| `distance_meters` | `distance_m` (null without a supplied coordinate) | Rename |
| `/destinations/{id}/crowd` | `GET /crowds/conditions?destination_id=` (current, free) and `GET /crowds/predictions?destination_id=&day=today\|tomorrow` (Plus) | Two endpoints |
| `/map/crowd` with `radius_meters` | `GET /crowds/heatmap?bbox=` → `HeatCell {destination_id, location, level, status, confidence}` (no radius) plus `GET /destinations?lat=&lon=&radius_m=` for pins | Blob radius is a client rendering choice by zoom |
| `/destinations/{id}/route` | None | Route preview stays unreachable (CC-13) |

Governing text (`ROVA_UI/KIRO_LOCAL.md`):
- "Quiet Nearby: current crowd conditions, freshness/confidence, quieter relevant alternatives, map and destination actions, alert controls and Plus-only predictions. Never make up occupancy percentages; only show percentage when server provides meaningful denominator. Distinguish insufficient/stale evidence from genuinely low crowd. Anonymous aggregate map layer only."
- "Destination details and map discovery: genuine photos, accurate place name/description/location, crowd data, favourite/wishlist toggle synchronized with profile, View on Map, navigation, related destinations/switch controls where approved."
- "Do not claim offline turn-by-turn routing unless real routing data and a verified local routing engine are available."

Every place name, photo, distance, time, percentage, crowd level and count in these references is mockup data (rule 6). None of it ships.

---

## INV-QN-01 Quiet Nearby tab

Route `QuietNearbyRoute` (tab). Composable `QuietNearbyScreen`. Module `feature/quietnearby`.

### Layout (top to bottom)

1. **Main header** (INV-NAV-01 in `explore.md`). The reference shows an angular double-chevron "M" mark with "Rove" (Beach) or "ROVA" (Mountain), a grey monospace "Simulated" label, a bell in a 40 dp rounded-square container and a 40 dp circular avatar. Mark and wordmark: use `RovaBrandLockup` (A-BRAND-01). "Simulated": **removed**. The Beach board's avatar shows a mountain photo. That photo is mockup data.
2. **Title block**, about 36 dp below the header, 22 dp inset.
   - Title on one line: "Quiet" in `onBackground` espresso and "Nearby" in `primary`, bold sans about 30 sp.
   - A north-east arrow, `Icons.Outlined.NorthEast`, about 18 dp, `primary`, after the title, baseline aligned. Decorative, no action shown. `contentDescription = null`.
   - Subtitle, two lines, regular about 14 sp, `onBackground` espresso: "Popular places around you with real-time crowd insight."
   - Decorative dot grid (about 6 × 6 dots, 4 dp pitch, `outline` grey) to the right of the title, and a misty mountain-peak illustration bleeding off the top-right edge behind the hero. The Beach board uses the same snowy peak as the Mountain board. This artwork has no asset (A-INV-04).
3. **Hero card: busiest nearby reference place**, about 16 dp below the subtitle. About 332 dp wide, 168 dp tall on the left rising to about 183 dp on the right. Organic shape: the top edge dips on the left and rises in an S-curve to a raised right section that holds the bookmark. Other corners are about 28 dp. A 2 dp ivory outline traces the raised section. Full-bleed photo with a soft dark gradient at the top left behind the text.
   - Top left, 18 dp inset: filled pin `Icons.Filled.LocationOn` 22 dp white, then the place name (white, bold about 20 sp) and on a second line the region (white, regular about 12 sp).
   - Top right, inside the raised section: 36 dp rounded-square button (10 dp corners), dark translucent glass fill (black 25%), 1 dp white 40% border, `Icons.Outlined.BookmarkBorder` 20 dp white. Filled `Icons.Filled.Bookmark` when saved.
   - Bottom right, 10 dp inset: crowd badge, glass card about 102 × 56 dp, 16 dp corners, dark translucent fill, 1 dp white 40% border. Row 1: `Icons.Outlined.Group` 16 dp white and the crowd label (white, medium about 13 sp). Row 2: a 10-bar level meter, bars 6 dp wide with 2 dp gaps, rising from about 4 dp to 16 dp. In the reference the first 3 bars are white and the remaining 7 are `crowdHigh` coral-terracotta, getting stronger to the right.
   - Bottom left, 22 dp inset, 14 dp from the bottom: 3 pager dots, 6 dp, the first solid white, the others white 50%. See "Ambiguities".
4. **Stats row**, about 14 dp below the hero, 22 dp inset, about 48 dp tall.
   - Distance group: `Icons.Outlined.Route` 24 dp `primary`, then the distance (bold about 16 sp espresso) and on a second line the travel time in brackets (regular about 13 sp).
   - 1 dp vertical divider, about 30 dp tall, `outlineVariant`.
   - Best-time group: `Icons.Outlined.Schedule` 24 dp `primary`, then "Best time" (bold about 16 sp) and on a second line the time window (regular about 13 sp).
   - Navigate button at the right: 52 dp circle, `primary` fill with a soft glow shadow, `Icons.Outlined.NearMe` 24 dp `onPrimary`.
5. **Quieter Alternative card**, about 10 dp below. The stats row and this card sit in one lighter grouped container (about 340 dp wide, 28 dp corners, `surface` at 50%, 1 dp `outlineVariant`). The card itself is about 324 × 82 dp, 20 dp corners, `surface` at 70%, 1 dp white border.
   - Thumbnail: about 82 × 70 dp, 14 dp corners, 8 dp inset, photo.
   - Label row: `Icons.Outlined.Eco` (leaf) 16 dp and "Quieter Alternative", both `quietPositive` green (#3E6B3A as drawn), semibold about 12 sp.
   - Name: espresso bold about 17 sp.
   - Detail row: small glyph 14 dp, the crowd comparison ("NN% less crowded"), a middle dot, and the extra travel time ("+NN min"), regular about 12 sp espresso.
   - Arrow button at the right: 36 dp circle, pale sage fill (#D3E2C4 as drawn), `Icons.AutoMirrored.Outlined.ArrowForward` 18 dp green.
6. **Decorative journey line**, about 20 dp below, about 56 dp tall: faint topographic contour lines across the full width, a wavy 2 dp `primary` line between two `primary` dots (12 dp, ivory ring), the left dot with a soft `primary` 20% halo, and a dot grid near the right dot. Treat as decorative (see "Ambiguities").
   - Right, vertically centred: 40 dp rounded-square button (12 dp corners), `surface` fill, 1 dp `outlineVariant`, `Icons.Outlined.Layers` 20 dp `primary`.
7. **Nearby Favourites section**, about 24 dp below.
   - Header row: `Icons.Outlined.AutoAwesome` 20 dp `primary` and "Nearby Favourites" (bold about 17 sp espresso). Right: outlined pill button about 100 × 32 dp, 16 dp corners, 1 dp `outlineVariant`, `surface` fill, "View on Map" (medium about 13 sp `primary`) and `Icons.AutoMirrored.Outlined.ArrowForward` 14 dp `primary`.
   - Card row, 12 dp below: 3 visible cards, each about 104 × 106 dp, 16 dp corners, `surface` fill, 1 dp white border, 6 dp gap. Photo at top about 98 × 46 dp, 12 dp corners, 3 dp inset. Name bold about 13 sp espresso. Crowd row: a 6-bar mini meter (bars 4 dp wide, rising) and the crowd label (regular about 12 sp). Distance row: the small glyph 14 dp and the distance (regular about 12 sp).
   - Mini meter colours in the reference: "High" shows 5 of 6 bars in `crowdHigh` coral and 1 pale. "Low" shows 2 bars in `crowdLow` green and 4 pale grey.
8. **Bottom navigation** (INV-NAV-01), Quiet Nearby selected (large `primary` pill containing `Icons.Outlined.Explore` and "Quiet Nearby").

### Strings

| String | Kind | Notes |
|---|---|---|
| "Quiet" / "Nearby" (title, two colours) | static | |
| "Popular places around you with real-time crowd insight." | static | "real-time" may overstate data that the server classifies as ESTIMATED or that is stale. Kept as approved copy. Accuracy question recorded as A-COPY-07. |
| "Simulated" | removed | Mockup data label. |
| "South Goa" / "Manali" | server | Hero place `name` (see "Backend fields" for the hero source). |
| "Goa, India" / "Himachal Pradesh, India" | server | `place.admin_name` (or `place.name`) + country name from `country_code`. |
| "High Crowd" | static label chosen by `crowd.level` | Only HIGH is shown in a hero. Labels for LOW, MODERATE and unavailable (`level = null`) in the hero badge form are not shown (A-COPY-07). |
| "12.4 km" | server | `distance_m` formatted by the client in km, only when location is permitted. |
| "(24 min)" | **no contract field** | Hidden (CC-11). |
| "Best time" | static | Shown only for Plus users with a `best_time` (CC-11). |
| "7:00 – 9:00 AM" | server, Plus | `PredictionResponse.best_time.start`–`end` formatted in the destination time zone. Hidden for free users. |
| "Quieter Alternative" | static | Shown only for `verification = verified_quieter`. `verified_low` and `unverified` must not be labelled quieter; their labels are missing (A-COPY-07). |
| "Cola Beach" / "Old Manali" | server | `alternatives[i].name`. |
| "68% less crowded" | **no contract field** | Replaced by server `reasons[].text` (for example the `less_crowded` reason), joined with " • ". |
| "+18 min" | **no contract field** | Removed (CC-11). |
| "Nearby Favourites" | static | |
| "View on Map" | static | |
| "Palolem Beach", "Agonda Beach", "Butterfly Beach" / "Solang Valley", "Naggar", "Vashisht" | server | Favourite names. |
| "High" / "Low" | static label chosen by `crowd.level` | "Moderate" and an unknown/insufficient label are not shown (A-COPY-07). |
| "8.7 km", "19.2 km", "21.6 km" | server | `nearby_favourites.items[i].distance_m` (only with a permitted device location). |
| "Explore" / "Quiet Nearby" / "Offline" | static | Bottom bar. |

Not shown anywhere on this tab and required by KIRO_LOCAL: freshness ("as of" time), confidence, the OBSERVED/ESTIMATED distinction, an insufficient-evidence message, a stale-data message, crowd alert controls, and the Plus-only prediction entry. No copy exists for any of these (A-COPY-07). Do not invent it. Until copy arrives, show only data that has an approved label and hide the rest.

### Components

`RovaMainHeader`, `RovaBottomBar` (proposed), `RovaOrganicHeroCard` (proposed: organic top-edge shape with raised right section, used again on destination details), `RovaGlassIconButton` (proposed), `RovaCrowdBadge` (proposed: glass card with label and 10-bar meter), `RovaCrowdMeter` (proposed: N-bar meter, sizes 10 and 6), `RovaStatItem` (proposed), `RovaQuietAlternativeCard` (proposed), `RovaPlaceMiniCard` (proposed), `RovaOutlinedPillButton` (proposed), `RovaIconSquareButton` (proposed). Check `COMPONENT_REGISTRY.md` before adding, and reuse any equivalent.

### Colours

| Element | Beach role (approx hex) | Mountain role (approx hex as drawn / proposed token) |
|---|---|---|
| Background | `background` ivory-blush #F4E6E2 as drawn, approved ivory #FAF3E7 | #EEF0E8 / #EEF1ED |
| Title accent, icons, navigate button, View on Map text | `primary` #B8433A as drawn, approved Deep terracotta #A9433E | #3F6B47 / #25493F |
| Body text | `onBackground` espresso #432719 | #263D32 |
| Quieter Alternative label and leaf | `quietPositive` #3E6B3A | same green family #3F6B3A |
| Alternative arrow button fill | pale sage #D3E2C4 | #DCE6D2 |
| Crowd HIGH bars | `crowdHigh` coral-terracotta #E2725B to #C9503F | orange #E58A5A to #D8673E (stays warm in Mountain) |
| Crowd LOW bars | `crowdLow` green #5E8C55 | same |
| Inactive bars | pale #E6D6D0 | #D9DDD2 |
| Cards | `surface` white 60–70% over background | same |

The crowd bars stay warm coral/orange in the Mountain board while every other accent turns green. This matches the model note "Colours are theme-independent semantic tokens". Keep crowd colours out of the theme palette.

### Icons

`NorthEast`, `LocationOn` (filled), `BookmarkBorder` / `Bookmark`, `Group`, `Route`, `Schedule`, `NearMe`, `Eco`, `ArrowForward` (auto-mirrored), `Layers`, `AutoAwesome`. The small glyph before "68% less crowded" and before each distance is the same in the reference: two joined rounded loops. It has no clear Material match. The crowd map (INV-QN-06) draws the same glyph clearly as a route icon before a distance, so use `Icons.Outlined.Route` before distances. Before the crowd comparison the same glyph makes less sense. Proposal: `Icons.Outlined.Groups` there. Owner to confirm (A-INV-11).

### Interactions and routes

| Element | Action |
|---|---|
| Hero card body | → `DestinationRoute(reference.id)` |
| Hero bookmark | Toggle wishlist (`PUT`/`DELETE /api/v1/wishlist/{destination_id}`), optimistic with `pendingSync`. Saved state from the locally synced wishlist. Needs an account. On failure, revert and show an error snackbar (copy gap, A-COPY-06). |
| Hero pager dots | Swipe the hero. What it swipes is ambiguous (see below). |
| Navigate button | External navigation intent (`geo:` or Google Maps directions URI) to `reference.location`. ROVA does not claim in-app turn-by-turn routing. Hidden when `location` is null. |
| Quieter Alternative card or arrow | → `DestinationRoute(alternative.destination.id)` |
| Layers button | → `MapDiscoveryRoute(focusDestinationId = reference.id)` (crowd map, INV-QN-06) |
| View on Map | → `MapDiscoveryRoute(regionId = area.id)` |
| Favourite card | → `DestinationRoute(id)` |
| Bell / avatar | → `NotificationsRoute` / `ProfileRoute` |

No crowd-alert control and no prediction entry appear on this tab. Check INV-QN-03 for them.

### Backend fields

Canonical 0.2.0 data flow (the tab makes two or three requests):

1. `GET /api/v1/explore?lat=&lon=` (device location) or `?place_id=` (manual area) → `ExploreResponse.sections[key = nearby_favourites].items[]` (`DestinationSummary {id, name, category_label, location, place, distance_m, primary_photo, crowd}`), server-ranked by `ranking_basis`. The section's `availability` reports empty or unavailable cases.
2. **Hero ("reference") place.** `QuietNearbyResponse` carries no name or photo for its origin, so the hero must come from a destination the client already has. Interim (A-INV-12, CC-11): the hero is `nearby_favourites.items[0]`; the "Nearby Favourites" row shows `items[1…]`. Kiro Cloud is asked for a server-designated reference (for example the busiest popular place near the origin) with its summary in the response.
3. `GET /api/v1/quiet-nearby?destination_id={hero.id}` (+ `lat`/`lon` when permitted, `radius_m` default 15,000, `limit` default 10) → `QuietNearbyResponse`:
   - `origin` (GeoPoint), `origin_destination_id`, `origin_crowd` (`CrowdCondition`, the hero crowd badge)
   - `alternatives[]`: `QuietAlternative {destination_id, name, category, location, distance_m, distance_from_origin_m, crowd, verification (verified_quieter | verified_low | unverified), reasons[QuietReason {code, text}], score, primary_photo_url}`
   - `availability`: `available` | `unverified_only` | `no_candidates`
   - `freshness`
   The Quieter Alternative card shows the first item with `verification = verified_quieter`. With `unverified_only` or `no_candidates`, the card is hidden (labels for unverified alternatives are missing, A-COPY-07).
4. Plus only: `GET /api/v1/crowds/predictions?destination_id={hero.id}&day=today` → `PredictionResponse.best_time` for the "Best time" stat. Free users: no request, stat hidden.

`CrowdCondition` (badge, mini meters): `status`, `level` (null when unavailable), `basis`, `estimated_visitors` (never shown as a percentage), `confidence`, `reason`, `as_of`, `valid_until`.

Gaps (CC-11): no travel time, no relative reduction or extra minutes, `primary_photo_url` on alternatives is a bare URL without `attribution` (the attribution requirement cannot be met for the alternative thumbnail; interim: hide the thumbnail and show `PhotoUnavailable`, or fetch `GET /destinations/{id}` for its `primary_photo`; Lane G picks the fetch), no time zone on the tab for the best-time window (use `DestinationDetail.opening_hours.timezone` when cached, else the device zone with no zone label).

Photo attribution must be displayable. The reference shows none. Put attribution behind an info affordance on the photo or in destination details (A-INV-04 covers the missing pattern).

### States

| State | Reference | Handling |
|---|---|---|
| Loaded, HIGH reference with an alternative | shown | as above |
| Loading (L) | not shown | `RovaSkeleton*` in the hero, stats, alternative and card shapes |
| Empty (E): no popular places near the area | not shown | `RovaStateView(EMPTY)`; copy gap A-COPY-06 |
| Insufficient evidence | not shown | Must differ visually and in copy from LOW. Hide the crowd badge or show the UNKNOWN label. Copy gap A-COPY-07 |
| No alternative | not shown | Hide the alternative card. Never fill it with a non-quieter place |
| Offline (O) | not shown | Show the last cached result with its `as_of` and the offline banner (INV-SYS) |
| Stale (S) | not shown | `validUntil` passed: show a stale marker, never present old LOW as current |
| Permission denied (PD) | not shown | Do not assume a location. Offer manual area choice → `SearchRoute(purpose = "area")`. Distance and travel time are hidden for a manual area unless the server computes them from the area centre |
| Session expired (SX), not configured (NC), error (ER) | not shown | `RovaStateView` kinds (INV-SYS) |

### Mountain notes (INV-QN-01M)

The Mountain board is the same layout with the same dp values. Differences:
- Accent colour green (`primary`, #3F6B47 as drawn) for "Nearby", icons, the navigate button, the journey line, "View on Map" and the selected tab pill.
- Background a cool sage-ivory (#EEF0E8 as drawn).
- Glass on the hero bookmark and crowd badge is tinted green rather than neutral dark.
- Header mark in green with "ROVA": mockup mark, A-BRAND-01.
- Photos are of Himalayan places (Manali, Old Manali, Solang Valley, Naggar, Vashisht). These are mockup data.
- Crowd bars stay coral/orange.
- The hero, cards and corner radii keep the same shapes. The Mountain rules do not ask for a different shape set on this screen.

### Ambiguities and discrepancies

- **Hero pager dots (3):** the reference does not show whether swiping changes the photo of the same place or moves to another popular place. The hero comes from a `DestinationSummary`, which has one `primary_photo`. Interim: hide the dots (single photo). If the owner intends swiping between popular places, the pager can page through `nearby_favourites.items[0..2]` and re-query `/quiet-nearby` per page. Owner question A-INV-12.
- **Journey line:** it could be decorative or a mini route preview. No data is drawn on it. Interim: decorative. A-INV-12.
- **"Best time":** it is a statement about when the place is quieter, which is a future crowd prediction. Resolved by the canonical contract: the only best-time value is `PredictionResponse.best_time` from the Plus-only `GET /crowds/predictions`. Free users never receive it, so the stat is hidden for them and the stats row shows the distance group and the navigate button only. `Destination.bestTimeText` in the Android model has no free source (Lane C). If the owner wants a free best-time hint, Kiro Cloud must add it (CC-11).
- **Nearby Favourites placement:** KIRO_LOCAL lists Nearby Favourites under Explore. The references show it only on Quiet Nearby. Built on Quiet Nearby (A-INV-08).
- **Location wording:** "around you" assumes device location. With a manual area the same subtitle is used. No alternative copy exists (A-COPY-07).

---

## INV-QN-02 Destination details

Route `DestinationRoute(destinationId)`. Composable `DestinationScreen`. Module `feature/destination`. Reference: `Quiet Nearby UI/Cola Beach destination details-2.png`. No bottom navigation is drawn. No Mountain reference exists for this screen.

### Layout (top to bottom)

1. **Brand row**, about 20 dp below the status bar, 22 dp inset: the angular terracotta mark and "ROVA" in bold espresso sans, about 26 dp tall. This is a mockup mark: use `RovaBrandLockup` (A-BRAND-01). The inner screen keeps the lockup above the toolbar, as drawn. Faint topographic contour lines decorate the top right of the background.
2. **Toolbar row**, about 12 dp below, 48 dp tall: `Icons.AutoMirrored.Outlined.ArrowBack` 24 dp espresso, a 1 dp vertical divider about 30 dp tall (`outlineVariant`), the title "Destination Details" (semibold about 18 sp espresso). Right: 40 dp rounded-square button (12 dp corners, `surface` fill, 1 dp white border, soft shadow) with `Icons.Outlined.BookmarkBorder` 22 dp espresso (filled `Bookmark` when saved).
3. **Hero card**, about 10 dp below, about 348 × 226 dp, 28 dp outer corners, ivory 2 dp frame. Organic shape: the top edge dips in the middle and rises at the right. The photo fills the card. The bottom-left part of the card is an ivory panel (about 172 × 70 dp) whose top edge curves up from the bottom right into the photo, holding the name. A second, shorter ivory strip at the bottom right holds the crowd chip.
   - Name: "Cola Beach" bold about 24 sp espresso.
   - Location row: `Icons.Filled.LocationOn` 16 dp `primary` and the region (regular about 14 sp espresso).
   - Crowd chip at the bottom right: pill about 100 × 28 dp, `crowdLowContainer` pale green (#DCE8CC), `Icons.Outlined.Group` 16 dp and the label, both `crowdLow` green (#4E7A3E), medium about 14 sp.
4. **Stats row**, about 14 dp below, as on INV-QN-01, except the navigate control is an extended pill button about 106 × 38 dp, 20 dp corners, `primary` fill with soft shadow, `Icons.Outlined.NearMe` 20 dp and "Navigate" (semibold about 15 sp `onPrimary`).
5. **About card**, about 14 dp below, about 340 × 78 dp, 20 dp corners, `surface` 60%, 1 dp white border, 16 dp padding.
   - Header: `Icons.Outlined.Eco` 20 dp `quietPositive` green and "About" (bold about 16 sp espresso).
   - Body: two lines, regular about 14 sp espresso.
6. **Crowd now card**, about 14 dp below, about 340 × 116 dp, same card style.
   - Header row: `Icons.Outlined.Group` 22 dp `primary` and "Crowd now" (bold about 16 sp espresso). Right: "Updated 5 min ago" (regular about 11 sp, `onSurfaceVariant` grey #8A7A74).
   - Meter row: 10 equal-height bars, each about 16 × 20 dp, 4 dp corners, 5 dp gap. In the reference 3 bars are `crowdLow` green (#7DA35C) and 7 are pale blush (#EAD8D4). Then a 1 dp vertical divider and a level chip (pill about 52 × 26 dp, pale green, "Low" medium about 14 sp green).
   - 1 dp horizontal divider.
   - Link row: "View crowd insights" (medium about 14 sp `primary`) and `Icons.AutoMirrored.Outlined.ArrowForward` 18 dp `primary` at the right.
7. **Map card**, about 14 dp below, about 340 × 140 dp, 20 dp corners, same card style.
   - Map preview on top, about 340 × 100 dp, top corners 20 dp: an illustrated coast with a `primary` teardrop pin.
   - Link row: `Icons.Outlined.Map` 22 dp `primary`, "View on map" (medium about 15 sp `primary`), `ArrowForward` at the right.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Destination Details" | static | Toolbar title. |
| "Cola Beach" | server | `name`. |
| "South Goa, India" | server | `place.name` + country name from `country_code`. |
| "Low crowd" | static label chosen by `crowd.level` | Casing differs from "High Crowd" on INV-QN-01. Copy owner to pick one casing (A-COPY-07). Labels for MODERATE, HIGH and unavailable (`level = null`) in this chip form are not shown. |
| "12.4 km", "(24 min)" | server / none | `distance_m` (only when the request carried a permitted location). "(24 min)": no contract field, hidden (CC-11). |
| "Best time", "7:00 – 9:00 AM" | static, server (Plus) | `PredictionResponse.best_time` for Plus users. Hidden for free users and when `best_time` is null. |
| "Navigate" | static | |
| "About" | static | |
| "A secluded beach with a calm freshwater lagoon, framed by coconut palms." | server | `description`. Hide the card when absent. |
| "Crowd now" | static | |
| "Updated 5 min ago" | server value, static template | Relative time from `crowd.as_of`. The template "Updated {n} min ago" is from the reference. Hour, day and "just now" forms are not shown (A-COPY-07). |
| "Low" | static label chosen by `crowd.level` | |
| "View crowd insights" | static | |
| "View on map" | static | Lower-case "map" here, "View on Map" on INV-QN-01 (A-COPY-07). |

### Components

`RovaBrandLockup`, `RovaToolbar` (with trailing action), `RovaIconSquareButton`, `RovaOrganicHeroCard` (detail variant with ivory name panel), `RovaCrowdChip` (proposed), `RovaStatItem`, `RovaButton` (primary, leading icon), `RovaInfoCard` (proposed: icon header and body), `RovaCrowdNowCard` (proposed), `RovaCrowdMeter` (equal-height variant), `RovaMapPreviewCard` (proposed, MapLibre snapshot or lite map).

### Colours

Beach as INV-QN-01. Crowd chip and LOW bars use the theme-independent `crowdLow` family (#4E7A3E text, #DCE8CC container, #7DA35C bars). Link text and icons `primary`. Updated time `onSurfaceVariant`. Mountain: no reference. Apply Mountain tokens to `primary`, background and surface, keep crowd colours unchanged (as INV-QN-01M shows).

### Icons

`ArrowBack` (auto-mirrored), `BookmarkBorder` / `Bookmark`, `LocationOn` (filled), `Group`, `Route`, `Schedule`, `NearMe`, `Eco`, `ArrowForward` (auto-mirrored), `Map`.

### Interactions and routes

| Element | Action |
|---|---|
| Back | Pop. From a deep link with no back stack, go to the start destination for the session state. |
| Bookmark | Wishlist toggle, optimistic with `pendingSync`. Needs an account. Synchronised with `WishlistRoute` (KIRO_LOCAL: "favourite/wishlist toggle synchronized with profile"). |
| Navigate | External navigation intent with `navigation.geo_uri` (server-built Android `geo:` URI). No in-app routing claim (`offline_routing_available` is always false). See INV-QN-05 for the route preview. |
| View crowd insights | → `CrowdInsightsRoute(destinationId)` |
| Map card or View on map | → `MapDiscoveryRoute(focusDestinationId = destinationId)` |
| Hero photo | Not specified. KIRO_LOCAL asks for "genuine photos". Interim: swipe through `photos[]` when there is more than one, with no new controls. |

### Backend fields

`GET /api/v1/destinations/{destination_id}` (`public+`) → `DestinationDetail`:
- `id`, `name`, `category`, `category_label`, `location` (GeoPoint), `place` (PlaceRef), `country_code`, `distance_m` (null without a supplied coordinate), `is_hidden_gem`
- `primary_photo`, `photos[]` (`Photo` with `attribution {source_name, license_name, license_url, text, source_url}` and `author`)
- `crowd` (`CrowdCondition`, current, free)
- `description`, `description_attribution` (Attribution | null: display it under the About text when present)
- `opening_hours {status (verified | unknown), timezone, weekly[], open_now, verified_at, source_name}`: **not drawn**, not shown. `timezone` is used to format prediction windows.
- `provenance` (Attribution): not drawn; required attribution goes with the info affordance (A-INV-04).
- `related[]` (DestinationSummary): not drawn, not built ("where approved").
- `navigation {destination, geo_uri, offline_routing_available (always false)}`: the Navigate button fires `geo_uri`.
- `in_wishlist` (null for anonymous requests), `updated_at`.

Plus users: `GET /crowds/predictions?destination_id=&day=today` for the best-time stat. No travel time field exists (CC-11).

Hidden Gem details: `is_hidden_gem = true` destinations are readable here without Plus (`public+`). The server decides whether that is acceptable (CC-19).

### States

| State | Handling |
|---|---|
| Loading (L) | Skeleton hero and cards. |
| Not found or removed | `RovaStateView(ERROR)` with back. Copy gap A-COPY-06. |
| Crowd unavailable or insufficient | Replace the meter and chip with an unavailable message. Never show LOW or an empty meter (KIRO_LOCAL). Copy gap A-COPY-07. |
| Crowd stale | Show the stale state with the as-of time. Copy gap A-COPY-07. |
| Offline (O) | Cached detail with as-of, wishlist changes queued with `pendingSync`, map preview from an installed package if one covers the place, otherwise a placeholder. |
| Permission denied (PD) | Hide distance and travel time. |
| SX, NC, ER | `RovaStateView` kinds. |

### Not shown and required by KIRO_LOCAL or routes

- Photo attribution and licence display: required for real photos, not drawn (A-INV-04).
- Confidence and OBSERVED/ESTIMATED indicator: not drawn (A-COPY-07).
- "related destinations/switch controls where approved": not drawn, so not approved. Not built.
- Leave a footprint entry: NAVIGATION_ROUTES lists `LeaveFootprintRoute` as reachable from destination. Not drawn here. See `community-footprints.md` for the approved entry points.
- Plus-only predictions: not drawn here. See INV-QN-03.

---

## INV-QN-03 Crowd insights (bottom sheet)

Route `CrowdInsightsRoute(destinationId)`, presented as a modal bottom sheet destination. Composable `CrowdInsightsSheet`. Module `feature/quietnearby`. Reference: `Quiet Nearby UI/ROVA crowd insights for Cola Beach-2.png` (887 × 1774 board drawn in a phone frame with a status bar "10:24" and "92%"; phone screen about 790 px wide, about 0.46 dp per px).

### Background behind the scrim (superseded)

Behind a dark scrim the board shows an older Quiet Nearby layout: a back chevron in a circle, a "ROVA" wordmark with a hand-drawn wave swash, the title "Quiet Nearby", the subtitle "Less crowded spots close to you", and a rounded card for "Cola Beach" with a heart button, "14 km • Beach" and a "Low crowd" chip. This layout conflicts with the newer `main_screen/Quiet Nearby at Cola Beach-3.png` and `Mountain theme.png`. Rule 2: the newer layout wins. The sheet opens over whatever screen launched it (INV-QN-01 or INV-QN-02). The swash wordmark is a mockup mark (A-BRAND-01). The subtitle "Less crowded spots close to you" and the heart icon (versus bookmark elsewhere) are not used.

### Layout (top to bottom)

1. **Sheet container**: full width, top corners 28 dp, `surface` blush (#F7E8E5), scrim black 40% over the parent. Faint topographic contour lines at the top right. Drag handle 40 × 4 dp, `outline` grey, 10 dp from the top.
2. **Title row**, about 24 dp below the handle, 20 dp inset: "Crowd Insights" (bold about 24 sp espresso). Close button at the right: 40 dp circle, `secondaryContainer` blush (#F1DAD5), `Icons.Outlined.Close` 22 dp espresso.
3. **Place row**, about 18 dp below: place name (bold about 20 sp espresso) and a crowd chip (pill about 102 × 26 dp, pale green #DCE8CC, `Icons.Filled.Groups` 16 dp and "Low crowd" medium about 13 sp green #4E7A3E). Below: "Updated 5 min ago" (regular about 12 sp `onSurfaceVariant`).
4. **Segmented control**, about 20 dp below: about 330 × 38 dp, 19 dp corners, 1 dp `outlineVariant` border. Two equal segments. Selected: `primary` fill (#A9483E), "Today" `onPrimary` ivory, regular about 15 sp. Unselected: transparent, "Tomorrow" espresso.
5. **"Expected crowd"** heading, about 22 dp below (bold about 18 sp espresso).
6. **Bar chart**, about 16 dp below, about 316 × 86 dp plus a 1 dp grey baseline. Six bars, each about 44 dp wide with 8 dp gaps, top corners 8 dp. Axis labels below (regular about 12 sp espresso): "6 AM", "9 AM", "12 PM", "3 PM", "6 PM", "9 PM". Bar colours by level: Low green (#8FA872), Moderate amber (#E3AD5E), High terracotta (#B9665A). Bar heights vary inside a level (the 6 AM bar is shorter than the 9 AM bar, both Low).
7. **Legend**, about 14 dp below, centred: 12 dp rounded squares with "Low", "Moderate", "High" (regular about 13 sp).
8. **Best-time card**, about 18 dp below: about 332 × 68 dp, 20 dp corners, `quietPositiveContainer` sage (#DDE3CF). Left: 42 dp circle (lighter sage) with `Icons.Outlined.CalendarToday` 22 dp dark green. 1 dp vertical divider. Text: "Best time to visit" (semibold about 15 sp espresso) and the window (bold about 22 sp dark green #2F4A2A).
9. **Footnote**, about 12 dp below, centred: "Forecast • estimates may change" (regular about 12 sp `onSurfaceVariant`).

### Strings

| String | Kind | Notes |
|---|---|---|
| "Crowd Insights" | static | Sheet title. |
| "Cola Beach" | server | `name`. |
| "Low crowd" | static label chosen by `crowd.level` | Same casing as INV-QN-02. |
| "Updated 5 min ago" | server value, static template | `crowd.as_of`. |
| "Today" / "Tomorrow" | static | |
| "Expected crowd" | static | |
| "6 AM" … "9 PM" | server | `PredictionResponse.windows[].window_start`, formatted in the destination time zone (`DestinationDetail.opening_hours.timezone`; when null, the device zone; a zone field on the prediction response is requested, CC-11). The number of bars follows the windows returned, not a fixed six. |
| "Low" / "Moderate" / "High" | static | Legend. This is the only reference that shows the "Moderate" label. |
| "Best time to visit" | static | |
| "7:00 – 9:00 AM" | server | `PredictionResponse.best_time.start`–`end`. Card hidden when `best_time` is null. |
| "Forecast • estimates may change" | static | The server also sends `disclaimer` (default "Forecast based on past ROVA contributor patterns; estimates may change."). The drawn footnote is kept; the owner may prefer the server text (A-COPY-07). |

### Monetization resolution

The chart, the Today/Tomorrow control, the best-time card and the footnote are all forecasts ("Expected crowd", "Forecast • estimates may change"). Future crowd predictions are Plus-only (`PlusFeature.CROWD_PREDICTIONS`). The place row with the current crowd chip and "Updated … ago" is current-condition data and stays free.

- Plus user: the full sheet as drawn.
- Free user: the title, place row and current crowd stay. The prediction area is replaced by a compact Plus popup trigger, not a full-screen paywall, opening `PlusUpgradeRoute(feature = "CROWD_PREDICTIONS")`. The locked-state copy and layout for this slot are not drawn here. See `plus.md` for the approved popup and A-COPY-08 for the slot copy.
- The server sends `predictions[]` and the prediction-derived best time only to entitled users. The client never receives and hides them.
- Because the sheet labels the best time as a forecast, the "Best time" values on INV-QN-01 and INV-QN-02 are also predictions. They follow the same rule: shown only when the server sends them. This replaces the open question in INV-QN-01 "Ambiguities" with a server-decided gate (CC-11).

### Components

`RovaBottomSheet` (proposed if not in the registry, Material 3 `ModalBottomSheet` with tokens), `RovaIconCircleButton` (proposed), `RovaCrowdChip`, `RovaSegmentedControl` (proposed), `RovaCrowdForecastChart` (proposed, drawn with Compose Canvas, accessible as a list of "time: level" items), `RovaLegend` (proposed), `RovaHighlightCard` (proposed).

### Colours

Sheet `surface` blush #F7E8E5. Segment selected `primary` #A9483E as drawn (approved Deep terracotta #A9433E). Crowd colours are semantic and theme-independent: `crowdLow` #8FA872 (bars) and #4E7A3E (chip text), `crowdModerate` #E3AD5E, `crowdHigh` #B9665A. Note that the chart's High (#B9665A) is a muted terracotta while the INV-QN-01 meter High is a brighter coral (#E2725B). Use one `crowdHigh` token for both and confirm the value with Lane B (A-BRAND-02 covers token values). Best-time card sage #DDE3CF with text #2F4A2A. Mountain: no reference. Mountain `primary` applies to the selected segment. Crowd colours unchanged.

### Icons

`Close`, `Groups` (filled), `CalendarToday`.

### Interactions

| Element | Action |
|---|---|
| Drag handle, scrim, Close, Back | Dismiss the sheet. |
| Today / Tomorrow | Switch the forecast day. Client-side if both days come in one response, otherwise a fetch per day. |
| Chart bars | No action drawn. Each bar has an accessibility label "{time}, {level}". |
| Locked slot (free user) | → `PlusUpgradeRoute(feature = "CROWD_PREDICTIONS")` |

### Backend fields

Canonical 0.2.0:
- Current crowd (free): `GET /api/v1/crowds/conditions?destination_id=` → `ConditionsResponse {items[CrowdCondition], freshness}`. Use `items[0]` (`status`, `level`, `confidence`, `reason`, `as_of`, `valid_until`). If the sheet opens from INV-QN-02, the cached `DestinationDetail.crowd` is shown first.
- Forecast (Plus): `GET /api/v1/crowds/predictions?destination_id=&day=today|tomorrow` → `PredictionResponse {destination_id, status (predicted | unavailable), reason (insufficient_history | failed_validation | …), method, holdout_accuracy, windows[PredictionWindow {window_start, window_end, level, confidence}], best_time (BestTime {start, end, level} | null), trained_at, disclaimer}`. Free users get `403 plus_required`: that response is the entitlement marker, and the client does not call the endpoint when `GET /entitlements` says `crowd_predictions = false`.
- Today/Tomorrow: one request per day (`day` parameter). `status = unavailable` hides the chart for that day.
- Bar height: there is no relative-intensity field, so bar height follows the level alone (three heights). This does not match the reference, where heights vary inside a level. Requested in CC-11. Do not invent intensities.
- `holdout_accuracy`, `method`, `trained_at` are not drawn and not shown.
- Time zone: see the axis-label row above (CC-11).

### States

| State | Handling |
|---|---|
| Loading (L) | Skeleton place row, segmented control and chart. |
| No forecast for the day (Plus) | Hide the chart and best-time card. Copy gap A-COPY-07. |
| Current crowd unavailable or stale | As INV-QN-02. Never show "Low crowd" for missing data. |
| Offline (O) | Cached current crowd with as-of. Forecast only if cached and still inside its window. Otherwise hide. |
| ER, SX, NC | `RovaStateView` kinds inside the sheet. |

### Not shown

Crowd alert controls ("alert controls", KIRO_LOCAL Quiet Nearby). No reference on this sheet, on INV-QN-01 or on INV-QN-02 shows a control to subscribe to a crowd alert for a place, and the Settings board (`profile-settings.md`, INV-PRF-06) shows none either. Contract: `POST /api/v1/crowd-alerts` with `AlertCreate {destination_id, trigger_level (low = tell me when it becomes quiet | high = warn me when it becomes busy)}`, needs the `crowd_alerts` consent, at most 50 subscriptions, alerts fire at most once per 3 hours on valid current evidence; `GET /crowd-alerts`, `DELETE /crowd-alerts/{alert_id}`. The Android `CrowdAlertSubscription.threshold: CrowdLevel` maps to `trigger_level` (only LOW and HIGH). Not built until a placement is approved (A-INV-13).

---

## INV-QN-04 Wishlist (Saved Places), populated — SUPERSEDED

> **Revised 2026-12-17.** This section was written before the profile board was inventoried. `ROVA_UI/profile boarding/ROVA beach travel app screens-2.png` panel 4 (dated 16:51, newer than this 15:21 reference) draws the populated Wishlist as a two-column grid with a search field under a "WISHLIST" toolbar. Rule 2 (latest approved layout wins): the **build target is INV-PRF-04 in `profile-settings.md`**. The list layout, count line, distance and crowd chips below are not built. The section is kept as a record of the older reference. Its "Backend fields" are corrected to the canonical contract for reference.

Route `WishlistRoute`. Composable `WishlistScreen`. Module `feature/wishlist` (Lane H). Reference: `Quiet Nearby UI/ROVA saved beaches in South Goa-3.png` (1024 × 1536, phone frame with status bar "10:24" and "82%"; phone screen about 735 px wide, about 0.49 dp per px). Dated 2026-12-17 15:21. The empty state is INV-SYS-03 in `system-states.md` (trio board, dated 16:59, newer).

### Header conflict

- This populated reference: centred mark (a terracotta mountain-wave line) above a letter-spaced "R O V A" wordmark in terracotta, then a back arrow, then a large two-colour title "Saved" (espresso) "Places" (`primary`), then "3 places".
- Newer empty-state reference (INV-SYS-03): a toolbar with back arrow and a centred spaced uppercase "WISHLIST", no logo.
- KIRO_LOCAL, NAVIGATION_ROUTES and the Profile menu call the screen "Wishlist".

Resolution: one screen with one header in both states. Rule 2 (newest wins) gives the "WISHLIST" toolbar, which both INV-SYS-03 (16:59) and INV-PRF-04 (16:51) draw. The populated layout is INV-PRF-04 (grid), not the list below. "Saved Places" is not used. The centred mark and spaced wordmark are mockup marks (A-BRAND-01).

### Layout (top to bottom, list part)

1. **Count line**: "3 places" (regular about 15 sp `onSurfaceVariant` #7A6A64), 22 dp inset, about 8 dp below the title area.
2. **First item, large card**, about 16 dp below: about 345 × 240 dp, 28 dp corners, `surface` 60%, 1 dp white border.
   - Photo on top, about 345 × 160 dp. Organic shape: a wavy top edge that rises toward the right and a wavy bottom edge.
   - Name: bold about 20 sp espresso, 16 dp inset.
   - Region: regular about 14 sp `onSurfaceVariant`.
   - Meta row: `Icons.Filled.LocationOn` 16 dp `primary`, "12.4 km away" (regular about 14 sp espresso), then a crowd chip.
   - Bookmark at the top right of the text area: `Icons.Filled.Bookmark` 26 dp `primary`.
3. **Following items, compact cards**, 12 dp gap: about 345 × 110 dp, 28 dp corners, same card style.
   - Photo at the left, about 125 × 100 dp, 20 dp corners, 6 dp inset.
   - Text column, 12 dp from the photo: name (bold about 18 sp), region (regular about 14 sp grey), distance row ("8.7 km away"), crowd chip on its own line.
   - Filled bookmark at the top right.
4. Faint topographic contour lines decorate the top right and bottom of the background.

No bottom navigation is drawn. Wishlist is reached from Profile and Quiet Nearby (NAVIGATION_ROUTES), so it is an inner screen.

The first card is larger than the rest. The reference does not say why (most recently saved, nearest, or simply the first). Interim: the first item in the server order uses the large card. A-INV-14.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Saved" / "Places" | not used | Replaced by "Wishlist" (see header conflict). |
| "3 places" | server value, static template | `total_count` (or list size). Template "{n} places". Singular "1 place" is not shown (A-COPY-07). |
| "Cola Beach", "Palolem Beach", "Agonda Beach" | server | `destination.name`. |
| "South Goa, India" | server | `destination.place.name` + country. |
| "12.4 km away" | server value, static template | `distance_m` (the wishlist summary carries it only if the server computed it from a supplied point; `/wishlist` takes none, so it is normally null). Template "{d} km away". |
| "Low crowd" / "High crowd" | static label chosen by `crowd.level` | Sentence case here and on INV-QN-02/03. "High Crowd" on INV-QN-01 is the outlier. |

### Components

`RovaToolbar`, `RovaWishlistFeatureCard` (proposed, large), `RovaWishlistRowCard` (proposed, compact), `RovaCrowdChip`. Reuse `RovaPlaceMiniCard` parts where possible.

### Colours

`primary` for the bookmark and pin. Crowd chips: Low `crowdLowContainer` #DCE8CC with #4E7A3E content; High `crowdHighContainer` blush #F6D9D3 with #B9483E content. Cards `surface` 60% over the blush background #F6E6E3. Mountain: no reference. Apply Mountain tokens. Crowd chips unchanged.

### Icons

`ArrowBack` (auto-mirrored), `LocationOn` (filled), `Bookmark` (filled), `Groups` (filled, in chips).

### Interactions

| Element | Action |
|---|---|
| Card | → `DestinationRoute(destination.id)` |
| Filled bookmark | Remove from wishlist. Optimistic removal with an undo snackbar is a common pattern but undo copy is not drawn (A-COPY-07). Interim: remove immediately and keep the row with `pendingSync` until the server confirms. |
| Back | Pop. |

### Backend fields

Canonical 0.2.0 (same for INV-PRF-04): `GET /api/v1/wishlist?since=&limit=&cursor=` → `WishlistPage {items[WishlistEntry {destination_id, saved, updated_at, destination (DestinationSummary | null for tombstones)}], next_cursor, sync_token}`. There is no `total_count`: a "{n} places" count can only come from the fully synced local list. `PUT /api/v1/wishlist/{destination_id}` (idempotent save), `DELETE /api/v1/wishlist/{destination_id}` (leaves a sync tombstone). Client keeps `pendingSync` per item (`WishlistItem.pendingSync`).

### States

| State | Handling |
|---|---|
| Populated | as drawn |
| Empty (E) | INV-SYS-03 |
| Loading (L) | Skeleton cards (INV-SYS-02). |
| Offline (O) | Cached list, crowd chips marked with as-of or hidden when stale, pending changes kept with `pendingSync`. |
| Pending sync | Not drawn. A small sync indicator is needed (copy gap A-COPY-07). |
| Session expired (SX) | Wishlist needs an account. `RovaStateView(SESSION_EXPIRED)`. |
| ER, NC | `RovaStateView` kinds. |

---

## INV-QN-05 Route preview

**No route exists.** Proposed `RoutePreviewRoute(destinationId: String, mode: String = "drive")` owned by `feature/destination` (see SCREEN_INVENTORY "Proposed route changes"). Composable `RoutePreviewScreen`. Reference: `Quiet Nearby UI/ROVA route to Cola Beach-1.png` (887 × 1774 board in a phone frame, status bar "10:24" and "84%"; about 0.46 dp per px). Dated 2026-12-17 15:21.

### Scope check

KIRO_LOCAL lists "navigation action" under Destinations and says: "Do not claim offline turn-by-turn routing unless real routing data and a verified local routing engine are available." This screen is an online route preview that hands off to an external navigation app. It is not turn-by-turn guidance, not GPS breadcrumbs and not off-route alerts, so it is not on the excluded list. It needs a real routing data source, which does not exist in the contract (A-INV-15, CC-13). Until that exists, the Navigate buttons on INV-QN-01 and INV-QN-02 open the external navigation intent directly and this screen is not reachable.

### Layout (top to bottom)

1. **Brand header**, about 70 dp tall, `background` blush: a centred mark (two terracotta mountain-wave lines) above a bold "ROVA" wordmark in terracotta. Mockup mark (A-BRAND-01). The bottom edge of the header is a soft wave over the map.
2. **Map**, full width, from under the header to about 60% of the screen. MapLibre map with:
   - Back button at the top left, 16 dp inset: 44 dp circle, `surface` fill with soft shadow, `Icons.AutoMirrored.Outlined.ArrowBack` 22 dp espresso.
   - User location: the standard blue location dot (#1A73E8 with white ring and a 30% halo), shown only with location permission.
   - Route polyline, about 4 dp, `primary` terracotta (#A9433E), rounded caps.
   - Destination pin: `primary` teardrop pin with a white centre, about 32 dp, with a label below (bold about 12 sp espresso).
   - Base map labels ("Canacona", "Agonda Beach", "Palolem Beach", "Goa") come from the map style. They are not app strings.
3. **Route sheet**, persistent bottom sheet, wavy top edge, `surface` blush (#F6E6E3), topographic lines at the right. Drag handle 40 × 4 dp `primary` 40%.
   - Title row, about 24 dp below the handle, 20 dp inset: "Route to Cola Beach" (bold about 22 sp espresso). `Icons.Outlined.Close` 24 dp at the right.
   - Mode chips, about 18 dp below: "Drive" selected (about 112 × 34 dp, 17 dp corners, `primary` fill, `Icons.Filled.DirectionsCar` 20 dp and label semibold about 15 sp `onPrimary`). "Walk" unselected (about 104 × 34 dp, 1 dp `outlineVariant`, `Icons.AutoMirrored.Filled.DirectionsWalk` and label espresso).
   - Duration: "24 min" (bold about 36 sp espresso), about 16 dp below.
   - Detail line: "12.4 km • Via main road" (regular about 15 sp espresso).
   - Stops, about 20 dp below: a 12 dp blue dot with "Your location" (regular about 16 sp), a vertical dotted connector (3 `primary` 40% dots), a `primary` pin with the destination name.
   - Crowd chip, about 16 dp below: pill about 222 × 30 dp, sage container (#DDE3CF), `Icons.Filled.Groups` 18 dp and "Low crowd at destination" (regular about 14 sp dark green).
   - Primary button, about 18 dp below, 16 dp inset: full width, 48 dp tall, 24 dp corners, `primary` fill, `Icons.Filled.NearMe` 22 dp and "Start navigation" (semibold about 17 sp `onPrimary`).

### Strings

| String | Kind | Notes |
|---|---|---|
| "Route to Cola Beach" | static template, server value | "Route to {name}". |
| "Drive" / "Walk" | static | Modes shown only when the routing source supports them. |
| "24 min" | server | `duration_minutes`. |
| "12.4 km" | server | `distance_m` from the proposed route response (CC-13). |
| "Via main road" | server | Route summary from the routing provider. Hidden when absent. |
| "Your location" | static | Shown only with a permitted device location. A manual area has no origin, so the screen needs a device location. |
| "Cola Beach" | server | Destination name. |
| "Low crowd at destination" | static template chosen by `crowd.level` | Only the LOW form is drawn. Other levels and the unavailable case lack copy (A-COPY-07). |
| "Start navigation" | static | |

### Interactions

| Element | Action |
|---|---|
| Back, Close | Pop. |
| Drive / Walk | Re-fetch the route for the mode. |
| Start navigation | External navigation intent (Google Maps `google.navigation:` or a generic `geo:` intent) for the chosen mode. ROVA does not guide in-app. |
| Map | Pan and zoom. No other action drawn. |

### Backend fields (CC-13)

Canonical 0.2.0 has **no routing endpoint**. It has `DestinationDetail.navigation {destination, geo_uri, offline_routing_available: false}` for handing off to an installed navigation app, and `OfflinePolicy.offline_routing = false` on map packages. The proposal stays with Kiro Cloud (CC-13): `GET /api/v1/destinations/{id}/route?from_lat=&from_lon=&mode=drive|walk` → `mode`, `duration_minutes`, `distance_m`, `summary?`, `polyline` (encoded), `bounds` (BBox), `provider_attribution`, `as_of`. Plus the destination `crowd` for the chip. Routing provider attribution must be displayed on the map. The reference shows none. Until it exists, the Navigate buttons fire `navigation.geo_uri` directly and this screen is not registered.

### States

Loading (route line pending, skeleton duration), no route found, location permission denied (screen not offered, Navigate opens the external intent with the destination only), offline (screen not offered: KIRO_LOCAL forbids claiming offline routing), error. None of these is drawn. Copy gaps A-COPY-07.

### Mountain notes

No Mountain reference. Apply Mountain `primary` to the route line, pin, selected mode chip and button. Keep the blue location dot (platform convention) and the crowd chip colours.

---

## INV-QN-06 Crowd map (map discovery)

Route `MapDiscoveryRoute(focusDestinationId: String? = null, regionId: String? = null)`. Composable `MapDiscoveryScreen`. Module `feature/destination` (per NAVIGATION_ROUTES; Quiet Nearby layers and View on Map both open it). Reference: `Quiet Nearby UI/ROVA South Goa crowd map-1.png` (1024 × 1536, about 0.58 dp per px). Dated 2026-12-17 15:17.

### Layout (top to bottom)

1. **Brand row**: the angular terracotta mark and "ROVA" (bold espresso), as on INV-QN-02. Mockup mark (A-BRAND-01).
2. **Toolbar row**, about 10 dp below, 52 dp tall: `Icons.AutoMirrored.Outlined.ArrowBackIos` (thin chevron) 22 dp `primary`, then the two-colour title "Crowd" (espresso) "Map" (`primary`), bold about 26 sp. Right: 44 dp rounded-square button (14 dp corners, `surface`, soft shadow) with `Icons.Outlined.GpsFixed` 24 dp espresso.
3. **Map**, full width, from about 8 dp below the toolbar to the bottom card. The top edge is a soft wave. MapLibre with:
   - "Near you" chip at the top left, 16 dp inset: pill about 108 × 36 dp, `surface` 85%, soft shadow, `Icons.Filled.LocationOn` 20 dp dark green (#3E5A2E) and "Near you" (medium about 15 sp dark green).
   - **Anonymous aggregate heat layer**: soft radial blobs coloured by level, High coral-red (#E0675A), Moderate amber (#F2C66B), Low green (#9CC27A), about 40–50% opacity. Rendered from `CrowdHeatCell` (centre, radius, level). Never individual positions (KIRO_LOCAL "Anonymous aggregate map layer only").
   - Place pins: 28 dp teardrop outline pins coloured by the place's crowd level (High `primary` terracotta, Low green #5E7F3A) with a white centre, and a label pill to the right (`surface` 90%, 14 dp corners, semibold about 14 sp espresso).
   - User location: standard blue dot (#1A73E8, white ring), only with permission.
   - Base-map labels ("South Goa", "Cotigao Wildlife Sanctuary", "Canacona", "Arabian Sea") come from the map style.
   - Legend card at the bottom left, 12 dp inset: about 88 × 70 dp, 16 dp corners, `surface` 90%: 12 dp dots with "Low", "Moderate", "High" (regular about 14 sp).
   - Right column, 12 dp inset, above the bottom card: two 44 dp rounded-square buttons (14 dp corners, `surface`, soft shadow), `Icons.Outlined.Layers` (`primary`) and `Icons.Outlined.GpsFixed` (espresso), 10 dp apart.
4. **Selected place card**, pinned to the bottom, wavy top edge, `surface` blush, about 130 dp tall:
   - Photo at the left, about 112 × 108 dp, 20 dp corners, 2 dp white border.
   - Name: bold about 20 sp espresso.
   - Crowd chip: pill about 104 × 28 dp, pale green, a 10 dp solid green dot and "Low crowd" (medium about 14 sp green). This chip uses a dot where the other screens use a people icon.
   - Distance row: `Icons.Outlined.Route` 20 dp `primary` and "12.4 km away" (regular about 14 sp). This drawing settles the two-loop glyph from INV-QN-01 as a route icon for distances.
   - 1 dp vertical divider, then "View details" (medium about 15 sp `primary`, two lines) and `Icons.AutoMirrored.Outlined.ArrowForward` 20 dp `primary`.

No bottom navigation is drawn.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Crowd" / "Map" | static | Title. |
| "Near you" | static | Shown when the map is centred on a permitted device location. For a manual area the chip shows the area name (server) instead. That variant is not drawn. |
| "Low" / "Moderate" / "High" | static | Legend. |
| "Palolem Beach", "Agonda Beach", "Cola Beach" | server | Pin labels. |
| "Low crowd" | static label chosen by `crowd.level` | |
| "12.4 km away" | server value, static template | |
| "View details" | static | |

### Interactions

| Element | Action |
|---|---|
| Back | Pop. |
| Locate buttons (toolbar and map) | Recentre on the device location. Ask for permission if not granted. The reference draws two identical controls. Interim: keep only the map button and drop the toolbar one, because two controls with one action are duplicates. Owner to confirm (A-INV-12). |
| Layers | Opens a layer choice. Options are not drawn. Interim: toggle the crowd heat layer on and off. Advanced 3D terrain is Plus-only and is not offered here without an approved design. |
| Near you chip | Not drawn as interactive. Interim: opens `SearchRoute(purpose = "area")` to choose an area. A-INV-12. |
| Pin | Select the place and show it in the bottom card. |
| View details or card | → `DestinationRoute(id)` |
| Map pan and zoom | Re-query pins and heat cells for the visible bounds (debounced). |

### Backend fields

Canonical 0.2.0 (two public requests, debounced on pan and zoom):
- Heat layer: `GET /api/v1/crowds/heatmap?bbox=min_lon,min_lat,max_lon,max_lat` → `HeatmapResponse {cells[HeatCell {destination_id, location (GeoPoint), level (low | moderate | high), status (observed | estimated), confidence}], freshness}`. Cells are venue-level aggregates at a destination's point, with no radius: the blob radius is a client rendering choice that scales with zoom and must not suggest a measured area. `estimated` cells may be drawn lighter than `observed` (Lane B, not drawn). The Android model `CrowdHeatCell(center, radiusMeters, …)` must map `radiusMeters` from the zoom level, not from data (Lane C).
- Pins and the bottom card: `GET /api/v1/destinations?lat=&lon=&radius_m=&limit=&cursor=` (nearest first, map centre as the point) → `DestinationPage {items[DestinationSummary {id, name, location, place, distance_m, primary_photo, crowd}], next_cursor, freshness}`. There is no bbox parameter for destinations: use the map centre and a radius covering the viewport (max 50,000 m).
- "12.4 km away" uses `distance_m` only when the request point is the permitted device location; with a map-centre point the distance is not the user's distance and is hidden.
- `regionId` route argument: a `PlaceRef` id from the area picker. The map centres on that place; the contract has no place-bounds endpoint other than map regions, so the client centres on `SearchResult.location` (CC-11).
- Map tile attribution must be visible (MapLibre attribution control).

### States

| State | Handling |
|---|---|
| Loading | Map renders, pins and heat show a light progress indicator. |
| No crowd data in view | Pins without level colour, legend hidden. Must not look like Low. Copy gap A-COPY-07. |
| Stale cells | Hide or fade with an as-of note. Copy gap A-COPY-07. |
| Offline | Installed offline package base map if one covers the view, no heat layer, cached pins marked with as-of. Otherwise `RovaStateView(OFFLINE)`. |
| Permission denied | No blue dot, no "Near you". Centre on `regionId` or the chosen area. Never assume a location. |
| ER | Snackbar over the map. |

### Mountain notes

No Mountain reference. Mountain `primary` for the title accent, layers icon and "View details". Heat, pin and legend colours are crowd semantics and do not change.

---

## Discrepancies across this area

| Topic | References | Resolution |
|---|---|---|
| Mockup marks and wordmarks ("Rove", angular "M", mountain-wave mark, swash wordmark, spaced "R O V A") | all seven | `RovaBrandLockup` only. A-BRAND-01. |
| "Simulated" label | INV-QN-01 Beach and Mountain | Removed. |
| Crowd label casing ("High Crowd" vs "Low crowd", "High crowd") | INV-QN-01 vs INV-QN-02/03/04/06 | Sentence case is drawn on five screens. Owner to confirm (A-COPY-07). |
| "View on Map" vs "View on map" | INV-QN-01 vs INV-QN-02 | Owner to pick one (A-COPY-07). |
| Crowd chip icon (people icon vs dot) | INV-QN-02/03/04 vs INV-QN-06 | Use `Groups` everywhere except the map card, which draws a dot. Lane B to confirm one chip (A-INV-12). |
| Save icon (bookmark vs heart) | all vs superseded crowd-insights background | Bookmark. |
| Inner-screen header (lockup row, centred wordmark, plain toolbar) | INV-QN-02/06, INV-QN-04/05, INV-SYS | Each screen follows its reference; owner to confirm one pattern (A-INV-14). |
| Wishlist title ("Saved Places" vs "WISHLIST") | INV-QN-04 vs INV-SYS-03 and INV-PRF-04 | "WISHLIST" toolbar (newer references and KIRO_LOCAL). |
| Wishlist populated layout (list with distance and crowd chips vs two-column grid with search) | INV-QN-04 (15:21) vs INV-PRF-04 (16:51) | Grid (INV-PRF-04) wins under rule 2. INV-QN-04 not built. |
| Fields the earlier drafts assumed (percentages, travel time, free best time, reference place, relative reduction) | all screens here | Replaced by canonical 0.2.0 fields; see "Canonical contract mapping" at the top. CC-11. |
| Older Quiet Nearby layout behind the crowd insights sheet | INV-QN-03 | Superseded by INV-QN-01. |
| Best time and hourly forecast as Plus-only predictions | INV-QN-01/02/03 | Server sends them only to entitled users. CC-11. |
| Freshness, confidence, insufficient evidence, stale | required by KIRO_LOCAL; only "Updated 5 min ago" drawn | Copy and layout gaps (A-COPY-07). |
| Crowd alert controls | required by KIRO_LOCAL; not drawn in this area | A-INV-13. |
| Route preview has no route or routing source | INV-QN-05 | Proposed `RoutePreviewRoute`. A-INV-15, CC-13. |
| `crowdHigh` value (#E2725B meter vs #B9665A chart vs #E0675A heat) | INV-QN-01/03/06 | One semantic token. Lane B (A-BRAND-02). |
| Photo attribution | not drawn anywhere | Required. A-INV-04. |
