# Screen spec: Onboarding intro (3 pages)

Owner module: `feature/onboarding` (Lane E). Route: `IntroRoute`. Inventory IDs: INV-ONB-01 to INV-ONB-03.

Binding sources: `ROVA_UI/Onboarding/ROVA_ONBOARDING_DESIGN_RULES.md` (§1 to §8), `ROVA_UI/KIRO_LOCAL.md`, brand rules §5 ("Intro onboarding (three pages)").

Measurement note: the references are 504 to 507 px wide. The dp values below assume a 360 dp wide viewport (about 0.71 dp per px) and are rounded. The onboarding rules call the reference "a composition guide, not a fixed pixel layout", so the rules' suggested values (24 dp padding, 44 to 56 dp next button, 48 dp touch targets) take priority where they differ.

## Shared layout (all three pages)

The three pages share one layout. Only the illustration, headline, body and active dot change.

Top to bottom:

1. **Status bar inset** (system). Background continues under it.
2. **Header row**, about 28 dp from the top of the safe area, 56 dp tall.
   - Left: brand slot. The reference shows spaced uppercase letters "R O V A" in espresso monospace, about 13 dp cap height. The rules (§1) say this is "a styling cue, not a replacement logo". Render `RovaWordmark` (canonical, A-BRAND-01). Do not type the letters.
   - Right: "SKIP" text button, espresso, about 13 sp monospace, uppercase in the reference. Touch target at least 48 × 48 dp.
   - Horizontal inset in the reference: about 28 dp left and 26 dp right. Use the shared 24 dp screen inset (rules §3).
3. **Illustration region**, about 60% of the usable height (reference: px 100 to 710 of 1024). Full width inside the 24 dp inset. Flat, outlined illustration on the ivory background. No card, no border, no shadow. Animated per page (see below). Bundled Rive/Lottie art only (A-ART-01).
4. **Headline**, about 40 dp below the illustration. One line in the reference, left aligned, espresso, monospace, regular to medium weight, about 26 to 28 sp. At most two lines (rules §2). Must wrap naturally under font scaling.
5. **Body**, about 12 dp below the headline. Two lines in the reference, left aligned, espresso, monospace regular, about 16 to 17 sp, line height about 1.4.
6. **Flexible spacer** so the footer stays anchored to the bottom.
7. **Footer row**, about 32 dp above the navigation bar inset.
   - Left: three progress indicators. In the reference these are equal circles about 13 dp in diameter, about 26 dp apart centre to centre. The active one is filled terracotta. Inactive ones are 1.5 dp espresso outlines with no fill. Fill versus outline distinguishes the state without relying on colour alone.
   - Right: circular next button, about 50 dp diameter (rules: 44 to 56 dp, registry `RovaNextButton` is 56 dp), terracotta fill, ivory arrow icon about 24 dp.

Corner style: no rectangular containers on these pages. Illustration vignettes are circles (page 1) and organic blobs (pages 2 and 3). The next button is a full circle.

No bottom navigation, Plus pitch, form or extra label appears on any page (rules §3).

## Components

| Element | Design system component | Notes |
|---|---|---|
| Screen root | `RovaBackground` | Warm ivory surface. |
| Brand slot | `RovaWordmark` (`core/brand`) | Placeholder "BRAND ASSET PENDING" until A-BRAND-01 is resolved. |
| Skip | Text button. No registry entry yet. | Proposed addition: `RovaTextButton` in `component/Buttons.kt`. Lane B decides. |
| Illustration | `IntroIllustration` slot (feature-local) | Rive or Lottie layer. Static keyframe for reduced motion. A-ART-01. |
| Pager | Compose `HorizontalPager` | User-controlled only. No auto-advance (rules §5). |
| Progress | `RovaProgressDots` | **Discrepancy:** the registry describes "the active dot is wider". The reference shows equal circles, filled versus outlined. Follow the reference (latest approved layout). Filled versus outlined already satisfies "do not communicate a state solely by colour". |
| Next | `RovaNextButton` | Accessible label: "Next page", and on page 3 "Continue to sign in" (label text is an accessibility string, not visible copy; Lane E to confirm wording). |

## Colours

