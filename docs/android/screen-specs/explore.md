# Screen spec: Explore tab

Owner modules: `feature/explore` (home), `feature/search` (search), Lane F. Hidden Gems entry routes into `feature/hiddengems` (Lane I). Referral entry routes into `feature/creator` (Lane I).

Inventory IDs: INV-EXP-01 (Explore home), INV-NAV-01 (main header and bottom bar, shared by all tabs).

Reference: `ROVA_UI/main_screen/Explore Rova_ Tirthan Valley hidden gems-2.png` (1024 × 1536 board, phone screen about 620 px wide, about 0.58 dp per px at 360 dp). File date 2026-12-16 20:35. There is no newer Explore reference. The Mountain theme reference (`Mountain Theme/Mountain theme.png`) shows Quiet Nearby, not Explore.

Typography note: this reference uses a geometric sans-serif (bold headings, regular body). The onboarding, setup and state references use a technical monospace. See global discrepancy A-INV-07. The dp and sp values here describe the reference as drawn.

---

## INV-NAV-01 Main header and bottom navigation (shared by Explore, Quiet Nearby, Offline)

Sources: Explore, Quiet Nearby (Beach) and Quiet Nearby (Mountain) main references, and `main_screen/Rove Offline Maps_ South Goa-1.png`.

### Main header

Height about 56 dp, top about 20 dp below the status bar, 22 dp side inset.

