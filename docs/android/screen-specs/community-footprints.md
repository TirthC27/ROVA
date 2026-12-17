# Screen spec: Community Footprints, leaving a footprint, points wallet

Owner module: `feature/footprints` (Lane F). My Footprints (Profile) is in `profile-settings.md` (INV-PRF-03) and uses the same module. Points come from `GET /creators/rewards` (Lane C client).

Inventory IDs:
- INV-FP-01 Community Footprints feed
- INV-FP-02 Leave a footprint
- INV-FP-03 Footprint details
- INV-FP-04 FP Wallet (points wallet)
- INV-FP-05 Rewards (redemption catalogue): **not built** (B-20)

References (all dated 2026-12-17 01:01; small boards about 340–348 × 794 px; the phone screen is about 320 px wide, about 1.12 dp per px at 360 dp; a mockup status-bar area is shown without text):
- `ROVA_UI/community footprints/ROVA_01_Community_Footprints.png`
- `ROVA_UI/community footprints/ROVA_02_Leave_a_Footprint.png`
- `ROVA_UI/community footprints/ROVA_03_Footprint_Details.png`
- `ROVA_UI/community footprints/ROVA_04_FP_Wallet.png`
- `ROVA_UI/community footprints/ROVA_05_Rewards.png`

Governing text:
- KIRO_LOCAL: Explore includes "community footprints". Free: "profile, wishlist and footprints". Creator rules: "1 point per qualifying footprint, 10 per verified referral." "Prevent duplicates, fraud and self-referral abuse; support legitimate reversals and audit history." Profile: "verified footprint credit".
- Contract: community footprints are anonymous ("no author identity, and only the visit date (not time) is exposed"). Leaving a footprint is a location-verified check-in. Sharing to the community needs `community_sharing` consent and a verified location.
- Backend conflicts: B-14 (who earns footprint points; default `creators_only`), B-19 (+50/+5/+1 FP in the wallet mockup; implemented 1 and 10), B-20 (redemption catalogue not built), B-24 ("Simulated" badge).

Typography: geometric sans (as the main-screen references). Every place, photo, count, balance and time on these boards is mockup data (rule 6). "Cabo de Rama Trail" is mockup data; the destination catalogue must not introduce trail listings (CC-09).

## Shared chrome on all five boards

Every board repeats the **main header** (INV-NAV-01): angular "M" mark + "Rove", a red monospace "Simulated" label, a 40 dp bell in a rounded square and a 40 dp avatar (mountain photo). INV-FP-02 to INV-FP-05 add a back arrow on its own row below the header, about 16 dp inset.

Resolution:
- Mark and "Rove": canonical `RovaBrandLockup` (A-BRAND-01, rule 5). "Simulated": removed (B-24).
- INV-FP-01 opens from the Explore card and has no back arrow in the reference, but no bottom navigation either. It is an inner screen, so it gets a back arrow like INV-FP-02 to 04 (Back must work). The header with bell and avatar on inner screens differs from the other inner-screen references (A-INV-14). Interim: keep the header as drawn on these screens (bell → `NotificationsRoute`, avatar → `ProfileRoute`), with the back row below it.
- Decorative snowy-peak illustration bleeding off the top right on every board, plus 6 × 6 dot grids. No asset exists (A-INV-04). Beach boards using a snowy peak is a mockup artefact; Lane B may drop it in Beach.

Shared colours (Beach as drawn): background blush gradient #F8E7E4 → #F4DEDA; primary coral-terracotta #C0504A (buttons use a vertical gradient #C9574F → #B4463F; approved token: Deep terracotta #A9433E, Lane B decides whether the gradient is kept, A-BRAND-02); text espresso #2A1A14; cards white 55–65% with a 1 dp white border; verified green #6E9A4E (check) and #3E6B3A (text).

Mountain (no reference for any board): Mountain `background` #EEF1ED, `primary` #25493F for titles, buttons and selected tabs; verified green stays semantic (success). Shapes and spacing unchanged.

---

## INV-FP-01 Community Footprints feed

Route `CommunityFootprintsRoute`. Composable `CommunityFootprintsScreen`. Public (leaving a footprint needs an account).

### Layout (top to bottom)

