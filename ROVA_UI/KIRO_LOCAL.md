# ROVA — Kiro Local master implementation prompt

Act as principal Android engineer, native UI implementation specialist and mobile architect. Build the entire new Android app in this workspace while Kiro Cloud concurrently develops the backend. This is a standalone controlling brief; implement all approved features in concurrent workstreams.

## Binding product specification — 17 December 2026

ROVA is a greenfield offline-first travel discovery application. Quiet Nearby, its core differentiator, helps travellers avoid overcrowded destinations and discover relevant quieter alternatives.

Do not reuse, migrate, refactor, or rely on the previous application, its database or runtime configuration. Retain only approved designs, brand masters and product requirements.

### Approved product scope

| Module | Features |
|---|---|
| Explore | Nearby Favourites, Local Awareness, destination discovery, city/destination search, community footprints |
| Quiet Nearby | Current crowd conditions, quieter alternatives, crowd alerts, map context, Plus-only future crowd predictions |
| Destinations | Real photos, details, crowd conditions, favourites, View on Map, navigation action |
| Offline Maps | Region selection, actual boundaries where available, preview, download progress, saved regions, offline map viewer, offline GPS, storage management |
| Authentication | Approved onboarding, Google-only Android sign-in, name/theme/permission setup, secure sessions and logout |
| Profile | Main Profile, Edit Profile, My Footprints, Wishlist, Notifications, Settings and Privacy, Help and Support |
| Themes | Beach and Mountain preferences; light/dark/system appearance |
| ROVA Plus | Hidden Gems, standalone advanced 3D terrain in maps, future crowd predictions |
| Subscriptions | Monthly India/international plans and customizable-duration Trip Pass |
| Creator Programme | Applications, creator approvals, verified referrals, points and reward eligibility |

Local Awareness is its own Explore feature, NOT Local Experiences. Follow the approved references for its categories and content; build source-backed geographically relevant information. If details or sources are unspecified, record the dependency and do not invent an approved taxonomy or claim live awareness without evidence.

### Explicit exclusions

Do not build, hide behind feature flags, retain as stubs or create APIs/schema for:
- Local Experiences, experience marketplace or booking platform.
- Trekking, GPX import, trail management, elevation profiles, off-route alerts, GPS breadcrumbs.
- Group travel, group location sharing, group messaging or tracking.
- AI itinerary planning/generation.
- Travel agency registration portals. Travel agencies contact ROVA by email using the owner-supplied address.
- Public individual traveller tracking.
Advanced 3D terrain remains a standalone Plus map feature, not a trekking feature.

### Monetization and creator rules

Free: standard Explore and discovery, Local Awareness, current crowd conditions and Quiet Nearby when reliable data exists, standard 2D offline maps, profile, wishlist and footprints.

ROVA Plus: Hidden Gems, advanced 3D terrain, future crowd predictions.
- India monthly: INR 499.
- International monthly: USD 5.
- Trip Pass: INR 100/day, minimum three days, no product-defined maximum.
- Prices and entitlements supplied by server and reconciled with configured billing channel; do not assume unapproved foreign Trip Pass pricing.
- Use the compact approved upgrade/payment popups, not invented full-screen paywalls.
- Initially 100 approved creators; creator application includes Instagram/X audience information, approved creators receive complimentary Plus.
- 1 point per qualifying footprint, 10 per verified referral.
- 2,500 active paying subscribers attributed to one eligible creator qualifies that creator for a sponsored international trip for up to four people; record eligibility for review, do not automatically book.
- Prevent duplicates, fraud and self-referral abuse; support legitimate reversals and audit history.

### Parallel execution — mandatory

Android (Kiro Local) and backend (Kiro Cloud) are separate concurrent implementations. No sequential sprints, no waiting for one screen/domain to finish before assigning others. Use parallel agents when supported and isolate worktrees/branches/module ownership. If agents are unavailable, organize independent workstreams and proceed without blocking other work. Integrate continuously, coordinate changes to common files and interfaces, and resolve conflicts. Run tests concurrently too.

Proceed autonomously on reversible engineering decisions. Missing external credentials, datasets, original logo masters or provider/policy decisions must be recorded as specific blockers; continue unaffected work. Do not silently select paid providers or invent approvals.

No fabricated production data, crowd statistics, destination photos, assumed location, placeholder actions, simulated successful payments or mock repositories in release builds. Isolated test fixtures/contract stubs are allowed only in explicit test/debug environments. Use honest unavailable/loading/error states. Do not automatically deploy or release to production.

### Shared API contract — identical baseline for both workspaces

