# Screen spec: Profile, Wishlist, Notifications, Settings and Privacy, Help and Support

> [Owner UI rules](../OWNER_UI.md) take precedence over older design notes below. The private APK uses consumer-facing copy with no environment indicators.

Owner modules (Lane H): `feature/profile` (Profile, Edit Profile), `feature/wishlist`, `feature/notifications`, `feature/settings` (Settings and Privacy, consents, account deletion), `feature/support`. My Footprints is drawn on the profile board and lives in `feature/footprints` (Lane F).

Inventory IDs:
- INV-PRF-01 Profile (main)
- INV-PRF-02 Edit profile
- INV-PRF-03 My Footprints
- INV-PRF-04 Wishlist, populated (supersedes INV-QN-04)
- INV-PRF-05 Notifications inbox
- INV-PRF-06 Settings and Privacy
- INV-PRF-07 Help and Support
- INV-PRF-08 Profile, older layout (superseded by INV-PRF-01)

References:
- `ROVA_UI/profile boarding/ROVA beach travel app screens-2.png` (1774 × 887, dated 2026-12-17 16:51): four panels left to right, each about 435 px wide (about 0.83 dp per px at 360 dp). Panel 1 Profile, panel 2 Edit profile, panel 3 My Footprints, panel 4 Wishlist.
- `ROVA_UI/Settings boarding/ROVA Beach travel app UI board-1.png` (1536 × 1024, dated 2026-12-17 16:51): three panels, each about 490 px wide (about 0.73 dp per px). Panel 1 Notifications, panel 2 Settings and Privacy, panel 3 Help and Support.
- `ROVA_UI/ROVA PROFILE/ROVA Plus Traveler Profile.png` (852 × 1846, dated 2026-12-17 15:50; about 0.42 dp per px): older Profile.
- Wishlist empty state: INV-SYS-03 in `system-states.md` (trio board, 16:59).

Governing text (KIRO_LOCAL): "Profile: main/edit profile, My Footprints, Wishlist, Notifications, Settings and Privacy, Help and Support. Real reads/writes, pending sync and error states where appropriate. Theme switching persisted and applied throughout. Permission and privacy controls, account deletion, verified footprint credit, support/contact paths using actual configuration." "Notifications: genuine inbox with read/unread state, preferences, deep links to valid destinations/alerts, notification permission and denied/disabled handling, crowd alert subscription controls…" "Travel agencies contact ROVA by email using the owner-supplied address."

## Shared visual language (both boards)