1. Main header (see shared chrome) plus back arrow row.
2. **Title**, about 24 dp below the header, 18 dp inset: "Community" espresso and "Footprints" `primary`, bold sans about 26 sp, one line.
3. **Subtitle**, 6 dp below, two lines, regular about 14 sp espresso.
4. **Points chip**, 12 dp below: pill about 170 × 42 dp, white 55% fill, 1 dp white border, soft shadow. Footprints glyph 24 dp `primary`, 8 dp gap, balance + " FP" (bold about 16 sp espresso), `Icons.AutoMirrored.Filled.KeyboardArrowRight` 20 dp `primary`.
5. **Area selector card**, 14 dp below: about 327 × 54 dp, 20 dp corners, white 55%, 1 dp white border. `Icons.Filled.LocationOn` 24 dp `primary`; area name (bold about 17 sp) and parent line (regular about 12 sp) stacked; `Icons.Filled.KeyboardArrowDown` 24 dp at the right.
6. **Sort tabs**, 16 dp below: three pills about 103 × 34 dp with 8 dp gaps. Selected: `primary` fill, label `onPrimary` ivory medium about 14 sp. Unselected: white 55% fill, 1 dp `outlineVariant`, label espresso.
7. **Featured footprint card** (first item), 14 dp below: about 327 dp wide.
   - Photo, about 327 × 197 dp. Organic shape: the top edge rises in a wave from the left to a raised right section (as INV-QN-01 hero), 24 dp bottom corners.
   - Top-left chip, 12 dp inset: white 85% pill about 120 × 28 dp, `Icons.Filled.CheckCircle` 18 dp green #6E9A4E and "Verified report" (medium about 13 sp espresso).
   - Top-right, inside the raised section: 36 dp glass square button (10 dp corners, black 20%, 1 dp white 50% border), `Icons.Outlined.BookmarkBorder` 20 dp white.
   - Bottom-left on the photo, 14 dp inset: destination name, white bold about 22 sp, over a dark bottom gradient.
   - Below the photo, 10 dp: review text, regular about 14 sp espresso, up to two lines.
   - 10 dp below: two reaction pills side by side, each about 160 × 42 dp, 21 dp corners, white 55%, 1 dp white border. Left: footprints glyph 22 dp `primary`, "Same experience" (medium about 13 sp), count (bold about 15 sp). Right: `Icons.Outlined.ThumbUp` 22 dp `primary`, "Helpful", count.