Maintain a versioned OpenAPI 3.1 file at contracts/openapi.yaml, in a shared repository/artifact. Kiro Cloud owns canonical API implementation and contract publication; Kiro Local consumes the same contract using typed clients. Both begin with this baseline immediately. Do not wait for live backend or independently invent incompatible contracts. Coordinate breaking changes by version, pin the same version/hash, run compatibility checks and contract tests. If a shared repository is not available, exchange the identical exported contract and explicitly coordinate revisions; never claim synchronization without verification.

Conventions: /api/v1, JSON, opaque UUID entity IDs, UTC ISO 8601 timestamps, WGS84 latitude/longitude, currency amounts in integer minor units plus ISO currency, cursor pagination, bearer authentication, standardized HTTP errors with code/message/request_id/optional field errors, explicit nullability, cache freshness metadata and idempotency for retried mutations.

Baseline endpoint groups (define concrete methods and models in OpenAPI):
- /auth/google, /auth/refresh, /auth/logout, /me, /me/preferences, /me/delete
- /explore, /search, /destinations/{id}, /local-awareness, /footprints/community
- /crowds/observations, /crowds/conditions, /crowds/predictions, /quiet-nearby, /crowd-alerts
- /maps/regions, /maps/regions/{id}/manifest, /maps/terrain/manifest
- /wishlist, /footprints, /notifications, /notifications/preferences, /devices/push-token, /support
- /plans, /entitlements, /billing/verify, /billing/webhooks/{provider}
- /creators/applications, /creators/me, /creators/referrals, /creators/rewards

Separate public/authenticated/Plus/ingestion/internal-admin endpoints. Enforce user-scoped authorization and server-authoritative entitlements. Never consider client flags sufficient authorization.

Crowd contract: classify observed/estimated/predicted/unavailable, provide category, estimate only if supported, confidence, as-of time and validity. Missing data is not zero visitors. Use optional, revocable consent for location contributions, minimize retention and suppress small cohorts. Do not expose raw individual coordinates publicly.

Map manifests: region geometry/bounds, version, compatible format, size, checksum, download metadata, attribution/license, applicable entitlement. Downloaded 2D maps work offline without live API; document expiry-aware offline premium entitlement policy separately. Do not claim offline turn-by-turn routing unless real routing data and a verified local routing engine are available.

Every user journey needs loading, empty, offline, stale, permission denied, expired session, and failure states where relevant. Final verification must distinguish implemented-and-tested, implemented-but-not-integrated and externally blocked. Deliver reproducible build/run instructions, environment template without secrets, dependency and feature inventory, test results and remaining blockers. No production release without owner approval.

## Android implementation requirements

### Design and canonical branding

Inspect all owner-attached approved Android screen references, assets, animations and ROVA_LOGO_AND_BRAND_ASSET_RULES.md. Maintain a reference-to-screen inventory. Latest approved layout wins. Match visual hierarchy, colours, typography, spacing, cards, buttons, navigation and motion. Implement adaptive native composables with real interactions, not a clickable screenshot. Never redesign approved screens or invent extra copy/features.

Brand file overrides logos depicted in individual mockups. Use the approved canonical symbol and custom wordmark (selected option 10), with shared vector components; preserve geometry and aspect ratio. Never guess/trace vectors, use generic mountain logos or type a substitute wordmark. If masters are missing, flag that dependency and proceed with unrelated work. Main headers: standalone symbol upper-left, centered wordmark where approved. Inner screens use standard toolbar. ROVA Plus uses canonical brand plus separate Plus label. Exact spelling ROVA and ROVA Plus. Same geometry in both themes.

Beach source palette: Espresso #432719, Burnt Terracotta #BD623E, Warm Ivory #FAF3E7. Approved accessible UI accents may differ as documented. Mountain palette must use owner-approved tokens; proposed colours in brand document are not final approval. Beach/Mountain and light/dark/system are separate settings. Retain semantic crowd colours, readable contrast and reduced-motion behavior. Only authentic authorized destination photos, never AI-generated substitutes presented as real. Honest photo-unavailable state.

### Recommended technical architecture
Kotlin, Jetpack Compose, custom design tokens, Material 3 primitives, MapLibre, Room, Android Keystore-backed sensitive storage, Hilt, Coroutines/Flow, WorkManager, Retrofit/OkHttp or equivalent typed API client. Pin compatible Gradle/dependencies and verify toolchain. Feature-oriented modules: app shell; core/designsystem, brand, network, database, maps, location, security, common; feature/onboarding/auth, explore/localawareness/search, quietnearby, destination, offlinemaps/terrain, profile, wishlist, footprints, notifications, settings/support, plus/billing, creator. Clear interfaces between UI state, domain logic, persistence and network. Use lifecycle-aware state and avoid duplicate components.

### Full functional requirements

**Onboarding and authentication:** approved splash, intro pages, name/theme/permission setup, Android Google-only sign-in over unbranded sunset artwork with native canonical logo overlay. No email/password/phone login or password recovery. Secure session restoration, logout, account deletion, token refresh and revoked-session handling.

