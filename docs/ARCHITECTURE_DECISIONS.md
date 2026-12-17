# Architecture decisions (shared)

Both agents record decisions here. Kiro Local owns `ADR-A*` entries (Android) and Kiro Cloud owns `ADR-B*` entries (backend). Entries that affect the shared contract or the other side must also go in `docs/android/CONTRACT_COORDINATION.md` or the backend equivalent, and the other agent must be notified.

Status values: `PROPOSED`, `ACCEPTED`, `SUPERSEDED`, `PENDING_OWNER_APPROVAL`.

---

## Android (Kiro Local)

### ADR-A001: Multi-module Gradle project with convention plugins
- **Status:** ACCEPTED (2026-12-17)
- **Decision:** `android/` contains `app`, 15 `core/*` modules and 20 `feature/*` modules. Shared build configuration lives in the `build-logic` convention plugins `rova.android.application`, `rova.android.library`, `rova.android.compose`, `rova.android.hilt`, `rova.android.feature` and `rova.root`.
- **Rules enforced at configuration time:** a feature never depends on another feature. `:core:testing` is reachable only from debug and test configurations, so release and staging builds cannot select fixtures. A deliberate feature-to-feature dependency was added, the build failed, and the change was reverted.
- **Why:** the lanes can work in parallel with isolated module ownership.

### ADR-A002: AGP 9.5.3, Gradle 9.6.0, built-in Kotlin
- **Status:** ACCEPTED
- **Decision:** use the latest stable AGP with built-in Kotlin. Build logic compiles against the AGP API only and applies the Kotlin, KSP and Hilt plugins by ID. This is because Gradle 9.6 embeds Kotlin 2.3.21 and cannot compile against newer Kotlin plugin metadata.

### ADR-A003: compileSdk 37.2, targetSdk 36, minSdk 26
- **Status:** ACCEPTED (compatibility verification result)
- **Context:** compileSdk 36 and targetSdk 36 were approved for development, subject to compatibility verification.
- **Finding:** the first build failed `checkDebugAarMetadata` in 74 places. Compose UI 1.13.1 needs compileSdk ≥ 37.1, and lifecycle 2.11.1 and OkHttp 5.5.1 need ≥ 37.
- **Decision:** compileSdk 37 with minor level 2 (platform `android-37.2`, installed). targetSdk stays at the approved 36, so runtime behaviour does not change. minSdk stays at 26.
- **Alternative rejected:** downgrading the whole AndroidX/Compose/OkHttp stack to older releases. That gives older security fixes and more work for no product benefit.

### ADR-A004: Kotlin 2.4.21 instead of 2.5.0
- **Status:** ACCEPTED
- **Finding:** `:app:hiltJavaCompileDebug` failed with "Provided Metadata instance has version 2.5.0, while maximum supported version is 2.4.0" on Hilt 2.61, the latest release.
- **Decision:** pin KGP, the Compose compiler and the serialization plugin to 2.4.21. Revisit when Dagger/Hilt ships kotlin-metadata 2.5 support.

### ADR-A005: Build outputs outside OneDrive
- **Status:** ACCEPTED
- **Decision:** when the project path contains `OneDrive`, `rova.root` redirects build directories to `%LOCALAPPDATA%\rova-android-build`. Sources stay in the repository. Override with `-Prova.buildRoot`.

### ADR-A006: Domain models and repository interfaces published first
- **Status:** ACCEPTED
- **Decision:** `:core:model` holds the domain types (crowd classification, freshness, money in minor units, and so on). `:core:data` publishes repository interfaces. Session, entitlement, location and map interfaces live in their own core modules. Feature lanes build UI, state and tests against these interfaces straight away. Implementations land in the same modules without changing the interfaces.
- **Why:** this meets the requirement that feature work must not wait for the shell or design system.

### ADR-A007: Interim typography
- **Status:** PENDING_OWNER_APPROVAL
- **Decision:** typography tokens expose configurable families. The interim values are the platform sans-serif for display and body text and the platform monospace for technical labels. IBM Plex Mono is only a recorded candidate. No unapproved font is bundled.

### ADR-A008: Contract consumption with hand-written typed client and conformance tests
- **Status:** ACCEPTED (Android side; contract ownership unchanged)
- **Decision:** `:core:network` defines Retrofit service interfaces and kotlinx.serialization DTOs that mirror the pinned OpenAPI document. A JVM conformance test parses the pinned YAML and fails when a service method's HTTP method or path, or a DTO's property names, are missing from the contract.
- **Why not openapi-generator:** its Kotlin generator only partly supports OpenAPI 3.1 (nullable type arrays, `const`, `$ref` siblings), and its supporting files conflict with Retrofit 3 and kotlinx.serialization. The canonical document's style is not known yet. Conformance tests catch drift with the same precision and keep the client stable.
- **Contract source order:** `../contracts/openapi.yaml` (canonical, Kiro Cloud), then `android/contract/openapi.android-draft.yaml` (temporary Android draft, never published as canonical).

### ADR-A009: Offline map packages in a separate Room database
- **Status:** ACCEPTED
- **Decision:** `:core:maps` owns its own Room database for offline package bookkeeping. `:core:database` holds the general caches, wishlist, the pending-mutation queue and the notification cache. This keeps lane ownership separate and lets map packages be cleared independently.

### ADR-A010: Brand and illustration placeholders are debug-visible and fail release checks
- **Status:** ACCEPTED
- **Decision:** until owner-approved masters exist (BLK-BRAND-01, BLK-ART-01, BLK-ART-02), brand slots render a labelled "BRAND ASSET PENDING" box, illustration slots render "illustration pending", and the launcher icon is a neutral non-logo square. Release brand checks fail while any of these are in use. Nothing is traced, typed or generated as a substitute logo.

### ADR-A011: Interim application ID `com.rova.app`
- **Status:** PENDING_OWNER_APPROVAL (BLK-RELEASE-01)
- **Decision:** use `com.rova.app`, with the `.debug` and `.staging` suffixes, for development only. The ID cannot be changed after the first Play upload, so the owner must confirm it before then.

---

## Backend (Kiro Cloud)

_Owned by Kiro Cloud. No backend decisions are present in this checkout._