| Slot | Reference | Implementation |
|---|---|---|
| Left | Explore: a dot-matrix "R" glyph and "Rova" in bold terracotta sans. Quiet Nearby Beach: an angular double-chevron "M" mark and "Rove". Mountain: the same angular mark in green and "ROVA". | All three are mockup marks and two are misspelled. Brand rules §5: "Approved standalone symbol upper-left; approved wordmark centered if following the chosen header layout. If existing approved compact header uses adjacent lockup, use the canonical lockup without changing its geometry." The references show an adjacent left lockup, not a centred wordmark. Use `RovaBrandLockup` at the upper left. Whether the centred-wordmark variant is wanted instead is an owner decision recorded under A-BRAND-01. |
| Centre-right | Quiet Nearby only: "Simulated" in small monospace, grey. | **Removed.** Mockup data label (rule 6). |
| Right 1 | Bell icon in a 40 dp rounded-square container (12 dp corners, blush fill #F1E0DA), 22 dp outline bell. Explore shows a red unread dot (about 7 dp) at the top right of the container. | `Icons.Outlined.Notifications`. Unread dot only when `NotificationPage.unread_count > 0` (`GET /api/v1/notifications?unread_only=true&limit=1`, signed in only). Accessible label includes the unread state. → `NotificationsRoute`. |
| Right 2 | 40 dp circular avatar photo with no border. Explore: a person's photo. Quiet Nearby: a mountain photo. | The canonical `Me` schema has **no photo field**. Use the Google account photo URI from the Credential Manager sign-in result (`GoogleIdTokenCredential.profilePictureUri`), stored locally with the session (CC-17). Fallback: initials from `Me.display_name`, then `Icons.Outlined.AccountCircle`. Signed out: `Icons.Outlined.AccountCircle`, tap → `SignInRoute`. The mockup photos never ship. → `ProfileRoute`. |

Inner screens differ across references: destination details (`Quiet Nearby UI/Cola Beach destination details-2.png`) shows the lockup above a back-and-title toolbar, Saved Places (`Quiet Nearby UI/ROVA saved beaches in South Goa-3.png`) shows a centred wordmark above a back arrow and a large title, and the newer Setup state boards (16:59) show a toolbar with no logo. Interim: each inner screen follows its own reference, and screens with no reference use `RovaToolbar` (back and title) with no logo. Owner to confirm whether one inner-screen header should be used everywhere (A-INV-14).

### Bottom navigation

Floating pill bar about 344 dp wide (8 dp side inset), 64 dp tall, fully rounded (32 dp), fill a shade lighter than the background (#F3E4DE Beach, #F1F2EC Mountain), soft 1 dp border or elevation.

| Tab | Icon | Label | Route |
|---|---|---|---|
| Explore | `Icons.Outlined.Home` (selected: same glyph on primary) | "Explore" | `ExploreRoute` |
| Quiet Nearby | `Icons.Outlined.Explore` (compass) | "Quiet Nearby" | `QuietNearbyRoute` |
| Offline | `Icons.Outlined.Download` (tray with down arrow) | "Offline" | `OfflineMapsRoute` |

No Group tab (`KIRO_LOCAL.md`). The Offline Maps README mentions one. It is excluded.

**Selected indicator inconsistency:** the Explore reference shows a small terracotta pill (about 60 × 28 dp) behind the icon only, with the label in terracotta below. The Quiet Nearby references (Beach and Mountain, the Mountain one dated 2026-12-17 16:31, the newest of the references that show the bottom bar) show a large primary pill (about 110 × 55 dp) containing both the icon and the label in ivory. Resolution: the newest reference wins. Use the large pill containing icon and label for the selected tab.

Labels: "Explore", "Quiet Nearby", "Offline". The brand naming table calls the feature "Offline Maps". The tab label "Offline" is what all three references show, so keep it as the tab label and use "Offline Maps" for the screen title.

Colours: selected pill `primary` (#B8433A Beach as drawn, approved #A9433E; Mountain #3F6B47 as drawn, proposed #25493F), selected content `onPrimary` ivory, unselected icon and label `onSurface` espresso #432719 / Mountain #263D32.

---

## INV-EXP-01 Explore home

Route `ExploreRoute`. Composable `ExploreScreen`.

### Layout (top to bottom)

1. **Main header** (INV-NAV-01).
2. **Title block**, about 40 dp below the header, 22 dp inset.
   - Title: "Explore" in espresso and "ROVA" in terracotta, same line, bold sans about 28 sp.
   - Subtitle, two lines, regular about 14 sp, warm grey (#6E5C55).
   - Decorative 5 × 4 terracotta dot grid at the right of the title block (about 44 × 32 dp).
3. **Hero card: Hidden Gems**, about 30 dp below. About 340 × 229 dp, 20 dp corner radius on all corners (rounded rectangle, not organic). Full-bleed photo, dark bottom gradient for text.
   - Top left, 16 dp inset: white pill chip (about 96 × 22 dp, 90% opacity) with a filled pin icon 14 dp and the label "Hidden Gems" about 12 sp espresso.
   - Bottom left, 16 dp inset: destination name, white bold about 20 sp; summary, white regular about 12 sp, two lines.
4. **Two-column grid**, 8 dp below the hero, 8 dp gutter.
   - Left column: one tall card, about 165 × 248 dp, 20 dp corners. In the reference: **Local Experiences** (excluded). See "Replaced slot" below.
   - Right column, top: **Community Footprints** card, about 167 × 133 dp, 20 dp corners, blush fill (#F5DAD6). 32 dp rounded-square icon badge (terracotta tint #EFC2BA) with a footprints glyph in terracotta. Title in two lines, terracotta bold about 16 sp. Body about 11 sp espresso, three lines. Dot grid at the top right. Bottom-right chip: dark green pill (#3F5A2E) "+1" with a plus glyph, ivory text about 11 sp.
   - Right column, bottom: **Refer a Friend** card, about 167 × 108 dp, 20 dp corners, sage fill (#E5E6D6). Gift icon badge (sage tint), title terracotta bold about 16 sp, body about 11 sp two lines, dot grid, "+10" chip in the same dark green.
5. **Bottom navigation** (INV-NAV-01), Explore selected.

The reference has no search entry, no Nearby Favourites section and no Local Awareness section on Explore. See discrepancies.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Rova" (header) | Removed | Canonical lockup (A-BRAND-01) |
| "Explore Rova" | Static, **corrected** | "Explore ROVA" (rule 5). "ROVA" here is screen copy in the heading font, not the wordmark. |
| "Discover hidden places, local experiences, and real travel stories." | Static, **partly removed** | Interim deletion-only text: "Discover hidden places and real travel stories." A-COPY-01. |
| "Hidden Gems" | Static | Chip label. Plus feature name. |
| "Tirthan Valley" | **Server data** | Entitled users: `DestinationSummary.name` of the first item from `GET /explore/hidden-gems`. Free users: no name is available (see "Hero card data"). Illustrative in the reference. |
| "A quiet Himalayan escape still under the radar." | **Server data, no field** | `DestinationSummary` has no summary text. Hidden until the contract adds one (CC-14, CC-19). Illustrative. |
| "Local Experiences" | **Removed** | Excluded feature (`KIRO_LOCAL.md`). A-COPY-01. |
| "Meet locals, learn traditions, and experience places differently." | **Removed** | Excluded feature. A-COPY-01. |
| "Community Footprints" | Static | Wraps after "Community" |
| "Earn 1 Rova Point per approved Footprint." | Static, **corrected** | "Earn 1 ROVA Point per approved Footprint." Matches `KIRO_LOCAL.md` "1 point per qualifying footprint". If the server later supplies reward values, bind the number to it. |
| "+1" | Static | Chip. Same rule as above. |
| "Refer a Friend" | Static | |
| "10 Rova Points per verified referral." | Static, **corrected** | "10 ROVA Points per verified referral." Matches `KIRO_LOCAL.md` "10 per verified referral". |
| "+10" | Static | Chip |
| "Explore", "Quiet Nearby", "Offline" | Static | Bottom bar |

### Replaced slot: Local Experiences → Local Awareness

`A-COPY-01` current handling: "The excluded wording is removed without inventing new copy, and the slot is used for Local Awareness."

- Keep the tall left card's size, shape and position.
- Title: "Local Awareness" (the approved feature name from `KIRO_LOCAL.md`, so this is not invented copy).
- Body: none until the owner supplies one. Do not reuse "Meet locals, learn traditions…".
- Icon: the reference sprout glyph belongs to the removed card. The Local Awareness references (`local-awareness.md`) draw no feature icon in their header. The settings-board notification for Local Awareness uses a leaf (`Icons.Outlined.Eco`) on a sage tile (INV-PRF-05), so use `Icons.Outlined.Eco` as the interim icon, recorded under A-COPY-01.
- Background photo: the reference shows a clay chai cup on a rock above misty hills. That is mockup photography and cannot ship. `ExploreResponse` has no Local Awareness preview (CC-14). Optional: the newest tip's `photo_url` from `GET /local-awareness?place_id=&limit=1`, but `photo_url` is always null today (B-18). So the card uses a flat `primaryContainer`-family tinted surface with no photo. Never a stock or generated photo presented as real.
- Tap → `LocalAwarenessRoute(placeId = ExploreResponse.place?.id)` (argument rename proposed from `regionId`; with a device-location area and no place, the argument is null and the feed uses the same `lat`/`lon`).

### Components

| Element | Component |
|---|---|
| Root | `RovaBackground`, vertical scroll (`LazyColumn`) |
| Header | `RovaMainHeader` with `RovaBrandLockup`, bell and avatar actions |
| Title block | Feature-local `ExploreTitle` (two-colour title). Uses theme type roles only. |
| Hero | `RovaCard` image variant with chip. No registry entry for chips. Proposed `RovaChip` (Lane B). |
| Grid cards | `RovaCard` tinted variant with `RovaIconBadge` (proposed) and `RovaPointsChip` (proposed) |
| Photo fallback | `PhotoUnavailable` |
| Bottom bar | App-shell `RovaBottomBar` (proposed name; the registry has none yet) |

### Colours

| Element | Theme role | Approx. hex (Beach) | Mountain |
|---|---|---|---|
| Background | `background` | #F9EFEB (blush-ivory) | #EEF1ED |
| Title "Explore", body text | `onBackground` | #3A1F17 | #263D32 |
| Title "ROVA", card titles | `primary` | #B0392E (drawn), approved #A9433E | #25493F |
| Subtitle | `onSurfaceVariant` | #6E5C55 | #5C6B60 (derived) |
| Footprints card | `primaryContainer` (blush) | #F5DAD6 | #DEE5DB |
| Referral card | `tertiaryContainer` (sage) | #E5E6D6 | #E3E8DC (derived) |
| Points chips | `tertiary` (dark green) | #3F5A2E | #25493F. **Check:** chips must stay distinguishable from the Mountain primary. Not a semantic crowd colour. |
| Hero chip | `surface` 90% | #FFFFFF | #F7F8F3 |
| Hero text | fixed white on scrim | #FFFFFF | same |

### Icons

| Element | Material icon |
|---|---|
| Hero chip pin | `Icons.Filled.Place` |
| Footprints badge | No Material Icons match. Material Symbols "footprint". Use the Symbols font or vector. |
| Referral badge | `Icons.Outlined.CardGiftcard` |
| Points chip plus | `Icons.Filled.Add` |
| Bell, avatar, tabs | See INV-NAV-01 |

### Interactions

| Control | Entitled to HIDDEN_GEMS | Not entitled | Target |
|---|---|---|---|
| Hero card | Open the gems stack (INV-HG-01) | Open the compact Plus popup | `HiddenGemsRoute` · `PlusUpgradeRoute(feature = "HIDDEN_GEMS")`. Entitlement from `ExploreResponse.hidden_gems` (`available` / `plus_required`), confirmed by `GET /entitlements`. `HiddenGemDetailRoute` is proposed for removal (gems are destinations). |
| Local Awareness card | | | `LocalAwarenessRoute(regionId)` |
| Community Footprints card | | | `CommunityFootprintsRoute` |
| Refer a Friend card | | | `CreatorProgramRoute` (per `NAVIGATION_ROUTES.md` "Explore referral card"). **Ambiguous:** the card reads as open to every user, but `KIRO_LOCAL.md` ties verified referrals to the Creator Programme and only approved creators have codes. See `creator.md` (CC-12, A-INV-22). |
| Bell | | | `NotificationsRoute` |
| Avatar | | | `ProfileRoute` |

### Contract data (canonical 0.2.0)

`GET /api/v1/explore` (`public+`) with `lat`/`lon` **or** `place_id`, `radius_m` (default 25,000), `limit`. Without a location or place the server returns empty sections with `availability.reason = location_not_provided`; the client shows the no-area state and never sends an assumed location.

`ExploreResponse {origin (GeoPoint | null), place (PlaceRef | null), sections[ExploreSection], hidden_gems (available | plus_required), freshness}`; `ExploreSection {key (nearby_favourites | discover), title, ranking_basis, availability {status, reason}, items[DestinationSummary]}`.

| UI element | Contract source | Gap |
|---|---|---|
| Area context | `place {id, name, admin_name, country_code, kind}`, `origin` | None |
| Hero (entitled) | `hidden_gems = available` → first item of `GET /explore/hidden-gems?lat=&lon=` (`DestinationPage`): `name`, `primary_photo` (with `attribution`) | No summary text (CC-19) |
| Hero (free) | `hidden_gems = plus_required`, nothing else | No teaser photo or copy (CC-14). See "Hero card data". |
| Local Awareness card | No preview in `ExploreResponse`. Optional `GET /local-awareness?limit=1` | CC-14; photos null (B-18) |
| Footprints card | Static copy only | None |
| Points chip values | Static per KIRO_LOCAL (1 and 10). The contract has no reward-rate field. | CC-02 resolved for the wallet; rates stay static |
| Bell dot | `NotificationPage.unread_count` | None (CC-07 resolved) |
| Avatar | No `Me` photo field; Google account photo held locally | CC-17 |
| Referral card visibility | `Me.is_creator`, `GET /creators/me` | Audience undecided (CC-12) |
| Nearby Favourites section | `sections[key = nearby_favourites]` | Drawn on Quiet Nearby, not on Explore (A-INV-08) |
| Discover section | `sections[key = discover]` | No approved layout anywhere (A-INV-08) |
| Freshness | `freshness {generated_at, as_of, stale_after, max_age_seconds}` | None |

**Hero card data.** The approved hero shows a named gem with a photo. For an entitled user, Android fills it from the first Hidden Gems item. For a free user, the canonical contract returns only `hidden_gems = plus_required`, so no gem name or photo is available and none may be invented. Interim (A-INV-20): keep the hero card shape with the "Hidden Gems" chip on a flat `surfaceVariant` surface, no name and no summary (deletion-only), tap → compact Plus popup. Kiro Cloud is asked for a non-revealing teaser (CC-14). Android never hides paid fields client-side as a security measure: whatever the server returns to a free user is treated as public.

**Discover section.** KIRO_LOCAL lists "destination discovery" under Explore, and the server returns a `discover` section, but no reference draws it. Interim proposal (owner to approve, A-INV-08): below the card grid, a horizontal row of the Quiet Nearby mini cards (`RovaPlaceMiniCard`, INV-QN-01) under the server-supplied `ExploreSection.title`, so no copy is invented. Not shipped without approval.

### States

| State | Shown | Handling |
|---|---|---|
| Populated | Yes | |
| Loading | No | Skeleton (INV-SYS-02) |
| No area selected (`AreaSelection.None`) | No | Ask the user: `RovaStateView(PERMISSION_DENIED)` variant from INV-SYS-05 with "Choose area". Never assume a location. |
| Empty (no content for area) | No | Hide absent sections. If everything is empty, copy is missing (A-COPY-06). |
| Offline | No | Cached feed with `RovaStatusBanner` (INV-SYS-04) and as-of time |
| Stale | No | Banner with as-of time |
| Hero photo unavailable | No | `PhotoUnavailable` |
| Not entitled (Hidden Gems) | No (chip has no lock) | Tap opens the Plus popup. Whether to show a lock glyph on the chip is not in the reference. Do not add one without approval. |
| Session expired | No | Explore is public. Account-only actions (bell, avatar destinations) route to `SignInRoute`. |
| Error | No | INV-SYS-06 |

### Mountain theme notes

No Mountain Explore reference. Apply tokens only (see colour table). Destination photos keep natural colours. The two-colour title uses Mountain `primary` for "ROVA". The dot grid uses `accentMuted` #A5B299.

### Discrepancies

| Discrepancy | Resolution |
|---|---|
| "Rova" header mark and "Explore Rova" title | Canonical lockup; "Explore ROVA" |
| Subtitle mentions local experiences | Deletion-only interim, A-COPY-01 |
| Local Experiences card | Removed. Slot becomes Local Awareness, title only. A-COPY-01. |
| No city/destination search entry on Explore, although `KIRO_LOCAL.md` requires search | No approved search entry point or search screen layout in any reference. A-INV-09. Interim proposal: a search icon action in the main header (header actions already exist) opening `SearchRoute`, with the result list modelled on the Offline Maps search reference (`Offline_Maps/02-search-destination.png`). Needs owner approval before shipping. |
| `KIRO_LOCAL.md` lists Nearby Favourites under Explore, but the references show it on the Quiet Nearby tab | Latest approved layout wins: Nearby Favourites is built on Quiet Nearby only. A-INV-08. |
| Typography (sans here, monospace in onboarding and setup) | A-INV-07 |
| Hero chip "Hidden Gems" on a Plus feature without a Plus marker | Kept as drawn. Paywall via the compact popup on tap. |

---

## Search (no reference)

Route `SearchRoute(purpose)`. Composable `SearchScreen`. Module `feature/search`.

No reference shows destination search or the manual area picker. `KIRO_LOCAL.md` requires: debounced city/destination search, genuine results, manual location selection when permission is denied, never preselecting an assumed location. The Location unavailable state (INV-SYS-05) links "Choose area" to it.

Proposal, pending A-INV-09: reuse the Offline Maps search layout (`offline-maps.md`, INV-OFF-02): standard toolbar, search field, result rows with a place icon, name and parent region. The example distance in that reference is shown only when the user's location is permitted (Offline Maps README).

Contract: `GET /api/v1/search?q=&lat=&lon=&type=&limit=&cursor=` (`public`) → `SearchResponse {query, items[SearchResult], next_cursor}`; `SearchResult {type (place | destination), place (PlaceRef | null), destination (DestinationSummary | null), location (GeoPoint), score}`. `purpose = "area"` → `type = place` (the chosen `PlaceRef.id` becomes the manual area and the `place_id` for Explore, Local Awareness and Community Footprints; `location` is the area centre for endpoints that take only `lat`/`lon`, such as Hidden Gems and Quiet Nearby). `purpose = "destination"` → `type = destination` → `DestinationRoute(destination.id)`. Send `lat`/`lon` only with a permitted device location. Row subtitle: `PlaceRef.admin_name` and the country name from `country_code`. States: idle, typing (debounce about 300 ms), loading, results, no results (copy missing, A-COPY-06), offline (search unavailable, copy missing), error.