**App navigation:** Explore, Quiet Nearby, Offline Maps; Profile access exactly as approved. No Group tab or other unapproved navigation. Ensure all destinations reachable through actual interactive controls, proper back behavior and deep links.

**Explore:** finalized design, Nearby Favourites, Local Awareness, destination discovery, community footprints, Hidden Gems gate and creator/referral entry where approved. City/destination search with debounce, genuine results, appropriate manual location selection when permission is denied; never preselect an assumed user location. Local Awareness uses backend sourced content, agreed category labels and availability.

**Quiet Nearby:** current crowd conditions, freshness/confidence, quieter relevant alternatives, map and destination actions, alert controls and Plus-only predictions. Never make up occupancy percentages; only show percentage when server provides meaningful denominator. Distinguish insufficient/stale evidence from genuinely low crowd. Anonymous aggregate map layer only.

**Destination details and map discovery:** genuine photos, accurate place name/description/location, crowd data, favourite/wishlist toggle synchronized with profile, View on Map, navigation, related destinations/switch controls where approved. Actual search, map pins and cards; no disconnected buttons.

**Offline Maps:** approved library empty/populated, region selection, preview, download progress, offline viewer and map management. Real region boundaries where provided, estimated size, persistent packages, pause/resume/cancel/retry, checksums, atomic installs, interrupted download recovery, duplicate download prevention, update/delete and low-storage handling. Genuine offline rendering and GPS positioning with airplane mode and app restart. Use only authorized offline-compatible map sources and show attribution. No fake download progress, fake district outlines or unsupported offline routing promises.

**Advanced 3D terrain:** real terrain renderer and compatible data/packages when entitled; ordinary map mode remains 2D; compact Plus popup when locked; validate actual 3D rendering, coverage, memory/thermal fallback. No trail or trekking UI.

**Profile:** main/edit profile, My Footprints, Wishlist, Notifications, Settings and Privacy, Help and Support. Real reads/writes, pending sync and error states where appropriate. Theme switching persisted and applied throughout. Permission and privacy controls, account deletion, verified footprint credit, support/contact paths using actual configuration.

**Notifications:** genuine inbox with read/unread state, preferences, deep links to valid destinations/alerts, notification permission and denied/disabled handling, crowd alert subscription controls and configurable push adapter connected to backend. No unnecessary background location.

**ROVA Plus:** approved compact upgrade, plan and trip pass dialogs. Validate duration, use server-supplied catalog and confirmed billing channel, real purchase pending/error/cancel/restore/expiry states, server verification and entitlement sync. Never unlock paid functionality through local flags. Unknown product IDs or keys are explicit integration blockers.

**Creator Programme:** application with Instagram/X fields, approval status, referral/reward dashboard based on verified backend data, accurate progress/eligibility, handling rejected and pending states. Travel-agency contact via configured email only.

### Integration, state, privacy

Use typed models against shared OpenAPI. Configurable local/staging base URL; no assumed production endpoints. All production repositories use genuine API adapters. Isolate test doubles and ensure release builds cannot select mock sources. Handle token refresh concurrency, session revocation, offline sync and bounded caching; no secret/coordinate logs. Use durable locally owned map packages/preferences and pending mutations only when contract allows them. Display stale sourced/crowd data with timestamps and no fake fallback. Coordinate expiry-aware offline premium access with server.

Request location permissions just in time, support denial/revocation and manual search, disclose optional crowd contribution, collect minimally and never scan nearby devices for visitor counts. Validate deep links, redact diagnostics, keep secrets out of APK. Honor reduced motion, text scaling, accessibility labels and touch targets, safe areas, screen sizes and Android process death.

### Concurrent workstreams

Design/brand components; onboarding/auth; Explore/Local Awareness/search; Quiet Nearby/destination/map discovery; Offline Maps/terrain; profile/wishlist/footprints/settings/support; notifications; Plus/creator; network contract; performance/security/testing. Work concurrently with module ownership and continuous integration.

### Acceptance and deliverables

- Complete buildable native project, debug APK, Gradle build instructions.
- Reference-to-implemented-screen inventory and actual running screenshots; document any discrepancies.
- Shared contract version/hash, API wiring matrix, environment setup, brand master provenance.
- Verify unit, Compose UI/navigation, API contract and real integration tests when available.
- Exercise airplane mode, GPS denied, unstable network, expired session, low storage, interrupted downloads, app/process restart, theme/appearance combinations, billing/entitlement expiry.
- Test adaptive responsive layout, accessibility, frame pacing, battery, memory and APK size.
- No broken routes, inert controls, clipping, fabricated content, or excluded features.
- Report executed tests accurately and distinguish unavailable external services from working flows.

Begin concurrent implementation immediately from the approved visual references. Continue independently of backend deployment and never mark unintegrated features as end-to-end verified.