| Element | Theme role | Approx. hex in reference | Approved token |
|---|---|---|---|
| Background | `background` | #FBF1E5 | Warm ivory #FAF3E7 |
| Headline, body, Skip, outlines | `onBackground` / `textPrimary` | #3A2418 | Espresso #432719 |
| Active dot, next button fill, route markers | `primary` | #BF6240 | Burnt Terracotta #BD623E (or Deep terracotta #A9433E where contrast requires, rules §2) |
| Next arrow | `onPrimary` | #FFFFFF / #FAF3E7 | Warm ivory |
| Inactive dot outline | `outline` | #3A2418 | Espresso |
| Illustration water | illustration token | #8DB9B2 | Dusty teal #80ABA7 (proposed) |
| Illustration foliage | illustration token | #8E9A62 | Sage #8C9572 (proposed) |
| Illustration sand / soft fills | `surfaceVariant` | #F3DCC2 | Blush #F5E9E6 is the nearest approved token |

Contrast: ivory arrow on #BD623E is about 3.9:1, which passes for a graphical object (3:1) but use #A9433E if the button ever carries text.

## Icons

| Element | Material icon |
|---|---|
| Next | `Icons.AutoMirrored.Filled.ArrowForward` |
| Location pin inside the art | Part of the illustration, not an icon |
| Wi-Fi off symbol (page 3 art) | Part of the illustration. If it must be an icon layer, `Icons.Filled.WifiOff` is the nearest match. |

## Page 1: Quiet Nearby (INV-ONB-01)

Reference: `ROVA_UI/Onboarding/ROVA_Onboarding_01_Quiet_Nearby.png`.

Illustration as shown:
- Upper-left circle, about 210 dp diameter, espresso outline: a crowded beach seen from above with four striped terracotta umbrellas, about 20 small figures, a teal wavy shoreline and dot-matrix sand.
- Lower-right circle, about 220 dp diameter: one person in a sun hat under a striped umbrella beside a palm tree, sea and a green headland.
- Dotted espresso route curving from the top circle to the bottom circle, with small terracotta arrowheads.
- Terracotta location pin upper right with two faded "ghost" pins trailing it (motion trail keyframe).
- Terracotta sun-ray tick marks and halftone dot patches. A pale sage arc with an arrowhead wraps the lower circle.

Motion (rules §4): marker travels along the dotted route from the crowded scene to the quiet scene, gentle looping waves, subtle emphasis on the destination.

| String | Kind | Notes |
|---|---|---|
| "R O V A" | Removed | Mockup lettering. Replace with `RovaWordmark`. |
| "SKIP" | Static | Rules §3 spell it "**Skip**". The reference renders it uppercase. Ambiguous whether uppercase is a text transform or the string. Proposal: string resource "Skip" with uppercase styling to match the reference. |
| "Escape the crowds." | Static | Matches rules §4 exactly. |
| "Find quieter places with live crowd insights." | Static | Matches rules §4 exactly. Note: "live" is approved brand copy. The crowd contract still classifies data as observed, estimated, predicted or unavailable, and Quiet Nearby screens must not claim live data when the server reports estimated or stale data. No change to the intro copy is proposed. |

Active dot: first.

## Page 2: Discovery (INV-ONB-02)

Reference: `ROVA_UI/Onboarding/ROVA_Onboarding_02_Discovery.png`.

Illustration as shown:
- Three organic blob vignettes with espresso outlines and soft sage drop-shadow shapes behind them:
  1. Top left: a waterfall between terracotta cliffs with trees.
  2. Middle right: a market stall with a striped awning, a vendor in a hat, a lantern and a fruit display, with a white building behind.
  3. Bottom left: a tucked-away cove with sand, teal water, terracotta rocks and a coral hibiscus flower.
- Dotted route connecting the three, with a terracotta location pin in the centre-left on a pulsing concentric ring.
- Halftone dot patches and terracotta sun-ray ticks.

Motion (rules §4): reveal the cutouts one at a time, connect them with the dotted route, softly pulse the marker. Must not suggest that illustrated places are real or verified listings.

| String | Kind | Notes |
|---|---|---|
| "R O V A" | Removed | As page 1. |
| "SKIP" | Static | As page 1. |
| "Go beyond the obvious." | Static | Matches rules §4. |
| "Discover hidden gems and local experiences." | Static, **partly removed** | Rules §4 approve this sentence, but `KIRO_LOCAL.md` excludes Local Experiences and wins. Remove "and local experiences". Interim deletion-only text: "Discover hidden gems." Recorded as **A-COPY-02**. Second issue: rules §7 say "Never imply the hidden-gems feature is free through the introduction." Hidden Gems is Plus. The deletion-only sentence names a Plus feature on the first-run flow with no Plus marker. It does not say "free". **Owner decision 2026-12-25: keep "Discover hidden gems." as the final copy** (A-COPY-02 resolved). |

