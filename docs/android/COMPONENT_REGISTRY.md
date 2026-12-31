# Component registry

> [Owner UI rules](OWNER_UI.md) take precedence over older design notes below. The private APK uses consumer-facing copy with no environment indicators.

Owner: Kiro Local (Lane B owns `core/designsystem` and `core/brand`). Every shared UI component is listed here with its module, purpose and status. Features use these components and do not create parallel versions.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`, `BLOCKED`. `IMPLEMENTED` here means the component exists and its JVM tests (Robolectric) and screenshot goldens pass; no component has been checked on a device yet, so none is `VERIFIED`. Test evidence: `docs/android/TEST_REPORT.md`, section "Lane B".

Paths below are relative to `android/core/designsystem/src/main/kotlin/com/rova/core/designsystem/` unless stated otherwise.

## Theme and tokens (`theme/`)

| Token set | Source | Approval | Status |
|---|---|---|---|
| Beach light colours | Brand rules: Espresso #432719, Burnt Terracotta #BD623E, Warm Ivory #FAF3E7, plus the documented accents #A9433E, #F5E9E6 and illustration tokens #8C9572, #80ABA7. Compiled in; the token file cannot change it (ADR-A100) | Approved | IMPLEMENTED |
| Beach dark colours | Derived by Kiro Local. `assets/theme/tokens.json`, fallback `RovaPalettes.BeachDark` | Proposed, pending approval (A-BRAND-02) | IMPLEMENTED |
| Mountain light colours (Misty Pine) | Mountain theme rules §1, other roles derived. Token file, fallback `RovaPalettes.MountainLight` | Proposed, pending approval (A-BRAND-02) | IMPLEMENTED |
| Mountain dark colours | Derived by Kiro Local. Token file, fallback `RovaPalettes.MountainDark` | Proposed, pending approval (A-BRAND-02) | IMPLEMENTED |
| Semantic colours (crowd low/moderate/high/unknown, success, error, warning) | Mountain theme rules §4. One light and one dark set, identical for Beach and Mountain | Theme-independent | IMPLEMENTED |
| Contrast rules | `RovaContrast`, `RovaContrastRules`: body text ≥ 4.5:1, large text/icons/semantic ≥ 3:1, text over the photo scrim ≥ 4.5:1. All four palettes pass; Burnt Terracotta is 3.82:1 on Warm Ivory, so body-size accent text uses `textAccent` = #A9433E (ADR-A101) | n/a | IMPLEMENTED |
| Token source | `RovaTokenParser`, `RovaTokenSource`, `rememberRovaThemeTokens()`, `RovaThemeTokens`, `RovaPalette`, `RovaPaletteId`, `TokenApproval`, `TokenOrigin` (ADR-A100) | n/a | IMPLEMENTED |
| Typography | `RovaTypography` with configurable `displayFamily`, `bodyFamily`, `technicalFamily`. Interim: platform sans-serif and monospace, no bundled font (ADR-A007) | Pending font approval (A-BRAND-03) | IMPLEMENTED |
| Spacing, shapes, motion | `RovaSpacing` (48 dp touch target, 24 dp screen inset), `RovaShapes` (incl. `organic` = `RovaOrganicShape`), `RovaMotion` (`spec()`, `durationMillis()`) | n/a | IMPLEMENTED |
| Reduced motion | `rememberReducedMotion()`, `isReducedMotionEnabled()`: system animator duration scale 0 means reduced motion; observed live. `RovaTheme` uses it by default (ADR-A106) | n/a | IMPLEMENTED |

## Components (`component/`)

| Component | File | Purpose | Status |
|---|---|---|---|
| `RovaTheme`, `RovaTheme.colors/semantic/typography/spacing/shapes/motion/visualTheme/approval` | `theme/RovaTheme.kt` | Root theme. Beach/Mountain × light/dark/system are independent settings. New optional parameters: `tokens`, `reducedMotion` default from the system | IMPLEMENTED |
| `RovaPrimaryButton`, `RovaSecondaryButton` | `Buttons.kt` | Pill buttons, 48 dp minimum, optional `leadingIcon`. Primary container is `primaryStrong` | IMPLEMENTED |
| `RovaNextButton` | `Buttons.kt` | Circular onboarding next-arrow button (56 dp) | IMPLEMENTED |
| MainTabHeader | core/ui/MainTabHeader.kt | Symbol left, wordmark centered on the viewport, avatar right | IMPLEMENTED |
| `RovaToolbar` | `Chrome.kt` | Inner-screen title and back toolbar | IMPLEMENTED |
| `RovaHeaderIconButton` | `HeaderControls.kt` | 48 dp rounded-square header action with optional unread dot; the dot state is announced through `stateDescription` | IMPLEMENTED |
| `RovaNotificationButton` | `HeaderControls.kt` | Bell. Label "Notifications"; when `hasUnread` the state "Unread notifications" is announced | IMPLEMENTED |
| `RovaAvatar`, `avatarInitials()` | `HeaderControls.kt` | Circular avatar. `image` slot only for the user's own photo, otherwise initials, otherwise a neutral person icon. Clickable avatars are labelled "Profile" | IMPLEMENTED |
| `RovaNavigationBar`, `RovaNavigationItem` | `Navigation.kt` | Floating rounded bottom bar (newest Quiet Nearby references, INV-NAV-01). Selected item is a filled pill holding icon and label; label always visible and heavier when selected; `Role.Tab` | IMPLEMENTED |
| `RovaChip` | `Chips.kt` | Outlined action chip ("View on Map"), 48 dp target | IMPLEMENTED |
| `RovaFilterChip` | `Chips.kt` | Filter chip (Nearby / Recent / Discoveries). Selected = filled plus check mark (deviation from the reference, which shows fill only: selection must not be colour-only) | IMPLEMENTED |
| `RovaPillTag`, `RovaTagStyle` | `Tags.kt` | Non-interactive pill label ("Hidden Gems"); Surface, Accent and Muted styles | IMPLEMENTED |
| `RovaPointsBadge` | `Tags.kt` | "+1" / "+10" badge. Shows only the server value; semantic success colour with text (ADR-A105) | IMPLEMENTED |
| `RovaChoiceCard` | `Choices.kt` | Radio card (Beach / Mountain): media slot on top with the check/circle indicator, title below. Stack cards in a column at large font scale (see the catalog) | IMPLEMENTED |
| `RovaSegmentedControl`, `RovaSegmentOption` | `Choices.kt` | Light / Dark / System. Stacks vertically when labels do not fit | IMPLEMENTED |
| `RovaOrganicImageCard`, `RovaOrganicShape` | `OrganicImageCard.kt`, `theme/RovaOrganicShape.kt` | Hero card with the curved organic top edge. `image` slot (no image library); title on a scrim band; grows with text | IMPLEMENTED |
| `RovaDotMatrix`, `RovaTopographicPattern` | `Decorations.kt` | Dot-matrix and contour decorations; hidden from accessibility | IMPLEMENTED |
| `RovaSkeleton`, `RovaSkeletonCard` | `Skeleton.kt` | Loading placeholders; static under reduced motion; the card is announced as "Loading" | IMPLEMENTED |
| `RovaStateView`, `StateViewKind` | `StateViews.kt` | Loading, empty, offline, stale, permission denied, session expired, not configured and error states. Static icon instead of a spinner under reduced motion | IMPLEMENTED |
| `RovaStatusBanner` | `StateViews.kt` | Offline or stale banner showing the as-of time | IMPLEMENTED |
| `CrowdBadge`, `crowdColor` | `Crowd.kt` | Semantic crowd label with a dot. Unavailable data is never shown as low | IMPLEMENTED |
| `RovaCard` | `Surfaces.kt` | Card surface | IMPLEMENTED |
| `PhotoUnavailable` | `Surfaces.kt` | Honest "photo unavailable" state | IMPLEMENTED |
| `RovaProgressDots`, `progressDotTestTag()` | `Surfaces.kt` | Setup stepper (`SetupChrome`): nodes joined by 34 dp × 1 dp lines (`screen-specs/auth-setup.md`). Done and active nodes are filled and 12 dp wide, upcoming nodes 10 dp, so state is not colour-only. Changes snap under reduced motion (ADR-A106). Changed from the 8/24 dp onboarding pill in 7849aaa; the intro pager draws its own dots | IMPLEMENTED |
| `RovaCompactDialog` | `Surfaces.kt` | Compact Plus popups | IMPLEMENTED |
| `RovaBackground` | `Surfaces.kt` | Screen root | IMPLEMENTED |
| `RovaSectionHeader` | `Surfaces.kt` | Section title (heading semantics) with trailing action that wraps below at large font scale | IMPLEMENTED |
| `RovaCreditLink` | `Credits.kt` | Source credit / licence line (B-31). Always-visible text; with a URL it is underlined and the whole line opens the URL through `LocalUriHandler`, with an accessibility click label. Used by map credits, venue provenance and the licences screen. Not in the component catalog, so no golden yet | IMPLEMENTED (JVM test `CreditLinkTest`; no golden) |
| `SourceAttributionCredit`, `VenueDataCredit`, `OpenDataNotice` | `android/core/ui/.../SourceCredits.kt` | Server `Attribution` as a `RovaCreditLink` (text plus licence name; OpenStreetMap opens openstreetmap.org/copyright, others their http(s) `attribution_url`, licence or source URL). `VenueDataCredit` is the compact footer for venue lists without a map: one line per distinct server source from the top-level `attributions` (0.6.0 lists, 0.7.0 Quiet Nearby; OpenStreetMap once; used by Explore, Search, Quiet Nearby and Hidden Gems), or the static "Venue data © OpenStreetMap contributors" line when the list is empty. `OpenDataNotice` shows a server `license_notice` and links `database_url` (credit dialogs). Link and de-duplication rules: `core/common` `OpenDataAttribution` | IMPLEMENTED (JVM tests `SourceCreditsTest`, `OpenDataAttributionTest`) |
| `RovaComponentCatalog()` | `src/debug/.../catalog/RovaComponentCatalog.kt` | Debug-only catalog of every component in all four palettes with approval and token-origin labels. No `:core:navigation` dependency; optional `brand` slot | IMPLEMENTED |

### Names proposed in the screen specs

## Maps (core/maps)

Owner: Lane D. Decisions: ADR-A300 to ADR-A309. MapLibre's native renderer does not run under Robolectric, so host tests use the `MapHostFactory` seam; on-device rendering is covered by an instrumented test (compiled, not run yet).

| Component | File | Purpose | Status |
|---|---|---|---|
| `RovaMap` | `ui/RovaMap.kt` | MapLibre `MapView` in `AndroidView`, created once: lifecycle forwarded, never remounted by style, content or clip changes. Style from `MapSource` (configured online URL or installed offline package). Organic `clipShape` (graphics-layer clip; TextureView mode). Honest "Map not configured", "Map unavailable" and style-error states drawn over the map. Always-visible attribution text. Content description summarises the pins; screens must also list pins accessibly. B-31: the credit always names OpenStreetMap ("© OpenStreetMap contributors" when the style reports none, appended when the style credit omits it) and opens the OSM copyright page on tap (`RovaCreditLink`); MapLibre's own attribution button and logo stay off | IMPLEMENTED |
| Pins | `ui/MapLayerData.kt`, `ui/MapLibreMapHost.kt` | Crowd level by shape and colour: circle = low, diamond = moderate, triangle = high, hollow ring = unknown (never drawn as low). Selected pins are larger with a ring. Taps report the pin ID | IMPLEMENTED |
| Heat layer | same | Aggregate `CrowdHeatCell`s only; cells with UNKNOWN level or UNAVAILABLE classification are not drawn. Colour-only, so screens need a legend | IMPLEMENTED |
| Region outline | same | Draws a real boundary GeoJSON only; null draws nothing (no invented outline) | IMPLEMENTED |
| Location dot | same | Drawn only when `showUserLocation`, a position and a location permission are all present. Accuracy circle scales with zoom. Position comes from the environment's `LocationProvider` | IMPLEMENTED |
| Camera | `MapCamera.Center` / `MapCamera.Fit` | First camera moves, later ones animate (300 ms) | IMPLEMENTED |
| 3D terrain | `RovaMapContent.terrain3d` | Ignored: MapLibre Native 13.8.0 has no terrain (`docs/android/research/TERRAIN_RENDERER.md`). Task 25 | NOT_STARTED |

## Brand (`core/brand`)

The research specs (`docs/android/screen-specs/*.md`) proposed some names before these components existed. Use the existing component instead of creating the proposed one:

| Proposed name | Use |
|---|---|
| `RovaBottomBar` | `RovaNavigationBar` + `RovaNavigationItem` |
| `RovaOrganicHeroCard`, `RovaOrganicCard` | `RovaOrganicImageCard` (`shape` parameter for variants) |
| `RovaIconSquareButton`, `RovaIconBadge` (bell) | `RovaHeaderIconButton`, `RovaNotificationButton` |
| `RovaPointsChip` | `RovaPointsBadge` |
| `RovaSelectableImageCard` | `RovaChoiceCard` with `media` |
| `RovaCrowdBadge` | `CrowdBadge` (feature-specific glass variants belong to the feature) |
| `RovaButton`, `RovaOutlinedPillButton` | `RovaPrimaryButton`, `RovaSecondaryButton` |
| `RovaSkeleton*` | `RovaSkeleton`, `RovaSkeletonCard` |

Not provided by Lane B yet (NOT_STARTED; the requesting feature lane may build them inside its feature module, or ask Lane B to add a shared version): `RovaSearchField`, `RovaCrowdMeter`, `RovaCrowdForecastChart`, `RovaLegend`, `RovaBottomSheet`, `RovaGlassIconButton`, `RovaIconCircleButton`, `RovaStatItem`, `RovaInfoCard`, `RovaInfoChip`, `RovaOverflowMenu`, `RovaSetupStepper`, `RovaPermissionRow`, `RovaTextButton`, `RovaOrganicMapClip`, `RovaMapPreviewCard`.

## Brand (`android/core/brand/src/main/kotlin/com/rova/core/brand/`)

The shared brand components use the approved brand board rasters until the canonical vector masters are supplied.

| Component | File | Purpose | Status |
|---|---|---|---|
| `RovaBrandPaths` | `RovaBrandPaths.kt` | Single canonical geometry source and the one-file drop-in for the masters. `symbol`, `wordmark` are null; `hasApprovedMasters = false` (ADR-A103) | BLOCKED (masters missing, A-BRAND-01) |
| `RovaBrandGeometry`, `RovaBrandPathData`, `toImageVector()` | `RovaBrandGeometry.kt` | Master viewport plus verbatim path data, built into an aspect-preserving, never-mirrored `ImageVector` | IMPLEMENTED |
| `RovaBrandMark` | `RovaBrand.kt` | Standalone symbol (main headers upper left, splash) | IMPLEMENTED (placeholder) |
| `RovaWordmark` | `RovaBrand.kt` | Custom wordmark, never typed. Falls back to the symbol when it does not fit | IMPLEMENTED (placeholder) |
| `RovaBrandLockup` | `RovaBrand.kt` | Horizontal symbol + wordmark; interim spacing until the master lockup spec exists; compact symbol-only fallback | IMPLEMENTED (placeholder) |
| `RovaPlusLockup` | `RovaBrand.kt` | Lockup plus a separate "Plus" text label; announced "ROVA Plus" when meaningful | IMPLEMENTED (placeholder) |
| `RovaBrandTreatment`, `RovaBrandColors`, `rovaBrandColors()` | `RovaBrandColors.kt` | Auto (light: `primary` symbol + `textPrimary` wordmark; dark: reversed in `textPrimary`) and Reversed (`onScrim`, for photos and dark artwork) | IMPLEMENTED |
| `RovaBrandDefaults` | `RovaBrand.kt` | Header sizes (30/22 dp), clear space (¼ of the height, interim) and placeholder reservations | IMPLEMENTED |
| `verifyBrandAssets` | `android/core/brand/build.gradle.kts`, `build-logic/.../brand/` | Release gate: `:core:brand:preReleaseBuild` fails while placeholders are in use (ADR-A104) | IMPLEMENTED (fails by design until A-BRAND-01) |

Usage rules for other lanes:

- Brand components are decorative by default. Pass `decorative = false` only when the mark is the only identification on the screen; it is then announced as "ROVA" (or "ROVA Plus").
- Clear space is reserved inside the component (`clearSpace`, default ¼ of the height). Pass `0.dp` only where the surrounding layout already guarantees it.
- On photographs or dark artwork use `treatment = RovaBrandTreatment.Reversed` and, when the image is light, a scrim behind the mark. Never add a shadow, stroke or glow.
- Inner screens use `RovaToolbar` without a logo. The splash uses `RovaBrandMark` (no stacked lockup is approved).
