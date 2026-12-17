# ROVA — Canonical Logo & Brand Asset Implementation Rules

**Date:** 17 December 2026  
**Scope:** ROVA Android app and associated website/product mockups. The future iOS app must reuse approved brand assets unless a separate brand identity is explicitly approved.  
**Priority:** These instructions override every logo, wordmark, brand glyph and spelling shown in generated UI references.

## 1. Why this document exists

Our approved UI references were generated separately, so they contain inconsistent visual identities: angular mountain-like marks, generic two-peak mountain icons, dotted wordmarks, letter-spaced ROVA text, "Rove", additional dots and invented Plus symbols. These inconsistencies are artifacts of the mockup generation process. Approving a screen's layout does not approve the different logo that happens to appear in it.

**One brand. One canonical symbol. One canonical wordmark.**

Do not attempt to reproduce any logo from an individual screen reference. All implementation must reference the same owner-approved brand assets.

## 2. Source of truth and approval hierarchy

Use the following sources in order:

1. The owner-approved original ROVA symbol and custom wordmark/vector assets from the brand-design work.
2. The project brand assets, currently referred to as `RovaBrandPaths`, after confirming they contain the finalized approved geometry.
3. Owner-approved exported SVG/vector equivalents generated from those same masters.

Earlier brand-selection decisions:
- The angular ROVA symbol was selected from the logo exploration.
- The wordmark was subsequently refined through multiple typography options; the recorded selection was option 10 in the wordmark exploration.
- The header direction selected earlier was a standalone symbol on the upper left and centered wordmark where the header layout permits.

The Library contains candidate exploration boards named “ROVA logo and typography exploration.png”, “Ten custom ROVA travel wordmarks.png” and “ROVA trail-integrated wordmark exploration.png”. These are exploration references, not substitutes for canonical vector masters. Confirm the specific finalized variant against the owner-approved selection before importing any artwork.

**Verification gate:** The actual approved vector source and repository contents were not inspected or verified in this document. Do not guess the symbol path, trace a screenshot, assume a current placeholder is final, or select a different logo because it appears visually similar. If the source is unclear, request the original approved asset before completing production branding.

## 3. Brand naming

| Context | Required name |
|---|---|
| Main product | ROVA |
| Premium product | ROVA Plus |
| Android application name | ROVA |
| Theme names | Beach / Mountain |
| Main features | Explore / Quiet Nearby / Offline Maps |

- Never use "Rove", "ROVE", "rova." with an added dot, "Rova Travel", "ROVA Beach" as a product name, or "ROVA PLUS+".
- The logo artwork may contain stylized letters exactly as in the approved wordmark; screen copy and metadata must use the official spelling above.
- Beach and Mountain are theme preferences, not separate brands or products.

## 4. Canonical asset system

Maintain one master definition for each approved asset:
- Symbol: original approved vector geometry.
- Wordmark: approved custom ROVA lettering as a vector, independent of body fonts.
- Horizontal lockup: symbol and wordmark combined with fixed approved alignment and spacing, if required.
- Premium lockup: canonical wordmark/symbol plus a separate text label "Plus"; never invent a second premium logo.
- Launcher/app icon: derived from the canonical symbol, with approved background and safe area.
- Monochrome/reversed treatments: same geometry using a single appropriate foreground color.

Recommended identifiers (adapt to existing code conventions, do not introduce duplicates):
- `RovaBrandPaths` — single canonical vector path source.
- `RovaBrandMark` — symbol component.
- `RovaWordmark` — wordmark component.
- `RovaBrandLockup` — approved horizontal or stacked composition.
- `RovaPlusLockup` — premium variation composed from the canonical mark.
- `RovaBrandColors` or existing theme tokens — resolve approved logo colors.

If equivalent components already exist, reuse and correct them rather than introducing a parallel set. Store approved vectors in the existing project resource structure. Keep the source artwork unmodified and versioned.

### Asset integrity
- Preserve original path coordinates, viewBox, aspect ratio, corner geometry, negative space and relative dimensions.
- Never stretch, compress, rotate, mirror, skew, round corners differently, add outlines or alter individual paths.
- Do not use a generic mountain icon from an icon library as a substitute.
- Do not recreate the wordmark using a typed string, regular font, dot-matrix characters or custom letter spacing.
- Store the logo separately from backgrounds, screenshots, animations and generated illustrations. Never bake a replacement logo into a background asset.

## 5. Screen-by-screen placement

| Surface | Required treatment |
|---|---|
| Explore / Quiet Nearby / Offline Maps main headers | Approved standalone symbol upper-left; approved wordmark centered if following the chosen header layout. If existing approved compact header uses adjacent lockup, use the canonical lockup without changing its geometry. |
| Search, destination details, maps, offline downloads | Standard back/title toolbar. Avoid redundant branding in internal screens. |
| Intro onboarding (three pages) | Approved wordmark or symbol in the small header brand slot. The generic spaced mockup letters are placeholders. |
| Name, theme and permission setup | Same approved centered wordmark in consistent header position; no separate new logo. |
| Android Google login | Approved reversed wordmark or approved symbol+wordmark directly over the sunset artwork; ensure contrast and remove generated ROVA lettering/dots from the background. Only Google sign-in. |
| Profile and internal pages | Screen title/back control as appropriate; no decorative repeated logo. Plus banner uses canonical Plus lockup. |
| Plus paywall | Canonical wordmark plus "Plus" label; dotted accents can frame the heading only as decoration, not part of the mark. |
| Trip-pass/payment dialogs | Text heading and status icon normally sufficient; avoid a new logo inside a small modal. |
| Splash screen | Canonical symbol or approved stacked lockup centered. Do not use the two-line mountain drawing from the mockup. |
| Loading, empty, offline and error states | Reuse standard header or semantic illustration. Loaders may use generic dots, but not a fabricated ROVA logo. |
| Website and app-store assets | Same approved vectors; UI mockups are visual references, not logo sources. |
| Launcher, notification and app shortcuts | Use properly prepared icon variant derived from approved symbol; follow platform resource/safe-area rules. |

