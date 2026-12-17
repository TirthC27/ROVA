# Component registry

Owner: Kiro Local (Lane B owns `core/designsystem` and `core/brand`). Every shared UI component is listed here with its module, purpose and status. Features use these components and do not create parallel versions.

Status values: `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `VERIFIED`.

## Theme and tokens (`core/designsystem/theme`)

| Token set | Source | Approval | Status |
|---|---|---|---|
| Beach light colours | Brand rules (Espresso #432719, Burnt Terracotta #BD623E, Warm Ivory #FAF3E7) plus the documented accents (#A9433E, #F5E9E6) and illustration tokens (#8C9572, #80ABA7) | Approved | IN_PROGRESS (Task 2 baseline. Task 5 adds contrast verification.) |
| Beach dark colours | Derived | Proposed, pending approval (BLK-BRAND-02) | IN_PROGRESS |
| Mountain light colours (Misty Pine) | Mountain theme rules | Proposed, pending approval (BLK-BRAND-02) | IN_PROGRESS (Task 5 makes the source configurable) |
| Mountain dark colours | Derived | Proposed, pending approval | IN_PROGRESS |
| Semantic colours (crowd low/moderate/high/unknown, success, error, warning) | Mountain theme rules §4 | Theme-independent | IN_PROGRESS |
| Typography | Interim platform sans-serif and monospace (ADR-A007) | Pending font approval (BLK-BRAND-03) | IN_PROGRESS |
| Spacing / shape / motion (reduced motion flag) | Onboarding rules §3 and §5 | n/a | IN_PROGRESS |

## Components

| Component | File | Purpose | Status |
|---|---|---|---|
| `RovaTheme` | `theme/RovaTheme.kt` | Root theme. Beach/Mountain × light/dark/system are independent settings. | IN_PROGRESS |
| `RovaPrimaryButton`, `RovaSecondaryButton` | `component/Buttons.kt` | Pill buttons with a 48 dp minimum touch target | IN_PROGRESS |
| `RovaNextButton` | `component/Buttons.kt` | Circular onboarding next-arrow button (56 dp) | IN_PROGRESS |
| `RovaMainHeader` | `component/Chrome.kt` | Main tab header: brand slot on the left, actions on the right | IN_PROGRESS |
| `RovaToolbar` | `component/Chrome.kt` | Inner-screen title and back toolbar | IN_PROGRESS |
| `RovaStateView`, `StateViewKind` | `component/StateViews.kt` | Loading, empty, offline, stale, permission denied, session expired, not configured and error states | IN_PROGRESS |
| `RovaStatusBanner` | `component/StateViews.kt` | Offline or stale banner showing the as-of time | IN_PROGRESS |
| `CrowdBadge`, `crowdColor` | `component/Crowd.kt` | Semantic crowd label with a dot. Unavailable data is never shown as low. | IN_PROGRESS |
| `RovaCard` | `component/Surfaces.kt` | Card surface | IN_PROGRESS |
| `PhotoUnavailable` | `component/Surfaces.kt` | Honest "photo unavailable" state | IN_PROGRESS |
| `RovaProgressDots` | `component/Surfaces.kt` | Onboarding progress. The active dot is wider, so state is not shown by colour alone. | IN_PROGRESS |
| `RovaCompactDialog` | `component/Surfaces.kt` | Compact Plus popups | IN_PROGRESS |
| `RovaBackground`, `RovaSectionHeader` | `component/Surfaces.kt` | Screen root and section header | IN_PROGRESS |

## Brand (`core/brand`)

| Component | Purpose | Status |
|---|---|---|
| `RovaBrandPaths` | Single canonical geometry source. `hasApprovedMasters = false` (BLK-BRAND-01). | BLOCKED (masters missing) |
| `RovaBrandMark`, `RovaWordmark`, `RovaBrandLockup`, `RovaPlusLockup` | Canonical brand components. They render the labelled "BRAND ASSET PENDING" placeholder until masters exist. | IN_PROGRESS |
