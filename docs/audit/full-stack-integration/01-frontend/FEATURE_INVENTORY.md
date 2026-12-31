# Android feature inventory (Agent A)

Snapshot `21b66d1`, 38 Gradle modules. Status describes Android code only and is statically verified; nothing was run. `FEAT` IDs come from `ID_REGISTRY.json`; Agent D owns that list.

Status values: **Wired** (UI, ViewModel, repository and API call exist), **Partial** (a user-visible part is missing or broken), **UI only**, **Missing**, **Deferred**.

| ID | Feature | Android status | What a user can do | What is missing or broken | Findings |
|---|---|---|---|---|---|
| FEAT-001 | Start gate, shell, deep links | Partial | Splash, gate, tabs, offline banner, session-expiry redirect | No demo ribbon; release configuration empty | 509, 525 |
| FEAT-002 | Intro | Wired | 3 pages, skip to setup | none found | |
| FEAT-003 | Sign-in (Google only) | Partial | Credential Manager sign-in; demo accounts in demo | Terms and Privacy not openable; needs web client ID | 502, 509 |
| FEAT-004 | Account setup | Partial | Name, theme, location and notification prompts | No crowd-consent choice; notifications never delivered | 501, 505, 537 |
| FEAT-005 | Explore | Partial | Change area, search, Hidden Gems hero, cards to Local Awareness, Footprints, Creator | No destination cards; no notifications entry; area cannot be cleared | 500, 510, 522 |
| FEAT-006 | Quiet Nearby and crowd insights | Partial | Hero places, quieter alternatives, navigate hand-off, save, quiet alerts, insights, Plus forecast | Alert delivery; estimate labelling; expiry refresh; request fan-out | 505, 511, 513, 514, 523, 524 |
| FEAT-007 | Offline maps | Wired | Search regions, download, pause/resume, view offline, search places, route preview | 3D; needs server packages and a map style for online previews | 506 |
| FEAT-008 | Search and area picker | Wired | Debounced search, paging, pick area | 80-character limit, no retry, no "current location" | 500, 528, 529 |
| FEAT-009 | Local Awareness | Partial | Read, filter, vote, report, delete own, post with sticker or photo | Placeholder policy version; no refresh; pending photo broken | 503, 512, 521, 526 |
| FEAT-010 | Community Footprints and points | Partial | Create at place, share, react, edit, delete, wallet, reward redemption | No report action; no authors; referral points unobtainable | 504, 508, 539 |
| FEAT-011 | Hidden Gems | Deferred | Plus swipe stack, save, open | Incompleteness is not a defect (§31.1). See `TMP/hidden-gems/A.md` | 536 (effect on Explore) |
| FEAT-012 | Destination and map discovery | Wired | Photos with credit, crowd, navigate, save, related, footprint, map | Stale open status; original-size photos | 515, 527, 534, 535 |
| FEAT-013 | 3D terrain | Missing | Button only | Module is empty | 506 |
| FEAT-014 | Profile | Partial | See name, email, counts; edit name | No photo (contract has none); no public profile | 508 |
| FEAT-015 | Saved places | Partial | Save offline, list, filter, undo | No crowd or distance; sync timing | 516, 517 |
| FEAT-016 | Notifications | Partial | Inbox, mark read, preferences, alert list | No push; no unread badge | 505, 521, 531 |
| FEAT-017 | Settings and privacy | Partial | Theme, appearance, consents, export, delete account, venue detection | No legal links; preferences not downloaded; permission changes not reported | 502, 503, 518, 519 |
| FEAT-018 | Help and support | Wired | Contact info, send request, email | Topics have no content | |
| FEAT-019 | ROVA Plus and Trip Pass | Partial | See plans and prices from the server | Cannot buy in live builds; advertises 3D terrain | 506, 507 |
| FEAT-020 | Subscription | Partial | See entitlement; open Play management | Depends on billing | 507 |
| FEAT-021 | Creator programme | Partial | Apply, withdraw, dashboard with code | No referral redemption; applications wait on published terms | 504 |
| FEAT-022 | Debug tools | Not reachable | none | Routes declared, not registered | |

## Capabilities without their own route

| Capability | Where | Status |
|---|---|---|
| Venue presence detection (geofences, background location, heartbeats) | `core/data/presence` | Wired, opt-in only from Privacy |
| Offline entitlement proof | `core/entitlements` | Wired |
| Offline wishlist queue and notification read receipts | `core/data/wishlist`, `notifications` | Wired; start-up hook not called |
| Read-through DTO cache | `core/data/cache` | Wired, offline fallback only |
| Token refresh, secure token store | `core/network/auth`, `core/security` | Wired |

## Platform facts

- `minSdk` 26, `targetSdk` 36, `compileSdk` 37.2 (`android/build-logic/convention/src/main/kotlin/com/rova/buildlogic/RovaBuild.kt:23-26`). The task context mentions minSdk 33; no such change is in this snapshot. This is a product-owner decision already recorded by Phase 0.
- Flavours: `demo` (debug only) and `live`. Both use the same network repositories; demo points at a backend in demo mode.
