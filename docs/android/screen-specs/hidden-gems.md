# Screen spec: Hidden Gems (ROVA Plus)

Owner module: `feature/hiddengems` (Lane I). Plus gate and popup: `feature/plus` (`plus.md`). Entry point: Explore hero card (`explore.md`, INV-EXP-01).

Inventory ID: INV-HG-01 Hidden Nearby Gems (swipe card stack).

Reference: `ROVA_UI/hidden gems/Hidden Nearby Gem_ Cola Beach.png` (887 × 1774 board, dated 2026-12-17 15:11; phone screen about 817 px wide, about 0.44 dp per px at 360 dp). The status bar shows "9:41" and iOS-style icons: mockup, ignore.

Governing text:
- KIRO_LOCAL: "ROVA Plus: Hidden Gems, advanced 3D terrain, future crowd predictions." "Use the compact approved upgrade/payment popups, not invented full-screen paywalls." "Never unlock paid functionality through local flags."
- Onboarding rules §7: "Crowd predictions, hidden nearby gems and advanced 3D terrain are Plus features."
- Contract: `GET /api/v1/explore/hidden-gems` is `plus` (`403 plus_required` otherwise) and returns `DestinationPage`. `ExploreResponse.hidden_gems` is `available` or `plus_required` for the caller.

Typography: geometric sans, as the main-screen references. No brand mark is drawn on this screen (none is added, brand rules §5: "Do not add logos where the approved screen contains none").

Every photo, name, distance, person, quote and count is mockup data (rule 6).

---

## INV-HG-01 Hidden Nearby Gems

Route `HiddenGemsRoute`. Composable `HiddenGemsScreen`. Plus: `HIDDEN_GEMS`. No bottom navigation is drawn: inner screen.

### Access rule

The screen opens only when `GET /entitlements` reports `features.hidden_gems = true` (or `ExploreResponse.hidden_gems = available`). Otherwise the Explore hero opens the compact popup `PlusUpgradeRoute(feature = "HIDDEN_GEMS")` and this screen is not entered. If the API still answers `403 plus_required` (expired entitlement), the screen replaces its content with the same popup trigger and refreshes entitlements. Cached gems are never shown to a user whose server entitlement has ended; offline, the signed offline proof (`offline_valid_until`) decides (ADR-B009).

### Layout (top to bottom)