- Typography: technical monospace throughout (titles, rows, buttons), as the onboarding and setup references (A-INV-07).
- Toolbar: `Icons.AutoMirrored.Filled.ArrowBack` 24 dp espresso at 16 dp inset, then the title in uppercase monospace about 20 sp, left aligned, about 20 dp after the arrow. No brand mark (brand rules §5 "Profile and internal pages: Screen title/back control as appropriate; no decorative repeated logo"). Toolbar height 56 dp.
- Background warm ivory (#FAF0E6) with dotted topographic contour lines (about 1 dp dots, #D9BFAE) in the corners.
- Settings board only: an organic photographic banner (beach, palms) bleeding in from the top right behind the toolbar, about 60% of the width and 150 dp tall, with a wavy lower edge. Mockup photography: no asset (A-INV-04). Without an approved asset the banner is omitted and the toolbar sits on the plain background.
- Cards and rows: `surface` (#F7EBE2) with a 1 dp `outlineVariant` border (#E8D5C8), 12–16 dp corners.
- Primary buttons: full-width pills, `primary` deep terracotta (#A9493A as drawn, approved #A9433E), ivory label about 17 sp.
- Colours (Beach): text espresso #3A2418; secondary text #7A5E50; blush tile #F3DCD5; sage tile #E5E6D3; green #4E7A3E.
- Mountain (no reference for either board): Mountain `background`, `surfaceCard`, `primary` #25493F; sage and blush tiles become `surfaceSecondary` #DEE5DB tints; semantic green and the crowd colours stay. Layout unchanged.
- Row height: several drawn rows are below 48 dp (about 37–44 dp). Use at least 48 dp touch targets and keep the drawn visual height where possible by extending the touch area.

---

## INV-PRF-01 Profile

Route `ProfileRoute`. Composable `ProfileScreen`. Account. Reached from the main-header avatar. Reference: profile board, panel 1.

### Layout (top to bottom)

1. Toolbar: back, "PROFILE".
2. **Avatar**, centred, about 116 dp circle, about 16 dp below the toolbar.
3. **Name**, 10 dp below, centred: monospace about 20 sp espresso.
4. **"Edit profile" button**, 10 dp below, centred: outlined pill about 143 × 32 dp visible (48 dp target), 1 dp `primary` border, `Icons.Outlined.Edit` 16 dp and label about 13 sp espresso.
5. **Stat cards**, 16 dp below, 16 dp inset, two side by side, 8 dp gap: each about 162 × 60 dp, 12 dp corners. Left: footprints glyph 26 dp `primary`, count (about 20 sp) over "Footprints" (about 12 sp). Right: `Icons.Outlined.BookmarkBorder` 26 dp `primary`, count over "Saved places".
6. **ROVA Plus banner**, 12 dp below: about 334 × 126 dp, 16 dp corners, sage-ivory fill (#EEEAD9) on the left fading into a photo on the right clipped by an organic edge. Left text block, 18 dp padding: "ROVA" espresso + "PLUS" `primary` (typed, about 20 sp); two lines "More travel tools," / "deeper exploration." (about 13 sp); "Explore Plus →" filled pill about 140 × 32 dp, `primary`, label about 13 sp ivory with `Icons.AutoMirrored.Filled.ArrowForward` 16 dp.
7. **Menu card**, 12 dp below: about 332 dp wide, 12 dp corners, 1 dp border. Six rows separated by 1 dp dividers. Each row: leading icon 22 dp (footprints glyph in `primary` for the first row, others espresso outline), 16 dp gap, label about 16 sp espresso, trailing `Icons.AutoMirrored.Filled.KeyboardArrowRight` 22 dp.

No bottom navigation. Profile is an inner screen with a back arrow.

### Strings

| String | Kind | Notes |
|---|---|---|
| "PROFILE" | static | String "Profile", uppercase style (one toolbar style, A-INV-14) |
| "Tirth Chudasama" | server | `Me.display_name`. Illustrative. |
| "Edit profile" | static | |
| "12" / "Footprints" | server / static | Count of my footprints. No total field in `FootprintPage` (CC-17). Interim: hide the number until a count exists; keep the label and icon as a link. |
| "8" / "Saved places" | computed / static | Count of saved entries in the locally synced wishlist (`WishlistEntry.saved = true`) after a full sync |
| "ROVA PLUS" | removed | Typed lockup. Use `RovaPlusLockup` (brand rules §4, §5 "Plus banner uses canonical Plus lockup"). |
| "More travel tools, deeper exploration." | static | Line break as drawn |
| "Explore Plus" | static | |
| "My Footprints", "Wishlist", "Notifications", "Settings & Privacy", "Help & Support", "Sign out" | static | The KIRO_LOCAL name is "Settings and Privacy"; the drawn label uses "&". Keep the drawn label. |

### Components

`RovaToolbar`, `RovaAvatar` (large), `RovaSecondaryButton` (small outlined pill with icon), `RovaStatCard` (proposed), `RovaPlusBanner` (proposed; uses `RovaPlusLockup`), `RovaMenuCard` + `RovaMenuRow` (proposed; reused in INV-PRF-06).

### Icons

Footprints glyph (Material Symbols "footprint"), `Edit`, `BookmarkBorder`, `ArrowForward`, `Notifications` (outlined), `Settings` (outlined), `HelpOutline` (auto-mirrored), `Logout` (auto-mirrored), `KeyboardArrowRight` (auto-mirrored).

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | previous tab root |
| Edit profile | Open | `EditProfileRoute` |
| Footprints stat card | Not drawn as interactive. Interim: same as the menu row. | `MyFootprintsRoute` |
| Saved places stat card | Interim: same as the menu row | `WishlistRoute` |
| Explore Plus (free user) | Open the compact Plus dialog | `PlusPlansRoute` |
| Plus banner (Plus user) | Not drawn. Interim: open subscription status | proposed `SubscriptionRoute` (`plus.md`) |
| My Footprints | | `MyFootprintsRoute` |
| Wishlist | | `WishlistRoute` |
| Notifications | | `NotificationsRoute` |
| Settings & Privacy | | `SettingsRoute` |
| Help & Support | | `HelpSupportRoute` |
| Sign out | `POST /auth/logout`, unregister the push token (`DELETE /devices/push-token`), clear the session, keep offline packages and the local theme | `SignInRoute` (`replaceAll`). No confirmation is drawn (A-COPY-14). |

Not on this screen and reachable elsewhere: Points wallet (from Community Footprints), Creator Programme (from the Explore referral card). NAVIGATION_ROUTES lists both from Profile as well; no such rows are drawn, so they are not added (A-INV-21).

### Contract data

`GET /api/v1/me` → `Me {id, display_name, email, setup_required, onboarding_completed_at, created_at, roles, is_creator, preferences, consents}`. **No photo field.** Avatar: the Google account photo URI from the Credential Manager sign-in result (`GoogleIdTokenCredential.profilePictureUri`), stored locally with the session and never sent to the server. Fallback: initials, then `Icons.Outlined.AccountCircle` (CC-17).

`GET /api/v1/entitlements` → `tier` (`free` | `plus`) chooses the banner state.

### States

Loading (skeleton avatar, name, stats); offline (cached `Me` with no banner action requiring network; sign out still works locally and queues logout); session expired (SX → `SignInRoute`); error.

---

## INV-PRF-02 Edit profile

Route `EditProfileRoute`. Composable `EditProfileScreen`. Reference: profile board, panel 2.

### Layout

1. Toolbar: back, "EDIT PROFILE".
2. Avatar, centred, about 166 dp circle, about 24 dp below the toolbar.
3. "Change photo" row, 12 dp below, centred: `Icons.Outlined.Image` 20 dp and the label (about 15 sp, sage-grey #5E6B4E as drawn).
4. "Display name" label (about 15 sp espresso), 36 dp below; text field 8 dp below: about 314 × 42 dp visible (use 56 dp), 12 dp corners, 1 dp border, ivory fill, value about 16 sp.
5. "Google account" label, 24 dp below; read-only field: same size, `surfaceVariant` fill (#F1E6DD), no border, the Google "G" mark 20 dp and the masked email (about 15 sp).
6. "Save changes" primary button, pinned to the bottom, 16 dp inset, about 320 × 48 dp.

### Strings

| String | Kind | Notes |
|---|---|---|
| "EDIT PROFILE" | static | |
| "Change photo" | **removed** | No profile photo in the contract and no upload (CC-17, B-18). Deletion-only interim. |
| "Display name" | static | |
| "Tirth Chudasama" | server | `Me.display_name` |
| "Google account" | static | |
| "tir***@gmail.com" | server value, client-masked | `Me.email` masked as the first three characters of the local part + "***" + "@" + domain. Masking rule inferred from the reference. |
| "Save changes" | static | |

### Interactions

| Element | Action |
|---|---|
| Display name | Edit. Constraints from `MeUpdate.display_name`: 1–60 characters. Save disabled when unchanged or empty. |
| Save changes | `PATCH /api/v1/me {display_name}` → `Me`. On success pop. On `422 validation_failed`: field error (copy missing, A-COPY-14). |
| Google account field | Read-only. No action. |
| Back with unsaved changes | Discard silently or confirm: confirmation copy missing (A-COPY-14). Interim: discard. |

### States

Saving (button progress), offline (save disabled with the offline banner: the contract has no pending `/me` update), session expired, error.

---

## INV-PRF-03 My Footprints

Route `MyFootprintsRoute`. Composable `MyFootprintsScreen` in `feature/footprints`. Reference: profile board, panel 3.

### Layout

1. Toolbar: back, "MY FOOTPRINTS".
2. Count line, 8 dp below, 20 dp inset: "12 footprints" (about 14 sp espresso).
3. **Segmented control**, 12 dp below: about 336 × 36 dp (48 dp target), 18 dp corners, blush track (#F3DCD5). Selected segment `primary` fill with an ivory label; unselected espresso label.
4. 1 dp divider, 14 dp below.
5. **Footprint rows**, 16 dp below, 16 dp apart: about 336 × 137 dp, 16 dp corners, `surface`, 1 dp border.
   - Photo at the left, about 125 × 125 dp, 14 dp corners, 6 dp inset.
   - Text column, 14 dp from the photo: name (about 18 sp espresso); then three meta lines, each with a 16 dp `primary` outline icon and about 13 sp text: `Icons.Outlined.LocationOn` + place, `Icons.Outlined.CalendarToday` + date, `Icons.Outlined.ThumbUp` + votes.
   - `Icons.Filled.MoreVert` 22 dp at the top right.
6. "+ Add footprint" primary button, pinned to the bottom: `Icons.Filled.Add` 20 dp and the label.

### Strings

| String | Kind | Notes |
|---|---|---|
| "MY FOOTPRINTS" | static | |
| "12 footprints" | server value, static template | "{n} footprints". Needs a total (CC-17). Singular not drawn (A-COPY-14). Interim: hidden until a total exists. |
| "Published (12)" | static template | "Published ({n})". See Drafts below. |
| "Drafts (0)" | static template | "Drafts ({n})" |
| "Cola Beach", "Cabo de Rama", "Fontainhas" | server | `Footprint.destination.name` |
| "South Goa, Goa", "Canacona, Goa", "Panaji, Goa" | server | `destination.place.name` + ", " + `place.admin_name` |
| "12 Jan 2025", "28 Dec 2024", "08 Dec 2024" | server, formatted | `visited_at` as a local date, format "dd MMM yyyy" as drawn |
| "27 votes", "19 votes", "34 votes" | server value, static template | No "votes" field. The thumbs-up icon matches the "Helpful" reaction on INV-FP-01, so interim: `helpful_count` with the drawn template "{n} votes". Owner to confirm the label (A-COPY-14, A-INV-19). |
| "Add footprint" | static | |

### Drafts (resolution)

The contract has no draft state. `Footprint.visibility` is `private` or `community`. A footprint needs a device fix at most 30 minutes old, so a submission cannot wait long offline and stay verifiable.

Interim (A-INV-19):
- "Published" lists all server footprints (`GET /footprints`), both visibilities.
- "Drafts" lists local submissions queued while offline (not yet accepted by the server), with their pending state. The count is the local queue size. When a queued submission's fix becomes older than 30 minutes, it is still sent and the server marks it unverified (no points); the user is told before sending (copy missing).
- Owner may instead intend Drafts = `private` footprints. Not chosen because "Published" for a private footprint would be misleading.

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | Profile |
| Segments | Switch list | n/a |
| Row | Open the footprint. No own-footprint detail screen is drawn; interim: the community detail layout (INV-FP-03) filled from the `Footprint`. | `CommunityFootprintDetailRoute(footprintId)` (A-INV-19) |
| Overflow | Options not drawn. Interim: "Edit" (`PATCH /footprints/{id}` tags, review, share) and "Delete" (`DELETE /footprints/{id}`, any point is reversed; confirm because it is hard to reverse). Copy missing (A-COPY-14). | n/a |
| Add footprint | | `LeaveFootprintRoute(destinationId = null)` |

### Contract data

`GET /api/v1/footprints?limit=&cursor=` → `FootprintPage {items[Footprint], next_cursor}`. `Footprint`: `id`, `destination` (`DestinationSummary`), `visited_at`, `location_verified`, `visibility`, `experience_tags`, `review`, `photo_url`, `points_awarded` (0 or 1), `same_experience_count`, `helpful_count`, `created_at`. Photo: `photo_url` or `destination.primary_photo` (see INV-FP-01).

"Verified footprint credit" (KIRO_LOCAL): `location_verified` and `points_awarded` are not drawn on the row. Proposal: none until copy exists (A-COPY-14).

### States

Loading, empty (copy missing; the trio-board empty pattern applies), offline (cached list; Drafts shows queued items), session expired, error.

---

## INV-PRF-04 Wishlist (populated)

Route `WishlistRoute`. Composable `WishlistScreen` in `feature/wishlist`. Reference: profile board, panel 4 (16:51). This supersedes the list layout of `Quiet Nearby UI/ROVA saved beaches in South Goa-3.png` (15:21, INV-QN-04) under rule 2. The empty state stays INV-SYS-03.

### Layout

1. Toolbar: back, "WISHLIST" (uppercase monospace, matching INV-SYS-03).
2. **Search field**, 12 dp below, 16 dp inset: about 325 × 40 dp visible (48 dp target), 12 dp corners, 1 dp border, `Icons.Outlined.Search` 22 dp and placeholder about 14 sp `onSurfaceVariant`.
3. **Grid**, 16 dp below, 2 columns, 10 dp gutter, 12 dp row gap, 12 dp outer inset. Cards about 162 × 228 dp, 14 dp corners, `surface`, 1 dp border.
   - Photo on top, full card width, about 164 dp tall, top corners 14 dp.
   - Bookmark button at the top right of the photo, 8 dp inset: 34 dp white rounded square (8 dp corners), `Icons.Filled.Bookmark` 20 dp `primary`. 48 dp target.
   - Name, 10 dp below the photo, 12 dp inset: about 17 sp espresso.
   - Place row: `Icons.Outlined.LocationOn` 16 dp `primary` and "{place}, {admin}" about 13 sp.

### Strings

| String | Kind | Notes |
|---|---|---|
| "WISHLIST" | static | |
| "Search saved places" | static | Placeholder |
| "Cola Beach", "Agonda Beach", "Butterfly Reach", "Cabo de Rama" | server | `destination.name`. "Butterfly Reach" is a mockup typo of Butterfly Beach. |
| "South Goa, Goa", "Canacona, Goa" | server | `place.name`, `place.admin_name` |

Not drawn here but drawn on the older INV-QN-04: distance, crowd chip, count line. Not shown (latest layout wins).

### Interactions

| Element | Action |
|---|---|
| Back | Pop |
| Search field | Filters the locally synced list by name and place as the user types (no server search parameter on `/wishlist`) |
| Card | → `DestinationRoute(destination.id)` |
| Bookmark | Remove: `DELETE /api/v1/wishlist/{destination_id}`. Optimistic; the card stays dimmed with `pendingSync` until the server confirms; offline removals queue. Undo copy not drawn (A-COPY-07). |

### Contract data

`GET /api/v1/wishlist?since=&limit=&cursor=` → `WishlistPage {items[WishlistEntry {destination_id, saved, updated_at, destination (DestinationSummary | null for tombstones)}], next_cursor, sync_token}`. Full sync on first load, then `since = sync_token` deltas (tombstones remove local rows). `PUT /api/v1/wishlist/{destination_id}` saves (idempotent), `DELETE` removes. Local model: `WishlistItem.pendingSync`.

### States

Populated; empty (INV-SYS-03); no search matches (copy missing, A-COPY-14); loading (skeleton grid); offline (cached grid, pending changes kept); session expired; error.

---

## INV-PRF-05 Notifications inbox

Route `NotificationsRoute`. Composable `NotificationsScreen` in `feature/notifications`. Reached from the main-header bell and the Profile menu. Reference: settings board, panel 1.

### Layout

1. Toolbar: back, "NOTIFICATIONS", decorative banner photo (see shared language).
2. "Mark all as read" text button, right aligned, about 16 dp below the banner area: about 14 sp `primary`.
3. 1 dp divider, 12 dp below.
4. Section header "TODAY": letter-spaced uppercase about 13 sp espresso, 20 dp inset, 20 dp below the divider.
5. **Notification cards**, 12 dp apart, 16 dp inset: about 335 × 68 dp, 16 dp corners, `surface` blush (#F5E5DF), no border.
   - Icon tile, 12 dp inset: 44 dp rounded square (12 dp corners). Crowd: blush tile #F3D3CA with `Icons.Outlined.Groups` 24 dp `primary`. Local awareness: sage tile #E1E5CF with `Icons.Outlined.Eco` 24 dp green #4E6B3A. Offline map: sage tile with `Icons.Outlined.Download` 24 dp green.
   - Title (about 16 sp espresso, medium) and body (about 14 sp espresso).
   - Trailing: time (about 13 sp `onSurfaceVariant`) and, under it, a 10 dp `primary` unread dot.
6. 1 dp divider, section "EARLIER", more cards (read items have no dot).

### Strings

| String | Kind | Notes |
|---|---|---|
| "NOTIFICATIONS" | static | |
| "Mark all as read" | static | |
| "TODAY" / "EARLIER" | static | Uppercase style of "Today" / "Earlier". Grouping by the local date of `created_at`. |
| "Crowd update" / "Palolem Beach is busy" | server | `NotificationOut.title` / `body` |
| "Local awareness" / "New insights for Goa" | server | No matching `type` in the contract (CC-17) |
| "Offline map ready" / "South Goa is available offline" | **client event** | Not a server notification type (see below) |
| "10:24", "08:17" | computed | Local time of `created_at` for today's items |
| "Yesterday" | static, chosen by date | Older forms (weekday, date) not drawn (A-COPY-14) |

### Server and local items (resolution)

- Server inbox: `GET /api/v1/notifications?unread_only=&limit=&cursor=` → `NotificationPage {items[NotificationOut {id, type, title, body, deep_link, data, created_at, read_at}], next_cursor, unread_count}`. `type` is one of `crowd_alert`, `creator_application`, `creator_reward`, `subscription`, `support`, `community`.
- The "Offline map ready" item is produced on the device when a package install finishes (WorkManager). Interim (A-INV-21): the client stores such local events in its notification store and merges them into the inbox by time, with local read state. They never call the server read endpoints.
- The "Local awareness" item has no server type. Interim: if the server sends it as `community`, the client uses the leaf tile for `community`. Owner and Kiro Cloud to confirm (CC-17).
- Icon by type: `crowd_alert` → people (blush); `community` → leaf (sage); local `offline_map_ready` → download (sage); `creator_application`, `creator_reward` → `Icons.Outlined.Star` (not drawn); `subscription` → `Icons.Outlined.WorkspacePremium` (not drawn); `support` → `Icons.AutoMirrored.Outlined.HelpOutline` (not drawn). Undrawn mappings are proposals (A-INV-21).

### Interactions

| Element | Action |
|---|---|
| Back | Pop |
| Mark all as read | `POST /api/v1/notifications/read-all`; local events marked read locally; dots disappear |
| Card | `POST /api/v1/notifications/{id}/read` (server items), then open `deep_link` only if it passes `DeepLinks.parse` (allowlist). Local "Offline map ready" → `OfflineViewerRoute(regionId)`. Invalid or missing link: stay on the inbox. |
| Preferences | **Not drawn on this screen.** Reached from Settings → Notifications (INV-PRF-06). |

Deep-link format conflict: backend links are `rova://destinations/{id}`, `rova://quiet-nearby`, `rova://creator`, `rova://maps/regions/{id}`, `rova://footprints/{id}`, while the Android parser accepts `rova://destination/{id}`, `rova://crowd-insights/{id}`, `rova://creator/dashboard`, `rova://offline-maps`. Until aligned, server links are rejected by the allowlist (A-INV-10).

### States

Loading; empty (copy missing, A-COPY-14); notification permission denied (inbox still works; a banner pointing to system settings needs copy, A-COPY-14); offline (cached inbox, read actions queued or disabled); session expired; error.

---

## INV-PRF-06 Settings and Privacy

Route `SettingsRoute`. Composable `SettingsScreen` in `feature/settings`. Reached from Profile. Reference: settings board, panel 2.

### Layout

1. Toolbar: back, "SETTINGS & PRIVACY", decorative banner.
2. Section label "APPEARANCE", about 20 dp below the banner: letter-spaced uppercase about 13 sp espresso.
3. **Theme cards**, 12 dp below, two side by side, 10 dp gap, 16 dp inset: each about 162 × 111 dp, 14 dp corners, illustration fill with the label at the top left (about 16 sp espresso). Selected: 2 dp `primary` border and a 24 dp `primary` circle with a white `Icons.Filled.Check` at the top right. Unselected: no border. Same pattern as INV-SET-02 in a smaller size.
4. **Appearance segmented control**, 14 dp below: about 332 × 38 dp (48 dp target), 12 dp corners, 1 dp border. Three segments: `Icons.Outlined.LightMode` "Light", `Icons.Outlined.DarkMode` "Dark", `Icons.Outlined.Monitor` "System". Selected segment `primary` fill with ivory icon and label.
5. 1 dp divider, 16 dp below.
6. **Rows**, 8 dp apart, each a separate card about 332 × 40 dp visible (48 dp target), 12 dp corners, 1 dp border: leading 22 dp outline icon, label about 16 sp, trailing chevron or switch.
   - `Icons.Outlined.Notifications` "Notifications" >
   - `Icons.Outlined.LocationOn` "Location access" >
   - `Icons.Outlined.BarChart` "Crowd data contribution" with subtitle "Help estimate crowds" (about 13 sp `onSurfaceVariant`), trailing switch (on state drawn: `primary` track, white thumb)
   - `Icons.Outlined.Shield` "Privacy policy" >
7. 1 dp divider, section label "ACCOUNT".
8. Rows: `Icons.Outlined.StarBorder` "Manage subscription" >; `Icons.Outlined.Delete` "Delete account" >.

### Strings

| String | Kind | Notes |
|---|---|---|
| "SETTINGS & PRIVACY" | static | |
| "APPEARANCE" / "ACCOUNT" | static | Section labels |
| "Beach" / "Mountain" | static | Theme names (brand naming table) |
| "Light" / "Dark" / "System" | static | |
| "Notifications" | static | |
| "Location access" | static | |
| "Crowd data contribution" / "Help estimate crowds" | static | The on state is illustrative; the default is off. |
| "Privacy policy" | static | |
| "Manage subscription" | static | |
| "Delete account" | static | |

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | Profile |
| Theme card | Apply at once without resetting navigation (Mountain rules §6); persist locally; `PATCH /api/v1/me/preferences {travel_theme: beach \| mountain}` | n/a |
| Light / Dark / System | Apply at once; persist; `PATCH /me/preferences {appearance}` | n/a |
| Notifications | Notification preferences. No layout is drawn (A-INV-21). | `NotificationPreferencesRoute` |
| Location access | Open the system app-details settings (location permission). No in-app screen is drawn. | system settings |
| Crowd data contribution switch | `PUT /api/v1/me/consents/location_contribution {granted, policy_version}`. Turning it on requires the disclosure that onboarding rules §6 demand ("Clearly describe actual collection, aggregation and retention behavior and offer a way to revoke consent") and the policy version (B-13). Neither exists, so the switch stays off and turning it on is blocked with the not-configured state (A-COPY-04, A-INV-21). Turning it off always works. | n/a |
| Privacy policy | Open the configured policy URL in a Custom Tab. No URL exists (A-INV-01, B-13). | external |
| Manage subscription | Plus user: proposed `SubscriptionRoute` (`plus.md` INV-PLUS-03). Free user: `PlusPlansRoute`. | dialog |
| Delete account | Confirmation dialog (not drawn; copy missing, A-COPY-14). Contract: `POST /api/v1/me/delete {confirm: "DELETE"}` (the literal string). On success show `DeleteAccountResult.subscription_notice` when present (server text about cancelling in Google Play), clear local data, `SignInRoute` (`replaceAll`). Hard to reverse: always confirm. | dialog |

Not drawn but required or listed elsewhere (A-INV-21):
- Consents `community_sharing`, `crowd_alerts`, `push_notifications` (contract `Consent.purpose`): no control drawn. `community_sharing` gates sharing footprints and posting tips; `crowd_alerts` gates alert subscriptions.
- Replay intro (NAVIGATION_ROUTES: Settings → Intro), Offline storage (Settings → OfflineStorage), data export (`GET /me/export`), distance unit (`Preferences.distance_unit`): not drawn, not built until approved.
- Demo builds only: "Settings → Demo → Reset demo data" (DEMO_MODE.md). Lives in a demo-only section, not in this reference.
- `PrivacyRoute`: the drawn screen combines settings and privacy, so `PrivacyRoute` has no reference. Interim: unused (A-INV-21).

### Contract data

`GET /api/v1/me/preferences` → `Preferences {travel_theme (beach | mountain | null), appearance (light | dark | system), locale, distance_unit (km | mi), updated_at}`; `PATCH` with `PreferencesUpdate`. `Me.consents[] {purpose, granted, policy_version, updated_at}`. `PUT /me/consents/{purpose}` with `ConsentUpdate {granted, policy_version (1–32 chars)}` → `Me`. Account deletion as above. Entitlement tier from `GET /entitlements`.

### States

Theme or appearance sync failed (keep the local choice, retry silently); consent update failed (revert the switch, snackbar, copy missing); offline (theme and appearance work locally; consent and deletion need network); session expired; error.

---

## INV-PRF-07 Help and Support

Route `HelpSupportRoute`. Composable `HelpSupportScreen` in `feature/support`. Public. Reference: settings board, panel 3.

### Layout

1. Toolbar: back, "HELP & SUPPORT", decorative banner.
2. Headline "How can we help?", about 26 dp below the banner, 20 dp inset: monospace about 26 sp espresso.
3. Search field, 14 dp below: about 334 × 42 dp (48 dp target), 12 dp corners, 1 dp border, `Icons.Outlined.Search` and placeholder.
4. 1 dp divider, 20 dp below.
5. **Question rows**, 10 dp apart: about 334 × 44 dp (use 56 dp), 12 dp corners, 1 dp border, question about 16 sp espresso, `Icons.Filled.KeyboardArrowDown` 24 dp at the right. Expanded content is not drawn.
6. "Contact support" primary button, about 36 dp below the last row: `Icons.Outlined.Email` 22 dp and the label.
7. Version line, 24 dp below, centred: about 13 sp `onSurfaceVariant`.

### Strings

| String | Kind | Notes |
|---|---|---|
| "HELP & SUPPORT" | static | |
| "How can we help?" | static | |
| "Search help" | static | Placeholder |
| "How do offline maps work?", "How are crowds estimated?", "How do I manage Plus?", "How do I change my theme?" | static | Questions as drawn. Answers are not drawn (A-COPY-14). `ContactInfo.help_topics` (server strings) may replace or extend them: Kiro Cloud to say whether topics carry answers (CC-17). |
| "Contact support" | static | |
| "ROVA v1.4.0 (Android)" | computed, static template | "ROVA v{versionName} (Android)" from `BuildConfig.VERSION_NAME`. "1.4.0" is illustrative. |

### Interactions

| Element | Action |
|---|---|
| Back | Pop |
| Search field | Filters the questions locally |
| Question row | Expand or collapse. With no approved answer text, rows cannot expand. Interim: rows are shown and disabled for expansion, or hidden. Lane H picks hidden (no inert controls), pending A-COPY-14. |
| Contact support | Email intent to `ContactInfo.support_email` when configured. When null: not-configured state (A-CONTACT-01, B-06). The in-app form (`POST /api/v1/support`) has no drawn layout and is not built. |
| Travel agency contact | Required by KIRO_LOCAL and not drawn. Interim: none until a placement is approved (A-INV-21). `ContactInfo.travel_agency_email` is available. |

### Contract data

`GET /api/v1/support/contact` (public) → `ContactInfo {support_email, travel_agency_email, help_topics[]}`. Email addresses are owner configuration and are never hard-coded.

### States

Loading (contact info), contact not configured (button disabled with a "not configured" message; copy wording in A-CONTACT-01), offline (questions available if bundled; contact button still opens the email app with the cached address), error.

---

## INV-PRF-08 Profile, older layout (superseded)

Reference `ROVA PROFILE/ROVA Plus Traveler Profile.png` (15:50), older than the profile board (16:51). Not built separately.

Differences from INV-PRF-01, recorded for completeness:
- Toolbar: back chevron, letter-spaced "P R O F I L E", and a gear icon at the top right (Settings shortcut). The newer board has no gear and a plain "PROFILE".
- Avatar at the left with the name, a handle "@tirthc27" and "Edit profile" to its right. **The handle has no contract field** and is not built.
- One stats card split by a divider (no icons).
- Dark Plus banner with a sunset photo, a dot grid and spaced "R O V A  P L U S" (forbidden typed lockup), the line "More travel tools for a richer journey.", and an ivory "Explore Plus →" pill. The newer banner copy "More travel tools, deeper exploration." is used.
- Menu rows without a card: "My Footprints" (pin icon), "Wishlist" (heart icon), "Notifications", "Settings", "Help & support"; "Sign out" as a terracotta text link below the list. Newer labels, icons and the in-card Sign out row win.

---

## Notification preferences (no reference)

Route `NotificationPreferencesRoute`. No reference draws it. Required by KIRO_LOCAL ("preferences", "crowd alert subscription controls"). Contract: `GET/PATCH /api/v1/notifications/preferences` → `NotificationPrefs {push_enabled, crowd_alerts, community_activity, creator_updates, subscription_updates, quiet_hours_start, quiet_hours_end, timezone}`; `GET/POST /crowd-alerts`, `DELETE /crowd-alerts/{id}` (`AlertSubscription {destination_name, trigger_level low | high}`), needs the `crowd_alerts` consent.

Proposal pending approval (A-INV-21): reuse the INV-PRF-06 row-with-switch pattern for each preference and a list of alert subscriptions with a remove action. Every label is missing (A-COPY-14). Do not ship labels until approved.