Do not add logos where the approved screen contains none. Use branding to identify the product, not as ornament on every card.

## 6. Theme and contrast rules

The logo's shape and wordmark never change when switching themes.

### Beach theme
- Approved source brand colors from the prior brand sheet: Espresso `#432719`, Burnt Terracotta `#BD623E`, Warm Ivory `#FAF3E7`.
- Existing app implementation may use deeper terracotta `#A9433E` and blush `#F5E9E6` for accessible UI accents. These do not redefine the master logo.
- Recommended in-app treatment: terracotta symbol and espresso wordmark on warm ivory, where the approved logo supports this coloring.

### Mountain theme
- Use the finalized Mountain primary/text theme tokens to tint the same vector geometry.
- Proposed Misty Pine tokens: `#25493F` primary, `#263D32` text, `#EEF1ED` background. Palette still requires owner approval.
- Do not create a different mountain-shaped logo, new wordmark or independent Mountain identity.
- Do not recolor the launcher icon merely because an in-app theme changes unless an explicit alternate-icon feature is separately approved.

### Dark mode / photos / illustrations
- Use the approved light/reversed treatment on dark or photographic backgrounds.
- If readability is poor, add a subtle backdrop or scrim behind the logo; do not add a shadow, stroke or glow to its actual geometry.
- Do not tint entire photos/illustrations to match logo colors.
- Semantic colors for crowd levels, success and failures are independent of brand colors.

## 7. Size, spacing and responsive behavior

The following are implementation starting points, not approved measurements of the master artwork:
- Main header symbol: approximately 28–32 dp high, with width derived from its native aspect ratio.
- Header wordmark: approximately 18–24 dp high, depending on the approved wordmark proportions and available width.
- Splash lockup: approximately 120–160 dp total width, centered.
- Minimum clear space: start with at least one quarter of symbol height around the lockup, or the master asset's specified clear space if greater.
- Use shared horizontal insets matching the screen design; respect Android status/navigation bars and safe areas.
- Keep logos optically aligned without manipulating the paths themselves.
- Use aspect-preserving fit, not crop; make sure no strokes or corners are clipped.
- If the full lockup does not fit, use the approved compact symbol-only treatment rather than squeezing or wrapping the wordmark.
- A decorative logo should not be exposed as a button unless it performs a real navigation action. Interactive logo controls need accessible labels and suitable touch targets.

## 8. Logo motion

- Do not animate by morphing the mark into another logo.
- Keep canonical shape, center and relative path positions stable.
- Allowed treatments: subtle fade, scale-in of the entire lockup, gentle reveal or a separate route/dot animation around it.
- No persistent spinning, bouncing, pulsing logo in ordinary headers.
- Splash animation must not delay navigation unnecessarily.
- Reduced motion must show the intact static approved logo.
- Design illustrations separately from the brand mark and do not let AI-generated motion assets contain embedded duplicate wordmarks.

## 9. Implementation migration

1. Locate the owner-approved source assets and compare against existing `RovaBrandPaths`.
2. Inventory logo usage in application resources, composables, launcher/adaptive icon resources, splash resources, auth artwork, theme components, paywall and website.
3. Search for inconsistent names and generated marks: "Rove", "ROVA+", "rova.", typed wordmarks, mountain icon placeholders and logos baked into imagery.
4. Replace all inconsistent usages with the single shared components or exported approved resources.
5. Separate login artwork from real UI branding; use unbranded scenery behind a native overlay.
6. Centralize variant/color selection by theme and surface; do not define per-screen paths.
7. Verify Beach and Mountain, light and dark, different display sizes, offline startup and reduced motion.
8. Record the filename, version and source of finalized masters in the project brand documentation before release.

Do not alter approved layouts or features while performing this migration. Fix logo/wordmark alignment only as needed to fit canonical assets.

## 10. Release acceptance checklist

- [ ] Approved canonical symbol and wordmark identified and confirmed with original assets.
- [ ] All logo instances use shared components or approved exports.
- [ ] No generated or hand-drawn substitute marks remain.
- [ ] No incorrect spelling ("Rove", "ROVA PLUS+") or extra decorative dots treated as part of the logo.
- [ ] Primary headers obey approved alignment; inner screens avoid unnecessary rebranding.
- [ ] Android login displays only the Google sign-in control and canonical brand artwork.
- [ ] Plus paywall uses the existing approved design and actual premium brand lockup.
- [ ] Beach/Mountain theme switches change color treatment, not geometry.
- [ ] Dark/photo surfaces have legible logo treatments.
- [ ] Splash, launcher and app-store assets use canonical brand.
- [ ] No logo distortion, clipping, incorrect aspect ratio or duplicate layered branding.
- [ ] The application can render the logo offline.
- [ ] Owner signs off on the final asset comparison before production release.

**Final instruction for any developer or coding agent:** UI screenshots govern layout and visual direction, not logo identity. If a screenshot contradicts the approved brand asset, ALWAYS use the approved asset. Never regenerate a logo from a reference image or invent a replacement.