1. **Toolbar row**, about 28 dp below the status bar, 48 dp tall, 20 dp inset: thin back chevron `Icons.AutoMirrored.Filled.ArrowBackIos` 24 dp espresso at the left; heart outline 26 dp espresso at the right (see "Save icon" below). Faint terracotta topographic contour lines in the top-right background.
2. **Title**, about 20 dp below, 30 dp inset (the title block is indented further than the back arrow): two lines, bold sans about 34 sp, line height about 1.0. Line 1 "Hidden Nearby" `onBackground` espresso (#2A1A14). Line 2 "Gems" `primary` (#B4503E as drawn).
3. **Location row**, about 12 dp below: `Icons.Outlined.MyLocation` 22 dp espresso, 10 dp gap, text regular about 16 sp espresso.
4. **Card stack**, about 18 dp below, 24 dp left inset:
   - **Front card**: about 320 × 474 dp. Corners about 26 dp, with the top edge rising slightly toward the right (soft organic top). 2 dp ivory outline, soft shadow. Full-bleed photo with a dark bottom gradient (transparent at 55% height to espresso #2A1A14 at 90% opacity at the bottom).
   - **Next card peek**: the next item's card sits behind, offset about 22 dp right and 24 dp down, about 26 dp narrower at the visible edge, so only a strip about 22 dp wide shows at the right. Same corners. It shows the next photo.
   - **Text block** on the front card, 18 dp inset from the left and bottom:
     - Name: white bold about 28 sp.
     - Distance: white regular about 15 sp, 4 dp below.
     - Contributor row, 14 dp below: 30 dp circular avatar, 10 dp gap, "{name} • Community Footprint" (white regular about 14 sp).
     - Quote, 8 dp below: white italic about 15 sp, one or two lines.
   - **Vote buttons**, right side of the front card, 12 dp from the right and 22 dp from the bottom, stacked with 10 dp gap. Each about 46 × 48 dp, 14 dp corners, 2 dp white border. Top: `primary` fill, `Icons.Filled.ArrowUpward` 22 dp white over the count (white about 15 sp). Bottom: transparent fill, `ArrowDownward` and count.
5. **Action row**, about 36 dp below the card, centred, three actions separated by 1 dp vertical dividers (about 28 dp tall, `outlineVariant`): each is an icon 24 dp and a label regular about 16 sp espresso, 10 dp apart. Left `Icons.AutoMirrored.Filled.ArrowBack` "Skip"; middle `Icons.Filled.ArrowUpward` "Save"; right `Icons.Filled.ArrowDownward` "Unsave". Each action is a 48 dp tall target.
6. Background `background` blush (#F8E8E4) with faint contour lines at the bottom corners.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Hidden Nearby" / "Gems" | static | Two-colour title. Feature name in brand naming is "Hidden Gems"; the title says "Hidden Nearby Gems" as drawn. Keep. |
| "Near your current location" | static | Shown when the list was requested with the permitted device location. Manual-area variant is not drawn (A-COPY-13). Interim for a manual area: show the area name (server `PlaceRef.name`) in the same row with the pin icon, no extra words. |
| "Cola Beach" | server | `DestinationSummary.name` |
| "12.4 km away" | server value, static template | `distance_m` formatted in km ("{d} km away", same template as INV-QN-04/06). Hidden when `distance_m` is null. |
| "Anaya • Community Footprint" | **partly removed** | Community footprints are anonymous in the contract. The name "Anaya" and the avatar cannot be shown. Interim: "Community Footprint" alone, with no avatar, and only when a quote is shown. A-COPY-13. |
| "A quiet lagoon hidden behind the palms." | server | Interim source: the newest `CommunityFootprint.review` for this destination (`GET /footprints/community?destination_id=&sort=recent&limit=1`). If none, hide the contributor row and quote. A dedicated gem summary field is requested (CC-19). |
| "128" / "6" | **no contract field** | Votes on a destination do not exist. Vote buttons not built (CC-19, A-INV-20). |
| "Skip", "Save", "Unsave" | static | See interactions |

### Components

| Element | Component |
|---|---|
| Toolbar | `RovaToolbar` (back + trailing action, no title) |
| Title | Two-colour title pattern (shared with Explore, Quiet Nearby, Community Footprints) |
| Location row | `RovaAreaSelector` plain variant without the chevron, or a feature-local row (Lane B) |
| Card stack | Proposed `RovaSwipeCardStack` (front card + one peek, drag gestures, `AnchoredDraggable`), feature-local unless reused |
| Card | Proposed `RovaGemCard` (photo, gradient, text block) |
| Photo missing | `PhotoUnavailable` sized to the card |
| Action row | Proposed `RovaActionRow` (icon + label actions with dividers) |
| Popup when locked | `RovaCompactDialog` via `PlusUpgradeRoute` |

### Colours

| Element | Theme role | Approx. hex (Beach) | Mountain |
|---|---|---|---|
| Background | `background` | #F8E8E4 | #EEF1ED |
| Title line 1, actions, icons | `onBackground` | #2A1A14 (Espresso #432719) | #263D32 |
| "Gems", up-vote fill | `primary` | #B4503E (Deep terracotta #A9433E) | #25493F |
| Card outline | fixed ivory | #FAF3E7 | #F7F8F3 |
| Card text and icons | fixed white on scrim | #FFFFFF | same |
| Card gradient | fixed scrim | #2A1A14 → 90% | same |
| Dividers | `outlineVariant` | #E3CFC8 | #D9DDD2 |

### Icons

`ArrowBackIos` (auto-mirrored), `FavoriteBorder` / `Favorite` (as drawn; see "Save icon"), `MyLocation`, `ArrowUpward`, `ArrowDownward`, `ArrowBack` (auto-mirrored, Skip).

### Interactions

The reference does not say what Save and Unsave do, and their arrows repeat the up/down vote arrows. Interim mapping (A-INV-20, reversible):

| Element / gesture | Action |
|---|---|
| Back | Pop to Explore |
| Tap front card | → `DestinationRoute(destinationId = item.id)`. Gems are destinations in the contract; `HiddenGemDetailRoute(gemId)` has no contract counterpart and is proposed for removal. |
| Skip, or swipe left | Move the front card to the end of the session queue; show the next card. No server call. |
| Save, or swipe up | `PUT /api/v1/wishlist/{destination_id}` (optimistic), then show the next card. |
| Unsave, or swipe down | If the front card is in the wishlist: `DELETE /api/v1/wishlist/{destination_id}`. Then show the next card. If it is not saved, the action behaves as Skip. |
| Heart (toolbar) | Toggle the wishlist for the front card (same state as Save/Unsave). |
| Vote buttons | Not built (no contract). |
| End of the stack | Load the next page (`next_cursor`). With no more items: end state (copy missing). |

Swipe gestures are an interpretation of the drawn arrows and the card stack; buttons must work without gestures (accessibility). Each action has a content description including the place name. With reduced motion, cards change with a fade instead of a fling.

**Save icon:** the heart conflicts with the bookmark used for saving on every newer screen (profile board 16:51, Quiet Nearby, destination details). Interim: use `Icons.Outlined.BookmarkBorder` / `Icons.Filled.Bookmark` for consistency, in the drawn position. Owner to confirm (A-INV-20, global discrepancy "Save icon").

### Contract data

`GET /api/v1/explore/hidden-gems` (`plus`): `lat`, `lon` (no `place_id`; for a manual area use the area centre from `SearchResult.location`), `radius_m` (default 50,000), `limit`, `cursor` → `DestinationPage {items[DestinationSummary], next_cursor, freshness}`.

`DestinationSummary` fields used: `id`, `name`, `distance_m`, `primary_photo {url, thumbnail_url, width, height, author, attribution {source_name, license_name, license_url, text, source_url}}`, `is_hidden_gem` (true for every item here), `place` (for the manual-area row), `location`.

Not in the contract and drawn (CC-19): a gem summary or quote, a contributor identity (forbidden by the anonymous footprint model), vote counts.

Photo attribution: `primary_photo.attribution.text` must be displayable (A-INV-04). Interim: long-press or an info affordance on the photo shows the attribution; the reference has no visible place for it.

Wishlist state for the heart and Unsave: from the locally synced wishlist (`GET /wishlist?since=`), because `DestinationSummary` has no wishlist flag.

### States

| State | Handling |
|---|---|
| Populated | As drawn |
| Loading | One skeleton card in the stack shape |
| Not entitled (`403 plus_required`) | Compact popup `PlusUpgradeRoute(feature = "HIDDEN_GEMS")`; screen content stays empty behind it |
| Empty (no gems in range) | `RovaStateView(EMPTY)`, copy missing (A-COPY-13) |
| End of stack | Copy missing (A-COPY-13). Interim: the empty state view. |
| No location and no area | INV-SYS-05 with "Choose area" |
| Photo missing (`primary_photo == null`) | `PhotoUnavailable` full card; text block stays readable on `surfaceVariant` with espresso text |
| Offline | Cached page only while the offline proof is valid, with the as-of banner. Otherwise `RovaStateView(OFFLINE)`. |
| Session expired | `SignInRoute` |
| Error | INV-SYS-06 |

### Mountain notes

No Mountain reference. Mountain `primary` for "Gems" and the up-vote fill (if votes are ever built). Card shapes and the stack offset do not change. Photos keep natural colours.

### Discrepancies

| Topic | Resolution |
|---|---|
| Named contributor with photo ("Anaya") | Removed. Contract footprints are anonymous (A-COPY-13, A-INV-05). |
| Vote counts on a destination | Not built (CC-19). |
| Save / Unsave semantics, heart vs bookmark | Interim mapping above (A-INV-20). |
| `HiddenGemDetailRoute(gemId)` | No gem entity in the contract. Cards open `DestinationRoute`. Proposed route removal. |
| Gem detail exposure | `GET /destinations/{id}` is `public+`, so a gem's detail is readable without Plus if the id is known. Server decision (CC-19). |
| Explore hero for free users | ExploreResponse gives only `hidden_gems: plus_required`, no teaser (CC-14, `explore.md`). |
