# ROVA — Mountain Theme Design Rules

**Status:** Proposed Mountain palette (Misty Pine); final palette selection pending.  
**Scope:** Shared Android application theme system, not a separate Mountain application.

## 1. Design tokens

| Token | Light mode (Misty Pine) | Use |
|---|---|---|
| background | #EEF1ED | Main screen background |
| primary | #25493F | Primary buttons, selected navigation, brand accents |
| surfaceSecondary | #DEE5DB | Secondary surfaces and soft highlights |
| textPrimary | #263D32 | Primary text and icons |
| accentMuted | #A5B299 | Decorative and non-semantic accents |
| surfaceCard | #F7F8F3 | Cards and elevated surfaces |

These are proposed implementation colors; validate contrast and finalize a complementary dark-mode token set before release. Do not use brand accent tokens for semantic status indicators.

## 2. Visual consistency

- Preserve every approved Beach theme layout, spacing, card dimension, typography, icon size, animation and functional interaction.
- Replace terracotta brand accents with forest green and blush surfaces with misty ivory and sage.
- Preserve ROVA's original wordmark and brand mark, organic curved image cards, subtle dot-matrix accents, topographic patterns, rounded components and technical monospace typography where approved.
- Do not introduce new layout variants merely because a different theme is active.
- Adapt tint, elevation and borders through shared tokens, not per-screen hardcoded colors.
- Support light and dark appearance independently from Beach or Mountain theme selection.

## 3. Photography and illustration

- Use natural colors in destination photography; do not apply a green tint or filter.
- Use mountain, forest and alpine motifs for decorative backgrounds, onboarding illustrations and empty states where appropriate.
- Actual destination photographs must depict their labeled locations; generated examples are mockup assets only.
- Decorative mountain imagery must not replace real location-specific content.
- Preserve readable contrast on photographic overlays.

## 4. Semantic colors remain independent

| State | Semantic color |
|---|---|
| Low crowd | Green |
| Moderate crowd | Amber |
| High crowd | Red/coral |
| Success | Green |
| Error | Red |
| Unknown or insufficient crowd data | Neutral, visibly labeled |

Use the same semantic tokens in both themes. Include text or icons as well as color. Never recolor a high-crowd indicator to forest green merely because Mountain theme is selected.

## 5. First-time personalization

1. Android Google sign-in.
2. Three existing onboarding introduction screens, skippable.
3. Confirm or edit display name, prefilled from Google where available.
4. Choose Beach or Mountain visual identity.
5. Permission setup.
6. Enter ROVA.

A returning user should not repeat completed onboarding. Theme preference is not a gender question and does not determine destination recommendations. A user can change their preference later in Settings.

## 6. Implementation rules

- Use one shared component library and centralized semantic/design tokens for both themes.
- Apply theme changes across Explore, Quiet Nearby, Offline Maps, Profile, ROVA Plus, Settings and other relevant screens and dialogs.
- Persist the selected theme across app restarts; if synchronized to an account, provide a local fallback for offline startup.
- Switch theme without resetting navigation, saved places, offline maps, subscriptions or other user data.
- Keep map readability, map attribution and crowd heatmap semantics intact.
- Adapt to system text scaling and reduced-motion preferences.
- Select destinations using real location and relevant filters, not visual theme. A Mountain user visiting Goa must still see nearby beaches.
- Do not reintroduce group travel, location sharing or trekking.

## 7. Acceptance checklist

- [ ] Mountain theme visually matches the approved Beach layout without layout drift.
- [ ] UI accent colors update consistently across all screens and states.
- [ ] Crowd and error/success semantics remain identical across themes.
- [ ] Actual destination photos keep natural colors.
- [ ] Theme persists after restart and while offline.
- [ ] Switching themes does not alter content, data, navigation or subscription access.
- [ ] Light and dark modes remain independently selectable and legible.
- [ ] First-time name and theme selection flow works without unnecessary friction.
- [ ] No removed features are introduced.
- [ ] Final palette and dark-mode tokens approved before production release.

**Principle:** Same application. Same functionality. Same layouts. Different visual identities.