Illustration note: the market stall depicts "a local market", which rules §4 list as approved art. It is scenery, not a Local Experiences feature. Keep it. The art must not carry booking, price or experience labels.

Active dot: second.

## Page 3: Offline Maps (INV-ONB-03)

Reference: `ROVA_UI/Onboarding/ROVA_Onboarding_03_Offline_Maps.png`.

Illustration as shown:
- Folded paper map (four panels) in the lower half, with teal, sage and terracotta patches and dot fills.
- Teal and sage mountains with dark-green pine trees and a large tree behind the map.
- A winding white road with a dashed terracotta centre line running from the map up to a terracotta location pin at the top right of the mountains.
- Top: faded Wi-Fi arcs with a terracotta arrow pointing to a dotted circle containing a crossed-out Wi-Fi symbol.
- Halftone cloud patches.

Motion (rules §4): unfold the map, progressively reveal the route, fade the network indicator to disconnected, keep the location marker moving.

The illustration shows a winding road, not a trail. It is not a trekking feature and must not gain trail, GPX or elevation labels.

| String | Kind | Notes |
|---|---|---|
| "R O V A" | Removed | As page 1. |
| "SKIP" | Static | As page 1. |
| "Offline. Never lost." | Static | Matches rules §4. Rules note it is brand copy, not a safety guarantee. |
| "Download maps and explore without internet." | Static | Matches rules §4. |

Active dot: third.

## Interactions

| Control | Action | Target |
|---|---|---|
| Swipe left / right | Change page | Same route |
| Next (pages 1, 2) | Next page | Same route |
| Next (page 3) | Mark intro complete (`OnboardingProgress.introCompleted`) | `SignInRoute` via `replaceAll` |
| Skip (any page) | Mark intro complete | `SignInRoute` via `replaceAll` (rules §6: "Skip takes the user directly to account entry") |
| System back on page 1 | Exit app | n/a |
| System back on pages 2, 3 | Previous page | Same route |
| Replay from Settings | Opens intro again. Completion leaves the user where they came from. | `IntroRoute` from `SettingsRoute` |

## Backend data

None. The intro is static, bundled and works offline.

## States

| State | Shown in reference | Handling |
|---|---|---|
| Default per page | Yes | As above |
| Reduced motion | No | Static keyframe per page (rules §5) |
| Animation asset missing | No | Static fallback. Debug builds show "illustration pending" (A-ART-01). |
| Backgrounded / page not visible | No | Pause animation |
| Large font scale | No | Headline wraps to two lines, body wraps, footer stays visible. Illustration shrinks first on compact heights. |
| Loading, empty, offline, stale, permission denied, session expired, not configured, error | No | Not applicable. The intro needs no network or permission. |

## Mountain theme notes

- No Mountain-theme intro reference exists. The intro runs before theme selection, so it always uses the Beach palette on first run.
- On replay from Settings with Mountain selected: the rules allow mountain motifs in onboarding illustrations "where appropriate" (Mountain rules §3), but no Mountain art exists. Use the same art and swap only UI tokens (primary to #25493F, background to #EEF1ED). The illustration itself is not tinted. Recorded as an open question in the inventory.

## Discrepancies

| Discrepancy | Resolution |
|---|---|
| Spaced "R O V A" letters in the header | Canonical `RovaWordmark`. A-BRAND-01. |
| Page 2 body names "local experiences" | Removed. A-COPY-02: the owner approved "Discover hidden gems." as final copy (2026-12-25). |
| Rules §6 propose "Google sign-in, email sign-in, or guest access" | `KIRO_LOCAL.md` wins: Google-only sign-in, no email login, no guest mode is specified. |
| Mountain rules §5 order: sign-in first, then the three intro pages | Onboarding rules §4 and §6 and `NAVIGATION_ROUTES.md` put the intro first, then sign-in. Keep intro first. Recorded as A-INV-02 for owner confirmation. |
| Progress dot style (registry says wider active dot) | Follow the reference: equal circles, filled versus outlined. |
