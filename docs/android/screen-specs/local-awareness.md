# Screen spec: Local Awareness

Owner module: `feature/localawareness` (Lane F). Shared components in `core/designsystem` (Lane B).

Inventory IDs:
- INV-LA-01 Local Awareness feed
- INV-LA-02 Category filter menu (state of INV-LA-01)
- INV-LA-03 Tip detail ("polaroid" card)

References (all dated 2026-12-17 14:30; phone frames with a mockup status bar "10:24", "94%"):
- `ROVA_UI/local awareness/ROVA_Local_Awareness_01_Feed.png` (433 × 887; phone screen about 380 px wide, about 0.95 dp per px at 360 dp)
- `ROVA_UI/local awareness/ROVA_Local_Awareness_02_Filter.png` (426 × 887)
- `ROVA_UI/local awareness/ROVA_Local_Awareness_03_Polaroid.png` (436 × 887)

Governing text:
- `KIRO_LOCAL.md`: "Local Awareness is its own Explore feature, NOT Local Experiences. Follow the approved references for its categories and content; build source-backed geographically relevant information. If details or sources are unspecified, record the dependency and do not invent an approved taxonomy or claim live awareness without evidence." and "Local Awareness uses backend sourced content, agreed category labels and availability."
- ADR-B011: community-contributed, place-scoped tips. Categories Transport / Expenses / Food. Posts need consent and a device fix within 5 km. Tips expire after 30 days and are hidden after 3 flags.
- Monetization: Local Awareness is free (KIRO_LOCAL). The onboarding-rules five-per-region limit is not applied. Full verification: `docs/android/research/LOCAL_AWARENESS_REQUIREMENTS.md` (A-LA-01, CC-03).

Typography: geometric sans-serif (bold headings) as on the main-screen references, not the onboarding monospace (A-INV-07). The polaroid uses letter-spaced uppercase labels.

Every photo, face, place name, price and time in these references is mockup data (rule 6). The contributor photos cannot ship: the contract has no author avatar, and user photo uploads are blocked (B-18).

---

## INV-LA-01 Local Awareness feed

Route `LocalAwarenessRoute(regionId: String? = null)` today. Proposed rename to `LocalAwarenessRoute(placeId: String? = null)` because the contract scopes by `place_id` (SCREEN_INVENTORY "Proposed route changes"). Composable `LocalAwarenessScreen`. Reached from the Explore Local Awareness card (INV-EXP-01). No bottom navigation is drawn, so this is an inner screen.

### Layout (top to bottom)

