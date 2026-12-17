# Development status (shared)

Kiro Local maintains the Android section and Kiro Cloud maintains the Backend section. Each section reflects what is actually implemented and tested, never planned or assumed success.

**Status values:** `NOT_STARTED`, `IN_PROGRESS`, `IMPLEMENTED`, `BLOCKED`, `READY_FOR_INTEGRATION`, `INTEGRATED`, `VERIFIED`.

Last updated: 2026-12-17 by Kiro Local.

---

## Android (Kiro Local)

Branch: `android/integration` (local only, not pushed). Code: `android/`. Docs: `docs/android/`.

Execution model: dependency-aware lanes with module ownership (`docs/android/MODULE_OWNERSHIP.md`). Lanes run as parallel agent batches. Sequencing follows real dependencies only.

| Task | Lane | Description | Status | Notes |
|---|---|---|---|---|
| 1 | A | Environment verification and scaffold | IMPLEMENTED | `docs/android/ENVIRONMENT_SETUP.md`. `assembleDebug` passes. compileSdk is 37.2 after verification (ADR-A003). |
| 2 | A | Modules, architecture rules, published interfaces | IMPLEMENTED | 36 modules. Module-graph rules are enforced. Domain models, repository, session, entitlement, location and map interfaces are published. The three tab destinations are temporary scaffolds. |
| 3 | B | Screen inventory and blocker register | IN_PROGRESS | `docs/BLOCKERS.md` started. `SCREEN_INVENTORY.md` is pending. |
| 4 | C | Contract pin or Android draft | NOT_STARTED | The canonical contract is absent (BLK-API-01). |
| 5 | B | Design system | IN_PROGRESS | Task 2 baseline tokens and components exist. |
| 6 | B | Brand components | IN_PROGRESS | Placeholder components exist. Masters are missing (BLK-BRAND-01). |
| 7 | C | Network client | NOT_STARTED | `AuthTokenSource` interface published |
| 8 | C | Database, preferences, secure storage | NOT_STARTED | |
| 9 | D | Location and permissions | NOT_STARTED | Interfaces published |
| 10 | D | Maps core and open-data dev map stack | NOT_STARTED | Interfaces published |
| 11 | C | Session and entitlements | NOT_STARTED | Interfaces published |
| 12 | A | App shell and navigation | IN_PROGRESS | Bottom navigation and NavHost with feature entries. The start gate is pending. |
| 13 | E | Splash and onboarding intro | NOT_STARTED | |
| 14 | E | Google-only sign-in | NOT_STARTED | BLK-AUTH-01 |
| 15 | E | Setup: name, theme, permissions | NOT_STARTED | |
| 16 | F | Explore home | NOT_STARTED | BLK-COPY-01 |
| 17 | F | Search | NOT_STARTED | |
| 18 | F | Local Awareness | NOT_STARTED | BLK-LA-01 |
| 19 | F | Community footprints and My Footprints | NOT_STARTED | |
| 20 | G | Destination details | NOT_STARTED | |
| 21 | G | Quiet Nearby | NOT_STARTED | |
| 22 | G | Map discovery wiring | NOT_STARTED | |
| 23 | D | Offline Maps library, region, download | NOT_STARTED | |
| 24 | D | Offline viewer and offline GPS | NOT_STARTED | |
| 25 | D | Advanced 3D terrain (Plus) | NOT_STARTED | Renderer verification pending |
| 26 | H | Profile, Edit Profile, Settings/Privacy | NOT_STARTED | |
| 27 | H | Wishlist and Help/Support | NOT_STARTED | BLK-CONTACT-01 |
| 28 | H | Notifications | NOT_STARTED | BLK-PUSH-01 |
| 29 | I | ROVA Plus popups and billing (Trip Pass research first) | NOT_STARTED | BLK-BILL-01, BLK-BILL-02 |
| 30 | I | Hidden Gems | NOT_STARTED | CC-01 |
| 31 | I | Creator Programme | NOT_STARTED | |
| 32 | J | Security and privacy hardening | IN_PROGRESS | Backup and data-extraction rules exclude tokens, caches and map packages. Deep-link allowlist is in place. |
| 33 | C | Contract compatibility and integration | NOT_STARTED | |
| 34 | J | Accessibility, performance, resilience | NOT_STARTED | |
| 35 | All | Verification and deliverables | NOT_STARTED | |

### Feature classification (Task 35 categories)

Every feature is classified as one of: implemented-and-tested, implemented-but-not-integrated, or externally blocked. No feature is end-to-end verified yet.

---

## Backend (Kiro Cloud)

_Owned by Kiro Cloud. Backend status is not present in this checkout. Android does not assume any backend endpoint exists._