8. **Compact footprint rows** (following items), 14 dp below, 12 dp apart: about 327 × 108 dp, 20 dp corners, white 55%, 1 dp white border.
   - Thumbnail at the left, about 95 × 92 dp, 16 dp corners, 8 dp inset.
   - Text column: destination name (bold about 16 sp), review (regular about 13 sp, two lines), and a verified row (`Icons.Filled.CheckCircle` 16 dp green and "Verified report", regular about 13 sp green #3E6B3A).
   - Arrow button at the right: 36 dp circle, pale sage fill (#DCE6C8), `Icons.AutoMirrored.Filled.ArrowForward` 18 dp green.
9. **"Leave footprint" button**, pinned to the bottom above the navigation bar inset, 16 dp side inset: full-width pill about 315 × 52 dp, `primary` gradient, white footprints glyph 26 dp and "Leave footprint" (semibold about 18 sp `onPrimary`). The list scrolls behind it with bottom padding.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Community" / "Footprints" | static | Two-colour title |
| "Real travel experiences from the Rove community." | static, **corrected** | "Real travel experiences from the ROVA community." (rule 5) |
| "104,250 FP" | server value, static suffix | `Rewards.points_balance` + " FP". Shown only when signed in. The value is illustrative (B-19). "FP" naming conflicts with "ROVA Points" on Explore (A-COPY-12). |
| "South Goa" / "Goa, India" | server | `PlaceRef.name` and `admin_name` + country name from `country_code` |
| "Nearby" / "Recent" / "Discoveries" | static | Map to `sort = nearby`, `recent`, `discoveries` (contract enum, exact match) |
| "Verified report" | static | Shown when `CommunityFootprint.verified` is true |
| "Cola Beach", "Cabo de Rama Trail" | server | `destination.name` |
| "Peaceful at sunset. Rough approach road." / "Scenic coastal trail with cliff views." | server | `review` (max 200 chars) |
| "Same experience" / "Helpful" | static | Reaction labels (contract kinds `same_experience`, `helpful`) |
| "24" / "38" | server | `same_experience_count`, `helpful_count` |
| "Leave footprint" | static | |
| "Simulated" | removed | B-24 |

Not drawn and needed (A-COPY-11): empty feed, unverified footprint label (contract allows `verified = false`), reaction failure, sign-in required for reactions, "Nearby" without location.

### Components

`RovaMainHeader`, `RovaToolbar` back row, `RovaPointsChip` (proposed, shared with INV-EXP-01 chips), `RovaAreaSelector` (card variant, shared with INV-LA-01), `RovaSegmentedPills` (proposed; three pills, single select), `RovaOrganicHeroCard` (shared with INV-QN-01/02), `RovaGlassIconButton`, `RovaVerifiedChip` (proposed), `RovaReactionPill` (proposed, toggle with count), `RovaFootprintRowCard` (proposed), `RovaPrimaryButton` (pinned, with leading icon).

### Icons

Footprints glyph: no Material Icons match; Material Symbols "footprint" (also on INV-EXP-01). `KeyboardArrowRight`, `LocationOn` (filled), `KeyboardArrowDown`, `CheckCircle` (filled), `BookmarkBorder` / `Bookmark`, `ThumbUp` (outlined; filled when selected), `ArrowForward` (auto-mirrored).

### Interactions and routes

| Element | Action | Target |
|---|---|---|
| Back | Pop | previous (Explore) |
| Bell / avatar | Open | `NotificationsRoute` / `ProfileRoute` |
| Points chip | Open the wallet. Needs an account. | `PointsWalletRoute` |
| Area selector | Choose an area | `SearchRoute(purpose = "area")`, result sets `place_id` |
| Sort tabs | Reload with `sort`. "Nearby" needs `lat`/`lon` from a permitted device location; without it, the Nearby tab orders by the chosen place (server default) or shows the PD state. | n/a |
| Featured card / compact row / arrow | Open the footprint | `CommunityFootprintDetailRoute(footprintId)` (item passed from the list cache, CC-15) |
| Bookmark on the featured card | Wishlist toggle for `destination.id` (`PUT`/`DELETE /wishlist/{destination_id}`). Interpretation: the bookmark saves the place, as on every other card. Needs an account. A-INV-19. | n/a |
| Same experience / Helpful | Toggle the reaction: `PUT` or `DELETE /footprints/{footprint_id}/reactions/{kind}` → `ReactionCounts`. Optimistic. Needs an account. Own footprint: `403 cannot_react_own`, so disable. | n/a |
| Leave footprint | Needs an account | `LeaveFootprintRoute(destinationId = null)` |

### Contract data

`GET /api/v1/footprints/community` (`public+`): `lat`, `lon`, `place_id`, `destination_id`, `radius_m` (default 25,000), `sort` (`nearby` | `recent` | `discoveries`, default `recent`), `limit`, `cursor` → `CommunityFootprintPage {items[CommunityFootprint], next_cursor, freshness}`.

`CommunityFootprint`: `id`, `destination` (`DestinationSummary`: `id`, `name`, `place`, `primary_photo`, `location`, `crowd`), `experience_tags[]`, `review`, `photo_url` (null until B-18), `verified`, `visited_on` (date), `same_experience_count`, `helpful_count`, `my_reactions[]`.

Photo source: `photo_url` when present; otherwise `destination.primary_photo` (a licensed destination photo with `attribution`, labelled with the destination's name, so it depicts the place it names). Otherwise `PhotoUnavailable`.

Points chip: `GET /api/v1/creators/rewards` → `Rewards.points_balance` (user). Under the default B-14 scope, non-creators earn no footprint points, so most users see 0. Lane F shows the chip only when signed in; whether to hide it for users who cannot earn points is an owner decision (A-INV-19).

Experience tags are not drawn on the feed.

### States

| State | Handling |
|---|---|
| Loading | Skeleton featured card and rows |
| Empty | `RovaStateView(EMPTY)`, copy missing (A-COPY-11) |
| No area and no location | INV-SYS-05 with "Choose area" |
| Nearby without location permission | PD state on that tab only |
| Offline | Cached page with as-of banner; reactions disabled |
| Stale | Banner after `freshness.stale_after` |
| Signed out | Feed loads; points chip hidden; reactions and Leave footprint route to `SignInRoute` |
| Error | INV-SYS-06 |

---

## INV-FP-02 Leave a footprint

Route `LeaveFootprintRoute(destinationId: String? = null)`. Composable `LeaveFootprintScreen`. Account.

### Layout (top to bottom)

1. Main header and back row (shared chrome).
2. **Title**: "Leave a" espresso and "footprint" `primary`, bold about 26 sp. **Subtitle**: two lines, regular about 14 sp.
3. **Location card**, 14 dp below: about 327 × 98 dp, 20 dp corners, white 60%, 1 dp white border.
   - Top-left chip row: `Icons.Filled.CheckCircle` 18 dp green and "Verified location" (medium about 13 sp, green #3E6B3A).
   - `Icons.Filled.LocationOn` 22 dp `primary`, destination name (bold about 18 sp), parent line (regular about 12 sp).
   - Thumbnail at the right, about 92 × 80 dp, 16 dp corners.
4. **"Your experience"** section, 16 dp below: footprints glyph 22 dp `primary` and the heading (bold about 17 sp).
   - Two-column grid of six toggle chips, 8 dp gutter, 8 dp row gap. Each chip about 158 × 40 dp, 14 dp corners. Unselected: white 55% fill, 1 dp `outlineVariant`, an empty 18 dp circle (1.5 dp espresso outline), label regular about 14 sp. Selected: blush fill (#F6D6D2), filled 18 dp `primary` circle with a white check.
5. **"Add a short review (optional)"**, 14 dp below: footprints glyph 20 dp, heading bold about 15 sp with "(optional)" in regular.
   - Text area, about 327 × 72 dp, 16 dp corners, white 55%, 1 dp `outlineVariant`, placeholder two lines (regular about 13 sp `onSurfaceVariant`), counter "0 / 200" at the bottom right (regular about 12 sp).
6. **"Add a photo (optional)"**, 14 dp below: heading as above.
   - Two tiles, about 145 × 98 dp each, 16 dp corners, 12 dp gap. Left: selected photo with a 22 dp white circle × button at the top right. Right: dashed 1.5 dp `primary` 40% outline, `Icons.Filled.Add` 28 dp `primary`, "Add photo" (regular about 13 sp).
7. **"Submit footprint" button**, pinned to the bottom: same style as "Leave footprint" (INV-FP-01), white footprints glyph and label.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Leave a" / "footprint" | static | Two-colour title |
| "Share your travel experience and help fellow travellers." | static | |
| "Verified location" | static | See verification below |
| "Cola Beach" / "South Goa, Goa, India" | server | `DestinationSummary.name`, `place.name`, `place.admin_name`, country |
| "Your experience" | static | |
| "Peaceful", "Hidden gem", "Worth visiting", "Overcrowded", "Difficult to reach", "Beautiful views" | static | Exactly the contract `experience_tags` enum: `peaceful`, `hidden_gem`, `worth_visiting`, `overcrowded`, `difficult_to_reach`, `beautiful_views`, in this order (row-major: left column first). |
| "Add a short review" + " (optional)" | static | |
| "Share a few lines about your experience... (e.g. crowd, access, best time, tips)" | static | Placeholder. The reference uses three dots; keep as drawn or use an ellipsis character (Lane F, typography only). |
| "0 / 200" | computed, static template | "{n} / 200". 200 matches `FootprintCreate.review` `maxLength`. |
| "Add a photo" + " (optional)" | static | Hidden until photo uploads exist (B-18, see below) |
| "Add photo" | static | Hidden with the section |
| "Submit footprint" | static | |

### Verification, consent and photo (resolution)

- `POST /footprints` needs `current_lat`, `current_lon`, `accuracy_m` (≤ 200 m) and `observed_at` (fix at most 30 minutes old). The server decides `location_verified`. The client cannot know the destination geofence before submitting.
  - Interim (A-INV-19): the location card shows the destination without the "Verified location" chip before submission. After submission, the response `Footprint.location_verified` decides the confirmation. A pre-check endpoint or the geofence radius is requested in CC-15.
- Destination choice: with `destinationId`, load it (`GET /destinations/{id}`). Without it, take a fresh device fix and call `GET /destinations?lat=&lon=&radius_m=` (nearest first); show the nearest as the default and let the user change it. The change control is not drawn (A-INV-19). Never assume a location: with permission denied, show the PD state; a footprint cannot be left without a device fix.
- Sharing with the community: `FootprintCreate.share_with_community` defaults to false and needs the `community_sharing` consent (`PUT /me/consents/community_sharing`) and a verified location. The reference shows no toggle and no consent. A footprint submitted from this screen is private until an approved share control and consent copy exist (A-INV-19, A-COPY-11). Private footprints still earn points if they qualify (server rule).
- Photo: `FootprintCreate` has no photo field; uploads are blocked (B-18). The "Add a photo (optional)" section is **not shown** until the contract supports it (deletion-only interim).
- Duplicate submission: send an `Idempotency-Key` per draft so retries do not create two footprints (KIRO_LOCAL: prevent duplicates).

### Components

`RovaToolbar` back row, `RovaLocationCard` (proposed: verified chip, place, thumbnail), `RovaToggleChip` (proposed, checkbox semantics `Role.Checkbox`), `RovaTextArea` with counter (proposed), `RovaPhotoTile` (proposed, unused until B-18), `RovaPrimaryButton`.

### Icons

Footprints glyph (Symbols "footprint"), `CheckCircle` (filled), `LocationOn` (filled), `Circle` (outlined, unselected chip), `CheckCircle` (filled, selected chip), `Add`, `Close`.

### Interactions

| Element | Action |
|---|---|
| Back | Pop. If the form has input, confirm discard (copy missing, A-COPY-11). |
| Experience chips | Toggle tags (multi-select, any number) |
| Review | Text, max 200 |
| Submit footprint | Fresh fix → `POST /api/v1/footprints` with `FootprintCreate {destination_id, current_lat, current_lon, accuracy_m, observed_at, experience_tags, review, share_with_community: false}` and an `Idempotency-Key`. On `201`: pop back with a result. On `422 location_not_verified` or `location_required`: inline error (copy missing). On `409`: duplicate (copy missing). |

### States

Default; acquiring location (button progress); location permission denied (PD, INV-SYS-05 without "Choose area", because a manual area cannot verify presence); low accuracy (> 200 m: wait or retry, copy missing); submitting; success (confirmation copy missing, A-COPY-11); not verified (`location_verified = false` in the response: saved as unverified, no points); offline (cannot submit: the fix would be older than 30 minutes when sent; keep the draft as a local Draft for INV-PRF-03 only if the owner confirms Drafts, A-INV-19); session expired (SX → sign-in, keep the draft in memory); error.

---

## INV-FP-03 Footprint details

Route `CommunityFootprintDetailRoute(footprintId: String)`. Composable `CommunityFootprintDetailScreen`. Public.

### Layout (top to bottom)

1. Main header and back row (shared chrome).
2. **Title**: "Footprint" espresso and "details" `primary`, bold about 26 sp. **Subtitle**: two lines, regular about 14 sp.
3. **Hero card**: as the INV-FP-01 featured card (organic photo about 327 × 205 dp, "Verified report" chip top-left, glass bookmark top-right), plus three pager dots at the bottom left (6 dp, first white, others white 50%). No name on the photo.
4. **Place row**, 12 dp below: `Icons.Filled.LocationOn` 22 dp `primary`, name (bold about 18 sp) and parent line (regular about 12 sp). Navigate button at the right: 48 dp circle, `primary` fill with a soft glow, `Icons.Outlined.NearMe` 22 dp white.
5. **Footprint card**, 12 dp below: about 327 dp wide, 20 dp corners, white 55%, 1 dp white border, 14 dp padding.
   - Author row: 44 dp circle (`surfaceVariant`) with `Icons.Outlined.Person` 24 dp espresso; "Verified traveller" (bold about 15 sp) + `Icons.Filled.CheckCircle` 16 dp green; "Anonymous" (regular about 13 sp `onSurfaceVariant`) below; relative date at the right (regular about 13 sp `onSurfaceVariant`).
   - Review: regular about 15 sp, full text.
   - Reaction pills: as INV-FP-01.
6. **Decorative journey line** (as INV-QN-01): two `primary` dots joined by a wavy 2 dp line over faint contour lines. Decorative.
7. **Info card**, 12 dp below: about 327 × 64 dp, 20 dp corners, sage container (#E7ECD9), `Icons.Filled.CheckCircle` 22 dp green in a 36 dp pale circle, "Verified visitors only" (bold about 15 sp green #3E6B3A) and one line below (regular about 13 sp espresso).

### Strings

| String | Kind | Notes |
|---|---|---|
| "Footprint" / "details" | static | |
| "A shared travel experience from the Rove community." | static, **corrected** | "A shared travel experience from the ROVA community." (rule 5) |
| "Verified report" | static | When `verified` |
| "Cola Beach" / "South Goa, Goa, India" | server | `destination.name`, `place` |
| "Verified traveller" | static | When `verified`. Unverified label not drawn (A-COPY-11). |
| "Anonymous" | static | Always: the contract never exposes author identity. Matches the contract. |
| "2 days ago" | computed, static template | From `visited_on` (a date, no time). Template "{n} days ago". Today/yesterday/older forms not drawn (A-COPY-11). |
| "Peaceful at sunset. Rough approach road. Worth it for the views and the quiet beach experience." | server | `review` |
| "Same experience" / "Helpful" / counts | static / server | As INV-FP-01 |
| "Verified visitors only" | static | |
| "Footprints are from travellers who have visited this location." | static | True under the contract: community sharing requires a verified location. |

### Interactions

| Element | Action |
|---|---|
| Back | Pop |
| Bookmark | Wishlist toggle for `destination.id` (as INV-FP-01) |
| Pager dots | Interim: hidden. The contract gives one `photo_url` (null today) and one `destination.primary_photo`. A-INV-19. |
| Place row | No action drawn. Interim: → `DestinationRoute(destination.id)` (NAVIGATION_ROUTES "CommunityFootprintDetail → Destination"). |
| Navigate | External navigation intent to `destination.location` (`geo:` URI). Hidden when absent. |
| Reactions | As INV-FP-01 |

### Contract data

The `CommunityFootprint` from the list (`CommunityFootprintPage`). There is no `GET /footprints/community/{id}`, so the deep link `rova://footprints/{id}` (backend deep-link list) and process death cannot be served (CC-15). Interim: ER state with back when the item is not cached.

Optional: `GET /api/v1/footprints/community/summary?destination_id=` → `CommunitySummary {footprint_count (null when suppressed), tags[TagCount], suppressed}`. Not drawn; not used.

### States

As INV-FP-01, plus "not in cache" (ER with back) and "removed" (404 on reaction: pop with snackbar, copy missing).

---

## INV-FP-04 FP Wallet

Route `PointsWalletRoute`. Composable `PointsWalletScreen`. Account.

### Layout (top to bottom)

1. Main header and back row.
2. **Title**: "FP" espresso and "Wallet" `primary`, bold about 26 sp. **Subtitle**: two lines, regular about 14 sp.
3. **Balance card**, 14 dp below: about 327 × 125 dp, 24 dp corners, `primary` gradient (#D2685F → #B9473F) with faint white topographic lines and a dot grid. Large white footprints glyph about 56 dp at the left. "Your balance" (regular about 17 sp, white 90%) and the balance (bold about 34 sp white) with " FP" (bold about 22 sp).
4. **Stats card**, 12 dp below: about 327 × 64 dp, 20 dp corners, white 55%. Two halves split by a 1 dp divider. Left: `Icons.Outlined.Edit` 22 dp `primary`, "Contributions" (regular about 13 sp) over the count (bold about 18 sp). Right: `Icons.Outlined.VerifiedUser` 22 dp `primary`, "Verified visits" over the count.
5. **"Recent transactions"**, 16 dp below: `Icons.Outlined.Layers` 22 dp `primary` and the heading (bold about 17 sp).
6. **Transaction rows**, 10 dp apart: about 327 × 60 dp, 18 dp corners, white 55%. Leading icon 26 dp `primary`. Title (bold about 15 sp) and subtitle (regular about 13 sp). Trailing: delta (bold about 15 sp green #3E7A3A) over relative time (regular about 12 sp `onSurfaceVariant`).
7. Decorative journey line.
8. **"View rewards" button**, pinned: gift icon, label, chevron. **Not built** (B-20, see below).

### Strings

| String | Kind | Notes |
|---|---|---|
| "FP" / "Wallet" | static | Naming conflict with "ROVA Points" on Explore and in KIRO_LOCAL ("points"). Owner to pick one name (A-COPY-12). |
| "Your Footprint points (FP) for contributions and verified travels." | static | "contributions" suggests points for more than footprints; the spec awards points only for qualifying footprints and verified referrals (B-19). Kept as drawn pending A-COPY-12. |
| "Your balance" | static | |
| "104,250 FP" | server value, static suffix | `Rewards.points_balance` |
| "Contributions" / "312" | static / **no contract field** | Hidden (CC-16) |
| "Verified visits" / "47" | static / **no contract field** | Hidden (CC-16). The whole stats card is hidden until fields exist. |
| "Recent transactions" | static | |
| "Verified footprint" | static, chosen by `reason` | For `LedgerEntry.reason = qualifying_footprint` |
| "Confirmation received" / "Confirmed an experience" | **removed** | No such actions in the spec (B-19) |
| Label for `verified_referral`, `reversal`, `adjustment` | **missing** | A-COPY-12. Do not invent. Rows with these reasons show the delta and time with no title until copy exists. |
| "Cola Beach", "Cabo de Rama Trail", "Agonda Beach" | **no contract field** | `LedgerEntry` has `source_type` only, no subject name. Subtitle hidden (CC-16). |
| "+50 FP", "+5 FP", "+1 FP" | server value, static template | `delta`, template "+{n} FP" (negative for reversals: "−{n} FP", not drawn). Values are illustrative; real deltas are 1 or 10 (B-19). |
| "2 days ago", "3 days ago", "4 days ago" | computed, static template | From `created_at`. "{n} days ago". |
| "View rewards" | **removed** | Redemption not built (B-20) |

### Interactions

| Element | Action |
|---|---|
| Back | Pop |
| Scroll | `GET /creators/rewards?cursor=` for older entries (`recent_entries`, `next_cursor`) |
| Rows | No action drawn |
| View rewards | Not built. `RewardsRoute` is proposed for removal (SCREEN_INVENTORY). |

### Contract data

`GET /api/v1/creators/rewards` (user, `limit`, `cursor`) → `Rewards {points_balance, recent_entries[LedgerEntry {id, delta, reason (qualifying_footprint | verified_referral | reversal | adjustment), source_type, created_at}], next_cursor, is_creator, active_paying_subscribers, trip_threshold, remaining_to_threshold, eligibility, note}`. `note` defaults to "Rewards are reviewed manually. Nothing is booked or paid automatically." (server text; not drawn here, shown on the creator dashboard where eligibility appears, see `creator.md`).

Icon by reason (client): `qualifying_footprint` → footprints glyph; `verified_referral` → `Icons.Outlined.Group`; `reversal` → `Icons.Outlined.Undo`; `adjustment` → `Icons.Outlined.Tune`. Only the footprint icon is drawn; the others are proposals (A-INV-19).

### States

Loading; empty ledger (copy missing, A-COPY-12); balance 0 for non-creators under the default B-14 scope (show 0, no explanation copy exists); offline (cached with as-of); session expired; error.

---

## INV-FP-05 Rewards (not built)

Reference `ROVA_05_Rewards.png`. Route `RewardsRoute` exists in `Routes.kt` and is proposed for removal.

Drawn content, for the record: title "Rewards"; subtitle "Redeem your FP for travel perks, experiences and more."; organic hotel-pool photo; "One-night 5-star hotel stay", "Subject to availability.", "100,000 FP", "Eligible" (green check), "Request by email" button (envelope); "More rewards": "ROVA Plus" / "Enhanced travel benefits for frequent explorers." / "15,000 FP"; "Merchandise" / "Exclusive Rove travel gear and essentials." / "25,000 FP"; "Local experience" / "Curated Goa experiences (e.g. kayak, cruise, food tour)." / "50,000 FP"; info line "All reward requests are subject to manual review and verification."

Why not built:
- Points redemption is not in the specification and no backend exists (B-20; coordinator rule 7: "Points redemption is not built").
- "Local experience" and "experiences" name an excluded feature (KIRO_LOCAL exclusions).
- "ROVA Plus" for points would grant Plus outside the server catalogue and billing channel.

The only approved reward in KIRO_LOCAL is the creator sponsored-trip eligibility, which is shown on the creator dashboard (`creator.md`). No route, string or component from this board is built.
