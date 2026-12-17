# Screen spec: Splash and system states

Owner modules: `app` (splash, Lane A), `core/designsystem` (`RovaStateView`, `RovaStatusBanner`, skeletons, Lane B). Feature lanes reuse these. The wishlist empty state belongs to `feature/wishlist` (Lane H) and is also listed in `profile-settings.md`.

Inventory IDs: INV-SYS-01 to INV-SYS-06.

References (both boards hold three phone panels side by side, each about 495 px wide, about 0.73 dp per px at 360 dp):
- `ROVA_UI/Setup Screen/ROVA Beach travel app trio-2.png`: panel 1 (left) splash, panel 2 (centre) skeleton loading, panel 3 (right) Wishlist empty.
- `ROVA_UI/Setup Screen/ROVA Offline, Location, and Error Screens-1.png`: panel 1 (left) offline banner, panel 2 (centre) location unavailable, panel 3 (right) generic error.

Shared visual language on all six panels:
- Background warm ivory (#FAF0E6) with thin terracotta-tinted topographic contour lines bleeding in from the corners (about 0.5 dp, #E9C9B8, low opacity).
- Dot-matrix 3 × 4 or 4 × 4 grids (espresso dots, about 2 dp) as corner accents.
- Sage (#D9DCC2) and blush (#F3DED6) organic shapes at the bottom corners.
- Illustrations are thin espresso line art with terracotta sun-ray ticks and dotted routes. Generic, not brand marks.
- Centred headline in espresso monospace about 22 sp, body about 14 sp, a deep terracotta primary pill (about 260 × 42 dp visible, 48 dp minimum), and an underlined text link below it.
- The status bar in the error board shows a mockup time "10:24" and system icons. That is the OS status bar, not app content.

## Mapping to `StateViewKind`

| `StateViewKind` | Reference | Approved copy available |
|---|---|---|
| LOADING | INV-SYS-02 skeleton (no text) | Not needed |
| EMPTY | INV-SYS-03 (Wishlist only) | Wishlist only. Every other empty state lacks copy (A-COPY-06). |
| OFFLINE | INV-SYS-04 banner | Yes, but it mentions downloaded maps, so it fits only when the user has packages installed. Offline with no packages lacks copy (A-COPY-06). |
| STALE | None | Missing (A-COPY-06). `RovaStatusBanner` must show the as-of time. |
| PERMISSION_DENIED | INV-SYS-05 (location) | Location only. Notification and photo-picker denial lack copy. |
| SESSION_EXPIRED | None | Missing (A-COPY-04 / A-COPY-06) |
| NOT_CONFIGURED | None | Missing (A-COPY-06). Existing blocker rows already name interim wording such as "Sign-in not configured" and "contact not configured". |
| ERROR | INV-SYS-06 | Yes |

---

## INV-SYS-01 Splash

Reference: trio board, panel 1. Route: none (Android 12+ `SplashScreen` API, then `StartRoute`). Composable: system splash plus optional `SplashContent`.

Layout:
1. Ivory background, contour lines top left and bottom right.
2. Centred mark at about 45% of the height: a two-peak line drawing (two overlapping chevron mountains in espresso, 2 dp stroke) with a terracotta dot like a sun at the upper right, about 120 dp wide.
3. Spaced uppercase "R O V A" about 24 dp below, espresso, about 28 sp, wide tracking.
4. Five loading dots about 60 dp below: small pale dots with the middle dot larger and terracotta.

| String | Kind | Notes |
|---|---|---|
| "R O V A" | Removed | Brand rules §5: "Splash screen: Canonical symbol or approved stacked lockup centered. Do not use the two-line mountain drawing from the mockup." Use `RovaBrandLockup` (stacked) or `RovaBrandMark`. A-BRAND-01. |
| Mountain drawing | Removed | As above |

Loading dots: allowed ("Loaders may use generic dots, but not a fabricated ROVA logo"). Animate only when reduced motion is off. Splash must not delay navigation (brand rules §8).

Colours: background `background` #FAF3E7; dots `primary` #BD623E and `outlineVariant` #E9CFC2.
Mountain: the Android 12 system splash cannot know the in-app theme before the process starts unless the theme is stored for `windowSplashScreenBackground`. Proposal: system splash uses a neutral background (Beach ivory). The in-app splash content, if any, uses the persisted theme tokens.

States: none beyond default.

---

## INV-SYS-02 Skeleton loading (main tab)

Reference: trio board, panel 2. Used by `ExploreRoute` (and by other tab roots with the same structure) while the first load is in progress. Composable: `RovaSkeleton*` primitives (not in the registry yet, proposed for Lane B).

Layout:
1. Header: at the left, a small two-peak glyph with a terracotta dot next to spaced "R O V A" (adjacent lockup). At the right, a 3 × 3 dot grid icon. Replace the glyph and letters with the canonical symbol (upper left) and centred wordmark, or the canonical lockup, per brand rules §5 (A-BRAND-01). The 3 × 3 dot grid is unexplained (A-INV-06).
2. Hero skeleton: about 330 × 225 dp, blush (#EAD9D2), organic wavy top edge rising to the right, 20 dp bottom corners, a diagonal light shimmer band, two pale text bars (about 145 × 16 dp and 105 × 10 dp) at the lower left.
3. Secondary skeleton card: about 330 × 105 dp, 20 dp corners, paler fill, two bars at the left, a sage organic blob in the bottom-right corner.
4. Five pager dots centred, middle one terracotta and larger.
5. Row of three square tiles, about 103 dp each, 16 dp corners, with two bars under each.

Strings: none.

Behaviour: shimmer runs only with reduced motion off; static blocks otherwise. Expose a single "Loading" content description for accessibility. The skeleton shape should mirror the real layout of the screen it stands in for. When the Explore layout changes, the skeleton follows the Explore reference, not this panel.

Colours: `surfaceVariant` #EAD9D2, shimmer `surface` #F6EAE4, sage accent #D9DCC2.
Mountain: `surfaceVariant` → #DEE5DB, accent → #A5B299.

---

## INV-SYS-03 Wishlist empty

Reference: trio board, panel 3. Route `WishlistRoute`, empty state. Composable `WishlistScreen` → `RovaStateView(EMPTY)`.

Layout:
1. Toolbar: back arrow at the left; centred title "WISHLIST" in spaced uppercase monospace, about 16 sp.
2. Illustration centred at about 30% of the height: an espresso outline bookmark (about 60 × 80 dp, 2 dp stroke, rounded corners), terracotta sun-ray ticks at its top right, a dotted terracotta route curving under it, a sage leaf at the right.
3. Headline about 32 dp below: "Nothing saved yet." about 22 sp.
4. Body about 12 dp below: "Save places you want to explore." about 13 sp.
5. Primary pill about 32 dp below: "Explore places", about 255 × 46 dp, deep terracotta.

| String | Kind | Notes |
|---|---|---|
| "WISHLIST" | Static | Uppercase spaced title. Brand rules say inner screens use the standard toolbar. Proposal: string "Wishlist" with the reference's uppercase styling. Other toolbars (for example "Quiet Nearby" in INV-SYS-05) use sentence case, so the toolbar title style is inconsistent across references (A-INV-03 covers setup only; recorded here as a note). |
| "Nothing saved yet." | Static | |
| "Save places you want to explore." | Static | |
| "Explore places" | Static | |

Interactions: back → previous screen (Profile or Quiet Nearby). "Explore places" → `ExploreRoute` (switch tab, `launchSingleTop`, restore state).

Icons: `Icons.AutoMirrored.Filled.ArrowBack`; bookmark art is illustration (nearest icon `Icons.Outlined.BookmarkBorder`).

---

## INV-SYS-04 Offline banner

Reference: error board, panel 1. Used on tab roots (Explore, Quiet Nearby) when the device is offline. Composable `RovaStatusBanner(kind = OFFLINE)`.

Layout as shown:
1. Status bar (mockup).
2. Header: dot-matrix "ROVA" wordmark with spaced "TRAVEL" underneath at the left, 3 × 3 dot grid icon at the right. **Both the dotted wordmark and "TRAVEL" are forbidden** (brand rules §3: never "Rova Travel"; §4: never dot-matrix characters). Use the canonical header. A-BRAND-01.
3. **Banner card**, about 16 dp inset, about 340 × 150 dp, 16 dp corners, blush fill (#F3DFD9), no border:
   - Left: Wi-Fi-off line icon about 36 dp, then a 1 dp vertical divider.
   - Title "You're offline." about 17 sp espresso. Body "Your downloaded maps are" / "still available." about 12 sp.
   - Close "×" at the top right, 24 dp icon, 48 dp target.
   - Bottom row: filled pill "Open offline maps" (about 200 × 36 dp, deep terracotta) and an underlined text link "Retry".
4. Below the banner: heading "Explore ROVA Beach" about 20 sp, then three square icon tiles (about 98 dp, 16 dp corners, pale sage fill #EFE9DA) holding a beach umbrella, a folded map and a signpost, with no labels.
5. Sage organic shape bottom left, dot grid at the left.

| String | Kind | Notes |
|---|---|---|
| "ROVA" (dotted) / "TRAVEL" | Removed | Brand rules §3 and §4 |
| "You're offline." | Static | Uses a typographic apostrophe |
| "Your downloaded maps are still available." | Static | Show this body only when at least one `OfflinePackage` is `INSTALLED`. With no packages the sentence is false and copy is missing (A-COPY-06). |
| "Open offline maps" | Static | Hide when there are no installed packages |
| "Retry" | Static | |
| "Explore ROVA Beach" | **Removed** | Brand rules §3 forbid "ROVA Beach" as a product name. The heading and the three unlabelled tiles are not part of any approved Explore layout (the main-screen Explore reference is the latest Explore layout). Not built. A-COPY-05. |

Interactions:

| Control | Action | Target |
|---|---|---|
| Open offline maps | Switch tab | `OfflineMapsRoute` |
| Retry | Re-run the failed load for the current screen | n/a |
| Close | Dismiss for this offline episode. Re-show on the next offline transition. | n/a |
| Tiles | **Not built** (unlabelled, targets unknown) | n/a |

Icons: `Icons.Filled.WifiOff` (outlined style in the reference; `Icons.Outlined.WifiOff`), `Icons.Filled.Close`.

Behaviour: the banner sits above cached content. If cached content is shown, it must carry its as-of time (STALE treatment). Never present cached data as current.

Colours: banner `surfaceVariant` #F3DFD9 (Blush), title `onSurface` #432719, button `primary` strong #A9433E.
Mountain: banner `surfaceSecondary` #DEE5DB, button `primary` #25493F.

---

## INV-SYS-05 Location unavailable

Reference: error board, panel 2. Used in Quiet Nearby, Explore nearby sections and map discovery when location permission is denied or location is off. Composable `RovaStateView(PERMISSION_DENIED)`.

Layout:
1. Toolbar: back arrow, left-aligned title "Quiet Nearby" about 18 sp, 3 × 3 dot grid icon at the right.
2. Illustration at about 30% of the height: a dotted organic blob outline (about 230 × 150 dp) with a dot grid at its top left, containing a location-pin-with-slash line icon about 56 dp.
3. Headline, centred, two lines: "Location" / "unavailable." about 26 sp.
4. Body, centred, two lines: "Enable location or choose" / "an area manually." about 14 sp.
5. Primary pill: "Enable location", about 275 × 44 dp.
6. Underlined text link: "Choose area".

| String | Kind | Notes |
|---|---|---|
| "Quiet Nearby" | Static | Toolbar title. Quiet Nearby is a top-level tab. On the tab root this state renders inside the main header (no back arrow). The back/title toolbar applies only when the state appears on an inner screen. |
| "Location unavailable." | Static | |
| "Enable location or choose an area manually." | Static | Matches `KIRO_LOCAL.md` "appropriate manual location selection when permission is denied" |
| "Enable location" | Static | |
| "Choose area" | Static | |

Interactions:

| Control | Action | Target |
|---|---|---|
| Enable location | If the permission can still be requested: native prompt. If permanently denied: open app settings. If location services are off: system location settings resolution. | n/a |
| Choose area | Manual area picker | `SearchRoute(purpose = "area")` |
| Back (inner screens only) | Pop | previous |

Icons: `Icons.Outlined.LocationOff`, `Icons.AutoMirrored.Filled.ArrowBack`. Dot grid: see A-INV-06.

Never preselect a fallback location (`AreaSelection.None` until the user acts).

---

## INV-SYS-06 Generic error

Reference: error board, panel 3. Composable `RovaStateView(ERROR)`.

Layout:
1. No toolbar in the panel. In implementation the state renders below the screen's normal header or toolbar.
2. Illustration: a dotted route from a small hollow circle curving up to a location pin containing "!", with terracotta ticks.
3. Headline, centred, two lines: "Something" / "went wrong." about 26 sp.
4. Body, centred: "We couldn't load this" / "right now." about 14 sp.
5. Primary pill: "Try again".
6. Underlined link: "Go back".

| String | Kind | Notes |
|---|---|---|
| "Something went wrong." | Static | |
| "We couldn't load this right now." | Static | Typographic apostrophe |
| "Try again" | Static | |
| "Go back" | Static | Hide on tab roots, where there is nothing to go back to |

Interactions: Try again → re-run the load. Go back → pop.

The server `request_id` from the standardized error body should be available to support (for example in Help and Support), never displayed as raw diagnostics in this view.

Icons: illustration only. Nearest icons `Icons.Outlined.ErrorOutline` / `Icons.Outlined.LocationOn`.

---

## Contract mapping (canonical 0.2.0, revised 2026-12-17)

Every error body is `ErrorResponse {code, message, request_id, field_errors}` (API_ROUTES "Conventions"). Map responses to state kinds this way:

| Response | `StateViewKind` / handling |
|---|---|
| Network unreachable, DNS failure, timeout with no response | OFFLINE (banner over cached content, or full state when nothing is cached) |
| Cached data past `freshness.stale_after` (or `CrowdCondition.valid_until`) | STALE banner with `freshness.as_of` |
| `401 token_expired` / `invalid_token` | Silent refresh (`POST /auth/refresh`), retry once |
| `401 session_revoked`, `invalid_refresh_token`, `refresh_token_reused` | SESSION_EXPIRED → `SignInRoute` (`replaceAll`) |
| `403 plus_required` | Not an error view: compact Plus popup for the feature |
| `403 consent_required` | Not an error view: the consent control (only where one is drawn) |
| `403 account_suspended` | ERROR with a suspended message (copy missing, A-COPY-04) |
| `404 not_found` | ERROR variant "not found" (copy missing, A-COPY-06) |
| `422 validation_failed` | Inline field errors from `field_errors`, no state view |
| `422 location_required` | PERMISSION_DENIED location variant (INV-SYS-05) |
| `429 rate_limited` | ERROR with automatic retry after `Retry-After` |
| `503 <dependency>_not_configured` (for example `google_sign_in_not_configured`, `billing_not_configured`, `push_not_configured`, `creator_terms_not_published`) | NOT_CONFIGURED |
| `503 identity_provider_unavailable`, `billing_provider_unavailable`, `500 internal_error` | ERROR with "Try again" |
| Live mode with no base URL configured | NOT_CONFIGURED |

`request_id` is kept for Help and Support (INV-PRF-07) and never displayed as raw diagnostics. The INV-SYS-03 toolbar "WISHLIST" is confirmed by the newer profile board (INV-PRF-04, 16:51), which uses the same uppercase toolbar on its populated Wishlist.

## Discrepancies on these boards

| Discrepancy | Resolution |
|---|---|
| Two-peak mountain drawing and spaced "R O V A" on splash and skeleton header | Canonical brand components. A-BRAND-01. |
| Dot-matrix "ROVA" + "TRAVEL" wordmark | Forbidden spelling and treatment. Canonical header. |
| "Explore ROVA Beach" heading and three unlabelled tiles | Not built. A-COPY-05. |
| 3 × 3 dot grid header icon on three panels | Purpose unknown. The main-screen references show the header actions that are built. A-INV-06. |
| Toolbar title style ("WISHLIST" spaced uppercase versus "Quiet Nearby" sentence case) | One toolbar style. Lane B picks per the latest inner-screen references. |
| Mockup status bar "10:24" | OS content, ignore |