1. **Toolbar row**, about 44 dp below the status bar, 48 dp tall, 16 dp inset: `Icons.AutoMirrored.Filled.ArrowBack` 24 dp espresso (48 dp target), then about 28 dp to the right a mockup lockup (two terracotta triangles and "ROVE" in bold espresso, about 22 dp tall). Replace with the canonical `RovaBrandLockup` (A-BRAND-01). The lockup is decorative, not a button. The toolbar has no title text.
2. **Title**, about 24 dp below the toolbar, 20 dp inset: "Local Awareness", bold sans about 28 sp, `onBackground` (near-black espresso #1F1410 as drawn).
3. **Area row**, about 16 dp below, 44 dp tall:
   - Left, 20 dp inset: `Icons.Outlined.LocationOn` 24 dp espresso, 8 dp gap, area name (regular about 18 sp espresso), 6 dp gap, `Icons.Filled.KeyboardArrowDown` 20 dp. The whole group is one 48 dp tall touch target.
   - Right, 20 dp inset: filter button, 44 dp circle (48 dp target), `secondaryContainer` blush fill (#EED8D2), `Icons.Outlined.FilterAlt` 22 dp espresso. Active state: see INV-LA-02.
4. **Feed list**, first card about 12 dp below the area row. Cards are 16 dp from the screen edges (about 328 dp wide) with 16 dp between cards.
   - **Card container**: 20 dp corners on all four corners, no border, no shadow. Two zones:
     - Photo zone, full card width, about 216 dp tall, top corners 20 dp. Full-bleed photo.
     - Avatar on the photo, 12 dp from the top and left edges: 48 dp circle, 2 dp white ring.
     - Title zone below the photo, about 52 dp tall, `surfaceVariant` (#F3E3DD, a shade lighter than the background), bottom corners 20 dp, 16 dp horizontal padding.
   - **Title**: bold sans about 19 sp espresso, single line, ellipsised, left in the title zone.
   - **Vote pill**: right in the title zone, about 80 × 34 dp, fully rounded (17 dp), mocha fill (#8A5A44), two 20 dp white icons (`Icons.Filled.ArrowUpward`, `Icons.Filled.ArrowDownward`) about 16 dp apart. Each half is its own 48 dp touch target (the pill height is below 48 dp, so extend the touch area vertically). No vote counts are drawn.
5. Background: `background` blush (#F6E6E1 as drawn). No topographic lines or dot grids on this screen.

The feed shows no category label, no time, no body text and no contributor name. Those appear only in the polaroid (INV-LA-03).

### Strings

| String | Kind | Notes |
|---|---|---|
| "ROVE" (toolbar) | removed | Mockup mark and misspelling. Canonical lockup (A-BRAND-01, rule 5). |
| "Local Awareness" | static | Title. Feature name from KIRO_LOCAL. |
| "South Goa" | server | Area name: `PlaceRef.name` of the chosen place, or the place name returned with the user's device-location area (`ExploreResponse.place.name`). Illustrative. |
| "Taxi overcharge" | server | `LocalAwarenessItem.title` (3–60 chars). |
| "Cash only here" | server | `LocalAwarenessItem.title`. |

Accessibility strings (not visible copy, Lane F to finalise): area button "Change area, {area}"; filter "Filter by category"; vote buttons "Up-vote" and "Down-vote" with the selected state; card "{title}, {category_label}".

Not drawn and needed (copy missing, A-COPY-10): empty feed for the area, no area chosen, offline with no cache, a community-content disclosure, vote failure, vote requires sign-in, "photo unavailable" (the shared `PhotoUnavailable` text applies), any quota text if a limit is later confirmed.

### Components

| Element | Component |
|---|---|
| Root | `RovaBackground` + `LazyColumn` |
| Toolbar | `RovaToolbar` variant with back and a brand slot (`RovaBrandLockup`), no title. Shared with INV-CR-*, A-INV-14. |
| Title | Theme `headlineMedium`-equivalent bold role |
| Area row | Proposed `RovaAreaSelector` (pin, name, chevron). Also used on INV-FP-01 (as a card) and INV-HG-01. Lane B decides one component with a plain and a card variant. |
| Filter button | Proposed `RovaIconCircleButton` (also used on INV-QN-03 close) with a selected state |
| Card | Proposed `RovaTipCard` (photo zone, avatar, title zone, trailing slot) |
| Avatar | Proposed `RovaAvatar` (photo or initials or person icon, optional ring). Shared with header avatar, INV-FP-03, INV-HG-01, INV-PRF-01. |
| Vote pill | Proposed `RovaVotePill` (up/down segments, selected state, optional counts). Shared with INV-LA-03. |
| Photo missing | `PhotoUnavailable` (registry) sized to the photo zone |
| Status | `RovaStatusBanner`, `RovaStateView` |

### Colours

| Element | Theme role | Approx. hex (Beach, as drawn) | Mountain |
|---|---|---|---|
| Background | `background` | #F6E6E1 | #EEF1ED |
| Title, area text, icons | `onBackground` | #1F1410 (drawn darker than Espresso #432719; use the token) | #263D32 |
| Filter button idle | `secondaryContainer` | #EED8D2 | #DEE5DB |
| Title zone | `surfaceVariant` | #F3E3DD | #F7F8F3 |
| Vote pill | `secondary` (mocha). Not `primary`: the drawn colour is browner than the terracotta used for primary buttons. | #8A5A44 | Proposal #4F6B5C (a muted green-grey derived from #263D32/#A5B299). Lane B, A-BRAND-02. |
| Vote icons | `onSecondary` | #FFFFFF | #FFFFFF |
| Avatar ring | fixed white | #FFFFFF | same |

### Icons

`ArrowBack` (auto-mirrored), `LocationOn` (outlined), `KeyboardArrowDown`, `FilterAlt` (outlined funnel), `ArrowUpward`, `ArrowDownward`, avatar fallback `Person` (outlined).

### Interactions and routes

| Element | Action | Target |
|---|---|---|
| Back | Pop | previous (Explore) |
| Area row | Choose a different area. Returns a `PlaceRef` id. | `SearchRoute(purpose = "area")`. The result sets the feed's `place_id`. |
| Filter button | Open the category menu | INV-LA-02 |
| Card (photo or title) | Open the tip | `LocalAwarenessDetailRoute(insightId = item.id)` as a full-screen dialog (INV-LA-03). The item is passed through the feed cache because the contract has no fetch-by-id (CC-03). |
| Up arrow | If `votes.my_vote == 1`: remove the vote (`DELETE /local-awareness/{id}/vote`). Else `PUT /local-awareness/{id}/vote {value: 1}`. Optimistic, revert on failure. | n/a |
| Down arrow | Same with `value: -1` | n/a |
| Vote while signed out | Route to sign-in. Return to the feed afterwards. | `SignInRoute` |
| Vote on own tip (`is_mine`) | Disabled (server returns `403 cannot_vote_own`). | n/a |
| Scroll to end | Load the next page with `next_cursor` | n/a |

Not drawn, so not built until the owner approves a layout (A-INV-18): posting a tip (`POST /local-awareness`), reporting a tip (`POST /local-awareness/{id}/flags`), deleting one's own tip (`DELETE /local-awareness/{id}`). Note for the owner: Google Play's user-generated-content policy expects an in-app way to report objectionable content. An approved report affordance is needed before release.

No manual refresh control is drawn, so none is built for any user (research doc, claim b). The feed reloads when the screen opens, when the area or filter changes, and when the cache passes `freshness.stale_after`.

### Contract data

`GET /api/v1/local-awareness` (`public+`) with `place_id` **or** `lat`/`lon` (+ `radius_m`, default 25,000 m), optional `category` (one or more of `transport`, `expenses`, `food`), `limit` (default 20), `cursor`.

`LocalAwarenessFeed`:
- `categories[]`: `LocalAwarenessCategory {code, label}` (filter menu)
- `items[]`: `LocalAwarenessItem`
- `next_cursor`
- `coverage`: const `community_reports` ("Items are community contributions, not an official or live feed.")
- `freshness`: `Freshness {generated_at, as_of, stale_after, max_age_seconds}`

`LocalAwarenessItem` fields used on the feed: `id`, `category`, `category_label`, `title`, `photo_url` (null until B-18), `author.display_name` (avatar initials and content description), `votes {up, down, my_vote}`, `is_mine`, `valid_until`. Fields used only on the polaroid: `body`, `location_label`, `created_at`. Fields not drawn anywhere: `location` (coarsened to about 110 m), `place`, `destination_id`, `location_verified`.

Area source: `AreaSelection.Manual(area)` → `place_id = area.id`. `AreaSelection.DeviceLocation` → `lat`/`lon`. `AreaSelection.None` → do not call the API; show the no-area state. Never assume a location.

Vote: `PUT /api/v1/local-awareness/{report_id}/vote` with `VoteRequest {value: 1 | -1}` → `LocalAwarenessVotes`. `DELETE …/vote` → `LocalAwarenessVotes`. Both `user`.

No quota fields exist. The client never truncates the list (A-LA-01).

### States

| State | Shown | Handling |
|---|---|---|
| Populated | yes | As above |
| Loading (L) | no | Skeleton cards with the same photo and title zones (`RovaSkeleton*`), no shimmer under reduced motion |
| No area (`AreaSelection.None`) | no | `RovaStateView(PERMISSION_DENIED)` location variant (INV-SYS-05) with "Choose area" → `SearchRoute(purpose = "area")` |
| Empty (E): no tips for the area or filter | no | `RovaStateView(EMPTY)`. Copy missing (A-COPY-10). With a filter applied, the empty state keeps the filter button active so the user can clear it. |
| Photo missing (`photo_url == null`, always today) | no | `PhotoUnavailable` in the photo zone at the drawn size. Do not substitute a stock, destination or generated photo for a user tip. Lane B may propose a shorter photo zone for the no-photo case (A-INV-05). |
| Avatar missing (always today) | no | Initials of `author.display_name`, else `Icons.Outlined.Person` on `surfaceVariant` |
| Offline (O) | no | Cached feed for the same area and filter with `RovaStatusBanner(OFFLINE)` and the feed `freshness.as_of`. Votes are disabled offline (the contract has no pending-vote mutation). Drop cached items whose `valid_until` has passed. |
| Stale (S) | no | After `stale_after`: re-fetch. If the fetch fails, keep the cache with the stale banner and as-of time. |
| Session expired (SX) | no | The feed is `public+` and still loads. Voting routes to `SignInRoute`. |
| Not configured (NC) | no | Live mode with no base URL: `RovaStateView(NOT_CONFIGURED)` |
| Rate limited (`429`) | no | Treat as ER with retry after `Retry-After` |
| Error (ER) | no | `RovaStateView(ERROR)` (INV-SYS-06) |
| Vote failed | no | Revert the pill, snackbar. Copy missing (A-COPY-10). |

### Mountain notes

No Mountain reference. Apply Mountain `background`, `onBackground`, `secondaryContainer` and `surfaceVariant` tokens. The vote pill needs a Mountain `secondary` token (proposal above, A-BRAND-02). Photos keep natural colours (Mountain rules §3). Card shapes, sizes and spacing do not change (Mountain rules §2).

---

## INV-LA-02 Category filter menu

State of `LocalAwarenessRoute`. Composable `LocalAwarenessFilterMenu`. Reference `02_Filter.png`.

### Layout

1. The feed (INV-LA-01) stays visible and is not dimmed.
2. **Filter button, open state**: same 44 dp circle, `primary` fill (#B5523F as drawn, approved Deep terracotta #A9433E), `Icons.Outlined.FilterAlt` 22 dp `onPrimary` ivory.
3. **Menu popup**, anchored to the button: right edge aligned about 4 dp inside the button's right edge, top about 10 dp below the button. About 172 dp wide, 16 dp corners, `surface` ivory (#FBF1EC), elevation about 3 dp (soft shadow). A small upward caret (about 14 × 8 dp) at the top edge, centred under the button. Material `DropdownMenu` has no caret: Lane B either draws a custom popup shape or drops the caret (A-INV-18).
4. **Rows**, three, each about 52 dp tall, 16 dp horizontal padding, separated by 1 dp `outlineVariant` dividers (#E8D6CF):
   - Leading icon 24 dp espresso, 16 dp gap, label regular about 17 sp espresso.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Transport" | server | `categories[i].label` for `code = transport`. Matches the reference exactly. |
| "Expenses" | server | `code = expenses` |
| "Food" | server | `code = food` |

No "All" or "Clear" option is drawn. No new string is added (see interactions).

### Icons (chosen client-side from `code`)

| `code` | Reference glyph | Material icon |
|---|---|---|
| `transport` | Bus, front view | `Icons.Outlined.DirectionsBus` |
| `expenses` | Stack of three coins seen from the side | No exact Material Icons match. Visual match: Material Symbols "database" (stacked discs). Semantic alternative: `Icons.Outlined.Toll` (coins). Lane B picks one (A-INV-18). |
| `food` | Fork and knife | `Icons.Outlined.Restaurant` |
| unknown future code | none | `Icons.Outlined.Label` with the server label |

### Interactions

| Element | Action |
|---|---|
| Filter button (menu closed) | Open the menu |
| Filter button (menu open), outside tap, Back | Close the menu without changes |
| Row | Apply that category, close the menu, reload the feed with `category = code` |
| Selected row | Interim: tapping it clears the filter (all categories) and closes the menu |

Selection state is not drawn. Interim (A-INV-18): single selection; the selected row shows a trailing `Icons.Filled.Check` 20 dp `primary`; the filter button keeps the `primary` fill while a filter is applied, so the state is visible with the menu closed (not by colour alone: the content description reads "Filter by category, {label} selected").

### Contract data

`LocalAwarenessFeed.categories` (from the current feed response). If the feed has not loaded yet, the menu is disabled. `category` query parameter accepts repeated values; the client sends one.

### States

Loading (button disabled), offline (filtering uses a new request: with no network, the menu closes and the offline banner explains, or filters the cached items of the same area client-side and labels them as cached; Lane F picks, A-INV-18), error (menu closes, feed shows ER).

### Mountain notes

Open/active button uses Mountain `primary` #25493F. Menu surface `surfaceCard` #F7F8F3.

---

## INV-LA-03 Tip detail ("polaroid")

Route `LocalAwarenessDetailRoute(insightId: String)`, presented as a full-screen dialog destination over the feed. Composable `LocalAwarenessTipDialog`. Reference `03_Polaroid.png`.

### Layout

1. **Backdrop**: the feed behind, blurred (about 16 dp radius with `Modifier.blur`, Android 12+) and darkened with a black 35% scrim. Below Android 12, scrim only (no blur). With reduced motion, no blur animation; the blur appears at once.
2. **Close button**, top right, about 16 dp below the status bar and 16 dp from the edge: 40 dp circle, black 35% fill, `Icons.Filled.Close` 22 dp white. 48 dp target.
3. **Ticket card**, centred horizontally, top about 56 dp below the status bar. About 306 dp wide, height wraps content (about 580 dp in the reference). Max width 360 dp on large screens.
   - Shape: rectangle with chamfered corners (about 14 dp diagonal cuts) and one semicircular notch on each side edge (radius about 12 dp). Notch centre about 278 dp from the card top (level with the lower third of the photo). Implement as a custom `Shape` (proposed `RovaTicketShape`, Lane B).
   - Fill: `surface` paper ivory (#F5EDE3) with a faint paper-fibre texture. The texture is not an available asset (A-INV-04). Without it, use the flat colour.
   - Inner padding 22 dp.
4. **Card contents**, top to bottom:
   - Brand lockup, about 22 dp tall, left aligned. Mockup "ROVE" mark: canonical `RovaBrandLockup` (A-BRAND-01). Brand rules §5 ("avoid a new logo inside a small modal") do not forbid it because the approved card contains a logo. Owner may prefer to drop it (A-INV-14).
   - 14 dp gap. Label "LOCAL AWARENESS": medium about 13 sp, letter spacing about 0.2 em, uppercase, `onSurfaceVariant` warm grey (#6E5E55).
   - 18 dp gap. Photo: full inner width (about 262 dp), about 214 dp tall, 16 dp corners. Contributor avatar 44 dp circle with 2 dp white ring, 10 dp from the photo's top-left corner.
   - 18 dp gap. Category label: medium about 13 sp, letter spacing about 0.2 em, uppercase, `onSurfaceVariant`.
   - 4 dp gap. Title: bold sans about 24 sp `onSurface` espresso, up to two lines.
   - 10 dp gap. Meta row, about 24 dp tall: `Icons.Outlined.LocationOn` 18 dp, 6 dp gap, location label (regular about 15 sp espresso, ellipsised); 1 dp vertical divider about 18 dp tall with 12 dp on each side; `Icons.Outlined.Schedule` 18 dp, 6 dp gap, relative time (regular about 15 sp).
   - 12 dp gap. 1 dp `outlineVariant` divider (#E3D6CA).
   - 12 dp gap. Body: regular about 19 sp espresso, line height about 1.35, wraps fully (max 280 characters from the contract).
   - 16 dp gap. Vote pill, right aligned: about 92 × 40 dp, the same `RovaVotePill` as INV-LA-01 at the larger size.

### Strings

| String | Kind | Notes |
|---|---|---|
| "ROVE" | removed | Canonical lockup (A-BRAND-01, rule 5) |
| "LOCAL AWARENESS" | static | String "Local Awareness" rendered uppercase with tracking (same string resource as the feed title) |
| "TRANSPORT" | server | `category_label` rendered uppercase |
| "Taxi overcharge" | server | `title` |
| "Margao station" | server | `location_label` (2–80 chars, author-written) |
| "2h ago" | computed, static template | From `created_at`. Template "{n}h ago" is drawn. Minute, day and "just now" forms are not drawn (A-COPY-10). Use the platform relative-time formatter only if the owner accepts its wording; otherwise follow the drawn pattern. |
| "Taxi ₹800. Took the bus for ₹50." | server | `body`. The rupee amounts are the author's text, not structured prices. |

### Components

`RovaTicketShape` (proposed), `RovaCompactDialog`-style full-screen dialog host with backdrop blur (proposed variant), `RovaIconCircleButton` (dark glass variant), `RovaBrandLockup`, `RovaAvatar`, `RovaVotePill`, `PhotoUnavailable`, `RovaMetaRow` (proposed icon + text pairs with dividers; reusable on INV-FP-03 and INV-PRF-03).

### Colours

| Element | Theme role | Approx. hex | Mountain |
|---|---|---|---|
| Scrim | fixed black 35% | #000000 @ 35% | same |
| Close button | fixed black 35%, white icon | | same |
| Card | `surface` (paper) | #F5EDE3 | `surfaceCard` #F7F8F3 |
| Labels "LOCAL AWARENESS", category | `onSurfaceVariant` | #6E5E55 | #5C6B60 (derived) |
| Title, body, meta | `onSurface` | #2A1A12 (use Espresso #432719) | #263D32 |
| Divider | `outlineVariant` | #E3D6CA | #D9DDD2 |
| Vote pill | `secondary` | #8A5A44 | see INV-LA-01 |

### Icons

`Close`, `LocationOn` (outlined), `Schedule` (outlined clock), `ArrowUpward`, `ArrowDownward`, avatar fallback `Person`.

### Interactions

| Element | Action |
|---|---|
| Close, Back, scrim tap | Dismiss to the feed |
| Votes | As INV-LA-01. The feed card updates from the same state. |
| Photo | No action drawn. No zoom. |
| Location label | No action drawn. Not a map link (the contract location is coarsened, and no map is drawn). |

### Contract data

The `LocalAwarenessItem` already loaded by the feed: `category_label`, `title`, `location_label`, `created_at`, `body`, `photo_url`, `author.display_name`, `votes`, `is_mine`, `valid_until`.

Gap: no `GET /api/v1/local-awareness/{report_id}`. When the route opens without a cached item (process death, deep link `rova://local-awareness/{id}`, notification), the client cannot load it. Interim: show `RovaStateView(ERROR)` inside the dialog with "Go back" hidden and Close available; do not show a fabricated card. CC-03 item 5.

### States

| State | Handling |
|---|---|
| Item available | As drawn |
| Item not in cache (deep link, process death) | ER state in the dialog (see above). Copy reuse from INV-SYS-06. |
| Item expired (`valid_until` passed) while open from cache | Show it with the as-of time; do not refresh into another item |
| Item removed by moderation (`404` on vote) | Close the dialog, remove from the feed, snackbar (copy missing, A-COPY-10) |
| Photo missing | `PhotoUnavailable` in the photo slot, same size |
| Offline | Shows from cache; votes disabled |
| Large font scale | Card scrolls inside the dialog; the close button stays fixed |

### Mountain notes

No Mountain reference. Paper colour becomes `surfaceCard`. The ticket shape and spacing do not change.

---

## Discrepancies and open points

| Topic | Resolution |
|---|---|
| "ROVE" spelling and the two-triangle mark | Canonical `RovaBrandLockup` (A-BRAND-01). |
| Contributor photos on every card | No contract avatar; user photos blocked (B-18). Initials or person icon (A-INV-05). |
| Tip photos are the main visual | `photo_url` is always null today (B-18). `PhotoUnavailable` at the drawn size; Lane B may propose a compact variant (A-INV-05). |
| No vote counts drawn, though the contract has `up` and `down` | Follow the reference: no counts. Selected state (`my_vote`) is not drawn: proposal is a filled lighter segment behind the chosen arrow plus the state in the content description (A-INV-18). |
| No community-content disclosure | `coverage = community_reports`. No "live" or "official" wording is used. Disclosure copy needed (A-COPY-10). |
| Free limit, no manual refresh, Plus unlimited, safety free (onboarding rules §7) | Not applied. KIRO_LOCAL wins. Research doc and A-LA-01. |
| Posting, reporting, deleting tips | APIs exist, no approved UI. Not built (A-INV-18). |
| Filter selection behaviour | Interim single-select with check mark and persistent active button (A-INV-18). |
| `regionId` route argument vs contract `place_id` | Rename proposed (`placeId`). |
| No fetch-by-id for the polaroid | CC-03 item 5. |
| Typography (sans here, monospace on onboarding/setup/profile) | A-INV-07. |
