# Contract coordination (Android ↔ Kiro Cloud)

Owner: Kiro Local. Kiro Cloud owns `contracts/openapi.yaml` and Android only consumes it. Android never edits `contracts/`, `backend/` or `docs/backend/`.

## Pinned contract

| Item | Value |
|---|---|
| Source | `contracts/openapi.yaml`. Merged read-only from `origin/backend/initial` (commit `f421d54`) into `android/initial`. |
| Version | **0.2.0** |
| SHA-256 | `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`. Matches `contracts/openapi.sha256`. `verifyContractPin` computes it over LF-normalised bytes, so a Windows checkout with `core.autocrlf=true` gives the same value (verified 2026-12-17). |
| Pin file | `android/contract/CONTRACT_PIN` (`source=../contracts/openapi.yaml`, relative to `android/`) |
| Temporary Android draft | **None.** The draft and its Spectral ruleset were deleted. No code or docs depend on them (ADR-A012). |
| Integration verified? | **No.** Android has not called a running backend. Integration rows stay below `INTEGRATED` until real API tests pass. |

## Model comparison (canonical 0.2.0 vs Android domain and interfaces)

Lane C-contract, 2026-12-17. Scope: the 65 app-facing operations, which are every `/api/v1` operation except `/internal/**`, `/billing/webhooks/**` and `/ingest/**`. Compared against `android/core/model` and `android/core/data/.../Repositories.kt` as they were on `android/initial` (`dd80e56`). Each row names the Android change made in this lane; interface-level changes are listed again, with affected lanes, under [Android interface changes](#android-interface-changes).

### Operations Android needs that are missing from the contract

| Android need | Consumer (planned route) | Contract 0.2.0 | Android change | Coordination |
|---|---|---|---|---|
| Read one Local Awareness tip by id | `LocalAwarenessDetailRoute` opened from a notification or a cold-start `rova://local-awareness/{id}` link, which API_ROUTES.md lists as a server deep link | Feed only (`GET /local-awareness`); no `GET /local-awareness/{report_id}` | `LocalAwarenessRepository.tip(id)` returns the tip from loaded feed pages, otherwise `RovaError.NotFound` | **CC-12** |
| Read one footprint by id | `CommunityFootprintDetailRoute` from a notification or a cold-start `rova://footprints/{id}` link | Lists only; `/footprints/{id}` has PATCH/DELETE but no GET | `FootprintRepository.communityFootprint(id)` returns the item from loaded pages, otherwise `NotFound` | **CC-13** |
| Profile photo upload | `EditProfileRoute` | Not in the contract; `Me` has no photo | `UserProfile.photoUrl` is always null; `ProfileRepository.updatePhoto` returns `NotConfigured("profile_photo_upload")` without a request | Tracked by **B-18**; no new request |
| Photos on footprints and Local Awareness tips | `LeaveFootprintRoute`, Local Awareness post | `photo_url` exists but is always null; no upload operation | Drafts (`FootprintDraft`, `LocalAwarenessTipDraft`) carry no photo | **B-18** |
| Hidden Gem rationale (`summary`, `whyHidden`) | `HiddenGemDetailRoute` | Hidden Gems are plain `DestinationSummary` items | `HiddenGem.summary` is the destination description, `whyHidden` is null | None (destination details are enough) |
| Free Local Awareness quota and manual refresh flag | `LocalAwarenessRoute` | Not in the community-tip model | Quota and `canRefresh` removed from the domain | Existing **CC-03** / A-LA-01 |
| Per-reason point totals and an https referral link | `PointsWalletRoute`, `CreatorDashboardRoute` | Ledger entries only; no link | `PointsWallet.footprintPoints/referralPoints` and `CreatorDashboard.referralLink` are null | B-19, A-LINK-01; no request |

### Contract operations without an Android consumer yet

Every app-facing operation now has a typed Retrofit method (see the endpoint catalogue in `API_CONSUMPTION.md`), and every one is reachable from a published interface. **No screen calls any of them yet.** The planned consumers are:

| Operations | Published interface | Planned route or screen (lane) |
|---|---|---|
| `POST /auth/google`, `/auth/refresh`, `/auth/logout` | `SessionRepository` and `AuthTokenSource` (`:core:session`) | `SignInRoute`, network layer, `SettingsRoute` logout (C-data, E) |
| `GET/PATCH /me`, `GET/PATCH /me/preferences`, `PUT /me/consents/{purpose}`, `GET /me/export`, `POST /me/delete` | `ProfileRepository` | `SetupNameRoute`, `SetupThemeRoute`, `SetupPermissionsRoute`, `PrivacyRoute`, `SettingsRoute`, `EditProfileRoute` (E, H) |
| `GET /explore`, `GET /search`, `GET /destinations`, `GET /destinations/{id}` | `ExploreRepository`, `SearchRepository`, `DestinationRepository` | `ExploreRoute`, `SearchRoute`, `OfflineSearchRoute`, `MapDiscoveryRoute`, `DestinationRoute` (F, G) |
| `GET /explore/hidden-gems` | `HiddenGemsRepository` | `HiddenGemsRoute`, `HiddenGemDetailRoute` (I) |
| `GET/POST /local-awareness`, `PUT/DELETE …/vote`, `POST …/flags`, `DELETE /local-awareness/{id}` | `LocalAwarenessRepository` | `LocalAwarenessRoute`, `LocalAwarenessDetailRoute`, post route proposed (F) |
| `GET /crowds/conditions`, `/crowds/heatmap`, `/crowds/predictions`, `/quiet-nearby`, `GET/POST/DELETE /crowd-alerts` | `CrowdRepository` | `QuietNearbyRoute`, `DestinationRoute`, `CrowdInsightsRoute`, `NotificationPreferencesRoute`, map heat layer (G, D) |
| `POST /crowds/observations` | `CrowdContributionRepository` | No screen: consent-gated background worker after `SetupPermissionsRoute` (C-data) |
| `GET /maps/regions`, `/maps/regions/{id}`, `/maps/regions/{id}/manifest`, `/maps/terrain/manifest` | `MapRegionRepository` | `OfflineSearchRoute`, `OfflineRegionRoute`, `OfflineMapsRoute`, `TerrainRoute` (D) |
| `GET /maps/files/{token}` | `MapsService.downloadMapFile`; Lane D's downloader may fetch `asset.url` directly with `@BaseOkHttpClient` | Offline download worker (D) |
| `GET /wishlist?since=`, `PUT/DELETE /wishlist/{id}` | `WishlistRepository` | `WishlistRoute`, `DestinationRoute` toggle (H, G) |
| `GET/POST /footprints`, `PATCH/DELETE /footprints/{id}`, `GET /footprints/community`, `…/summary`, `PUT/DELETE …/reactions/{kind}` | `FootprintRepository` | `CommunityFootprintsRoute`, `CommunityFootprintDetailRoute`, `LeaveFootprintRoute`, `MyFootprintsRoute`, `DestinationRoute` summary (F) |
| `GET /notifications`, `POST …/{id}/read`, `POST …/read-all`, `GET/PATCH /notifications/preferences`, `PUT/DELETE /devices/push-token` | `NotificationRepository` | `NotificationsRoute`, `NotificationPreferencesRoute`, push token at app start after sign-in (H) |
| `GET /support/contact`, `POST /support` | `SupportRepository` | `HelpSupportRoute` (H) |
| `GET /plans` | `PlansRepository` | `PlusUpgradeRoute`, `PlusPlansRoute`, `TripPassRoute` (I) |
| `GET /entitlements`, `GET /entitlements/keys` | `PlusGate` (`:core:entitlements`) | App-wide gating and offline proof (C-data, Task 11) |
| `POST /billing/verify` | `PurchaseRepository` | Purchase result in `PlusPlansRoute` / `TripPassRoute` (I) |
| `GET /creators/me`, `GET/POST /creators/applications`, `POST …/{id}/withdraw`, `GET/POST /creators/referrals`, `GET /creators/rewards` | `CreatorRepository`, `FootprintRepository.wallet` | `CreatorProgramRoute`, `CreatorApplicationRoute`, `CreatorDashboardRoute`, `PointsWalletRoute`, referral-code entry (route proposed in setup) (I, F) |

### Incompatible or renamed fields

| Android domain (before) | Contract 0.2.0 | Android change |
|---|---|---|
| `Freshness(asOf, validUntil)` | `Freshness {generated_at, as_of, stale_after, max_age_seconds}`; crowd items use `valid_until` | `validUntil` ← `stale_after` (or a condition's `valid_until`). Added `generatedAt`, `maxAgeSeconds`; `cacheableUntil()` helper |
| `CrowdCondition.classification/level/occupancyPercent` | `status`, `level` (null when unavailable), `basis`, `estimated_visitors` (observed only), `reason`, `destination_id` | Added `destinationId`, `basis`, `estimatedVisitors`, `unavailableReason`. A null level becomes `UNKNOWN`. `occupancyPercent` has no contract source and is always null |
| `DestinationSummary.coverPhoto/regionName/travelMinutes`, nullable `location` | `primary_photo`, `place`, no travel time, required `location`; adds `category`, `category_label`, `country_code`, `is_hidden_gem` | `coverPhoto` ← `primary_photo`, `regionName` ← `place.name`, `travelMinutes` always null. Added the new fields |
| `Photo.attribution/license` (strings) | `Photo {id, url, thumbnail_url, width, height, author, attribution{source_name, license_name, license_url, text, source_url}}` | `attribution` ← `attribution.text`, `license` ← `license_name`; added `id`, `thumbnailUrl`, `author`, `credit: Attribution` |
| `Destination.isWishlisted`, `bestTimeText` | `in_wishlist` (null for anonymous); no best time in details (it is the Plus `BestTime`) | `isWishlisted` = `in_wishlist == true`; `bestTimeText` always null. Added `openingHours`, `provenance`, `descriptionAttribution`, `navigation`, `primaryPhoto`, `place`, category fields |
| `ExploreFeed.featured/nearbyFavourites/discovery/localAwarenessPreview/communityFootprintsPreview` | `sections[{key, title, ranking_basis, availability, items}]`, `hidden_gems`, `origin`, `place` | Lists come from the `nearby_favourites` and `discover` sections; previews and `featured` are not in `/explore`. Added `sections`, `hiddenGemsAccess`, `origin`, `place` |
| `SearchResult.kind DESTINATION/AREA` | `type place/destination`, `place`, `destination`, `score` | `AREA` ← `place`; added `place`, `destination`, `score`; `SearchType` filter |
| `MapRegion.bounds/boundaryGeoJson/estimatedSizeBytes/latestVersion/parentName` | `bounds` BBox (min/max lon/lat), `boundary` only in detail, `packages[]`, `boundary_quality`, no parent | BBox → `GeoBounds`; size and version from the latest 2D package; `parentName` null. Added `slug`, `kind`, `countryCode`, `boundaryQuality`, `packages`, `boundaryAttribution` |
| `MapRegionManifest` with one `downloadUrl/sha256/sizeBytes`, `version: String`, `minAppVersion` | `assets[]` (tiles, style, glyphs, sprite; each URL, expiry, size, SHA-256), integer `version`, `min_client_schema`, `entitlement`, `offline_policy` | Kept the old fields for the `tiles` asset; added `assets`, `totalSizeBytes`, `packageId`, `kind`, `minClientSchema`, zooms, `requiresPlus`, `entitlementCheck`, `region`. `minAppVersion` is null |
| `TerrainManifest` (online tile template) | `TerrainManifestResponse {availability, reason, manifest: PackageManifest}` (raster-dem PMTiles package) | New `TerrainAvailability`; `TerrainManifest` deprecated |
| `CrowdHeatCell.radiusMeters/classification` | `HeatCell {destination_id, location, level, status, confidence}`, venue points, no radius | `radiusMeters` = `VENUE_POINT_RADIUS_METERS` (0.0); added `destinationId`, `confidence` |
| `QuietAlternative.relativeReductionPercent/extraTravelMinutes` | Flat alternative with `verification`, `reasons`, `score`, `distance_from_origin_m`, `primary_photo_url` | Both percentages stay null; added `verification`, `reasons`, `score`, `distanceFromOriginMeters` |
| `QuietNearbyResult.reference/insufficientEvidence` | `origin`, `origin_destination_id`, `origin_crowd`, `availability` | `reference` null (no summary); `insufficientEvidence` = `availability == unverified_only`; added the origin fields and `availability` |
| `CrowdRepository.predictions(id, from, to)` | `GET /crowds/predictions?destination_id&day=today|tomorrow` → `PredictionResponse` | Replaced by `forecast(id, day): CrowdForecast` |
| `CrowdAlertSubscription.threshold/enabled` | `trigger_level` `low` / `high`, `created_at`, `last_notified_at` | `threshold` LOW or HIGH only; `enabled` always true; added timestamps |
| `UserProfile.photoUrl` | No photo; adds `setup_required`, `onboarding_completed_at`, `roles`, `is_creator`, `preferences`, `consents` | `photoUrl` null; added the rest |
| `UserPreferences.crowdContributionConsent` | Consent lives in `Me.consents`, changed by `PUT /me/consents/location_contribution` | Local flag only; `syncPreferences` does not send it |
| `NotificationType` (CROWD_ALERT, LOCAL_AWARENESS, FOOTPRINT_STATUS, CREATOR_STATUS, SUBSCRIPTION, SYSTEM) | `crowd_alert, creator_application, creator_reward, subscription, support, community` | Replaced with the contract values plus `UNKNOWN` |
| `NotificationPreferences(crowdAlerts, localAwareness, footprintUpdates, creatorUpdates, subscriptionUpdates)` | `push_enabled, crowd_alerts, community_activity, creator_updates, subscription_updates, quiet_hours_start/end, timezone` | Replaced with the contract fields |
| `SupportRequest(subject, message, contactEmail)` | Adds required `category` and optional `app_version`; returns `SupportCreated` | Added `category` (default OTHER) and `appVersion`; `submit` returns `SupportTicket` |
| `Plan.id/kind/pricePerDay/minDays/maxDays/storeProductId/features` | `code`, `kind subscription/trip_pass`, `price` + `unit=day`, `min_units`, `max_units`, `provider_products`, `purchasable`, `unavailable_reason`; catalogue `billing_account_id` | Mapped; `features` is empty (not per plan in the contract); added `PlanCatalog` |
| `Entitlements.features/source/expiresAt/offlineValidUntil/fetchedAt` | `tier`, `features {3 booleans}`, `entitlements[]`, `plus_until`, `offline_proof`, `offline_valid_until`, `as_of` | Features only when `tier = plus`; added `tier`, `offlineProof`, `grants`; `ADMIN_GRANT` source |
| `CreatorApplicationDraft(instagramFollowers, xFollowers, audienceDescription, contentLinks)` | `full_name`, `contact_email`, handles, `audience_range` enum, `accepted_terms_version` | Replaced with the contract fields |
| `CreatorApplication.decidedAt/rejectionReason`, status without WITHDRAWN | `reviewed_at`, no reason, `withdrawn` status | `decidedAt` ← `reviewed_at`; reason null; added `WITHDRAWN` |
| `CreatorDashboard` (flat counts) | Three endpoints: `CreatorMe`, `ReferralStats`, `Rewards` | Composed by `creatorDashboard(...)`; `referralLink` and `complimentaryPlusUntil` null; added `overview`, `remainingToThreshold`, `tripEligibility` |
| `Referral(id, status: String, …reversalReason)` | Anonymous `ReferralItem {status, attributed_at, converted_at}` | Replaced; no id |
| `Footprint(status PENDING/APPROVED/REJECTED, note, rejectionReason)` | Location-verified at creation: `location_verified`, `visibility`, `experience_tags`, `review`, reaction counts | Replaced; `FootprintStatus` removed |
| `CommunityFootprint(authorDisplayName, note, createdAt)` | Anonymous; `visited_on` date only; tags, counts, `my_reactions` | Replaced |
| `FootprintDraft(destinationId?, note, photoUri)` | `destination_id` required, current fix + accuracy + `observed_at`, tags, review, `share_with_community` | Replaced |
| `PointsWallet.footprintPoints/referralPoints`, `PointsReason.FOOTPRINT_APPROVED/REFERRAL_VERIFIED` | `points_balance`, `recent_entries`, reasons `qualifying_footprint, verified_referral, reversal, adjustment` | Totals nullable and null; reasons renamed, plus `UNKNOWN` |
| `LocalAwarenessInsight`, `InsightQuota`, `InsightSource`, `LocalAwarenessFeed` | Community tips (`LocalAwarenessItem`, `LocalAwarenessFeed`) | Replaced by `LocalAwarenessTip`, `LocalAwarenessTipFeed`, `LocalAwarenessCategory` |
| `WishlistItem.addedAt` | `WishlistEntry.updated_at`, `saved` tombstones, `sync_token` | `addedAt` ← `updated_at`; added `WishlistChange`, `WishlistSyncPage` |

### Semantic differences

- **Local Awareness is community tips with votes and flags (ADR-B011).** Tips have Transport, Expenses and Food categories, a coarsened location (about 110 m), up/down votes, flags and a 30-day validity. Coverage is always `community_reports`: no official or live claim. Posting needs the `community_sharing` consent and a device fix within 5 km. *Android change:* the source-backed insight model was replaced by `LocalAwarenessTip`. The repository gained `post`, `vote`, `removeVote`, `flag` and `delete`. The free quota (CC-03, A-LA-01) stays an open owner question.
- **Points come through `/creators/rewards`.** There is no wallet endpoint. Footprint points scope is a server setting (B-14). *Android change:* `FootprintRepository.wallet()` maps `GET /creators/rewards`, and `CreatorRepository.rewards()` returns the same response with trip progress.
- **Hidden Gems is `/explore/hidden-gems`.** It is Plus-only, takes `lat`/`lon` (no `place_id`) and returns a `DestinationPage`. *Android change:* `HiddenGem.id` is the destination id. A manual area needs a centre, otherwise the call fails with `location_required` without a request. `hiddenGem(id)` reads `GET /destinations/{id}` and returns `NotFound` unless `is_hidden_gem`.
- **Consents use `/me/consents/{purpose}`.** The four purposes are optional and revocable, and each update sends the `policy_version` the user saw (B-13). Revocation has immediate server effects. *Android change:* added `ProfileRepository.setConsent`, plus `ConsentPurpose` and `Consent` on `UserProfile`. The DataStore consent flag stays local-first and is not sent by `syncPreferences`.
- **Wishlist uses `PUT`/`DELETE` with `since` sync.** Both are idempotent without an `Idempotency-Key`. `GET /wishlist?since=<sync_token>` returns only changes, including `saved=false` tombstones. *Android change:* added `WishlistChange` and `WishlistSyncPage` with mappers; `WishlistRepository.sync()` is documented to apply tombstones.
- **Offline entitlement proof.** `GET /entitlements` returns an Ed25519 JWT (`offline_proof`, at most 7 days, never beyond paid access), verified against `GET /entitlements/keys`. *Android change:* `Entitlements.offlineProof` (redacted in `toString`), `OfflineProofKey` and the JWKS mapper. Only OKP/Ed25519/EdDSA/sig keys are kept. Proof verification and `FeatureAccess.OfflineExpired` belong to `PlusGate` (Task 11).
- **Navigation uses `geo_uri`.** Destination details carry `navigation {destination, geo_uri, offline_routing_available=false}`. *Android change:* `DestinationNavigation`. The navigation action hands off the `geo:` URI; no offline routing is offered.
- **Crowd levels are relative.** `estimated` levels compare a place with its own 28-day history, from a non-random contributor sample. Only `observed` data from an authorized source has `estimated_visitors`, and there is never a percentage. *Android change:* `occupancyPercent` is always null. `estimatedVisitors` is kept only for `observed`. A null crowd object, an `unavailable` status or an unknown status maps to `CrowdCondition.Unavailable`, never low. Conditions requested but not returned are unavailable.
- **Location is never assumed.** `/explore` without a location returns empty sections with `location_not_provided`. *Android change:* `AreaSelection.None` never sends a request. Discovery coordinates are rounded to 3 decimals; verification payloads are sent unrounded.
- **Footprints are verified by location, not reviewed.** There is no pending or approved state. *Android change:* the footprint model was replaced.
- **Quiet Nearby verification.** An `unverified` alternative may never be called quieter. *Android change:* an unknown verification is treated as unverified, and a `less_crowded` reason is dropped unless verification is `verified_quieter`.
- **Idempotency is declared on five operations only:** `POST /local-awareness`, `/footprints`, `/support`, `/billing/verify` and `/creators/applications`. *Android change:* `@Idempotent` service methods; no other request gets a key.
- **PATCH bodies are three-state on the server** (`exclude_unset`): an omitted field is unchanged, an explicit `null` clears it. *Android change:* `PatchField` in PATCH DTOs.
- **Deep links.** API_ROUTES.md lists server values `rova://destinations/{id}`, `rova://quiet-nearby`, `rova://creator`, `rova://maps/regions/{id}`, `rova://footprints/{id}`, `rova://local-awareness/{id}`, `rova://notifications` and `rova://plus`. The Android allowlist in `core/navigation` (Lane A) accepts `rova://destination/{id}`, `rova://creator/dashboard` and `rova://offline-maps` instead. *Android change:* none in this lane; it is an Android follow-up for Lane A, not a contract change.
- **Sign-in errors.** The `id_token` 401 codes are sign-in failures, not expired sessions. *Android change:* they map to `RovaError.Forbidden(code)`.

## Android interface changes

Changes to published types and interfaces made by Lane C-contract on 2026-12-17. "Additive" means existing call sites keep compiling: new constructor parameters have defaults and existing parameters are unchanged. "Breaking" items had no consumer on any lane branch when checked (`git grep` over `android/lane-*`).

| Module | Change | Kind | Affected lanes |
|---|---|---|---|
| `core/common` `RovaError` | `Validation` gains `code`, `requestId`, `httpStatus`; `Forbidden` gains `requestId` (all defaulted). No new subtype, so exhaustive `when`s still compile | Additive | A (owner), all feature lanes |
| `core/model` `Freshness` | `generatedAt`, `maxAgeSeconds` | Additive | C-data (cache), all |
| `core/model` `CrowdCondition` | `destinationId`, `basis`, `estimatedVisitors`, `unavailableReason`; `CrowdCondition.unavailable(...)`; new `CrowdBasis`. `CrowdLevel`, `CrowdClassification` and `ConfidenceLevel` are unchanged | Additive | B, G, D |
| `core/model` `CrowdHeatCell` | `destinationId`, `confidence`; `radiusMeters` is `VENUE_POINT_RADIUS_METERS` from the network | Additive | D, G |
| `core/model` `QuietAlternative`, `QuietNearbyResult` | Verification, reasons, score, origin fields, `QuietNearbyAvailability` | Additive | G |
| `core/model` `CrowdForecast`, `BestTimeWindow`, `PredictionDay`, `CrowdObservation`, `CrowdObservationReceipt` | New types | Additive | G, C-data |
| `core/model` `CrowdAlertSubscription` | `createdAt`, `lastNotifiedAt` | Additive | G, H |
| `core/model` `DestinationSummary`, `Destination`, `Photo` | Category, place, country, hidden-gem flag, photo credit, opening hours, provenance, navigation; new `Attribution`, `PlaceRef`, `OpeningHours`, `WeeklyHours`, `DestinationNavigation` | Additive | F, G, I, C-data (wishlist rows) |
| `core/model` `ExploreFeed`, `SearchResult` | Sections, hidden-gems access, origin, place; search place/destination/score; `SearchType`; `localAwarenessPreview` is now `List<LocalAwarenessTip>` | Additive / breaking (preview type) | F |
| `core/model` `MapRegion`, `MapRegionManifest` | Packages, boundary quality, slug, kind; manifest `assets`, `totalSizeBytes`, schema, zooms, `requiresPlus`, `entitlementCheck`. The old single-file fields now describe the `tiles` asset | Additive | D |
| `core/model` `TerrainManifest` | Deprecated; replaced by `TerrainAvailability` | Deprecated | D |
| `core/model` `OfflinePackage` | Unchanged | — | D |
| `core/model` `UserProfile`, `Consent`, `ConsentPurpose`, `UserRole`, `AccountPreferences`, `DistanceUnit`, `DataExport`, `AccountDeletion` | Profile fields plus new types. `UserPreferences` is unchanged | Additive | E, H, C-data |
| `core/model` `NotificationType`, `NotificationPreferences`, `AppNotification.payload` | Enum values and preference fields replaced by the contract's | Breaking | H, C-data (stores `type` verbatim, unaffected) |
| `core/model` `SupportRequest`, `SupportTicket`, `SupportContact`, `SupportCategory` | `category`, `appVersion`; new types | Additive | H |
| `core/model` Local Awareness | `LocalAwarenessInsight`, `InsightCategory`, `InsightSource`, `InsightQuota`, old `LocalAwarenessFeed` removed; `LocalAwarenessTip`, `LocalAwarenessTipFeed`, `LocalAwarenessCategory(Code)`, `TipVotes`, `VoteValue`, `LocalAwarenessTipDraft`, `TipFlagReason` added | Breaking (fundamental) | F, Demo |
| `core/model` Footprints | `Footprint`, `CommunityFootprint`, `FootprintDraft` replaced; `FootprintStatus` removed; `ExperienceTag`, `FootprintVisibility`, `ReactionKind`, `ReactionCounts`, `FootprintUpdate`, `CommunityFootprintSort`, `CommunityExperienceSummary`, `TagCount` added; `PointsWallet` totals nullable; `PointsReason` renamed | Breaking (fundamental) | F, I, Demo |
| `core/model` Plus and creator | `Plan` fields, `PlanCatalog`, `PlanMarket`, `StoreProductRef`; `Entitlements.tier/offlineProof/grants`, `EntitlementGrant`, `OfflineProofKey`; `PurchaseVerification`; `CreatorApplicationStatus.WITHDRAWN`; `CreatorApplicationDraft` and `Referral` replaced; `CreatorOverview`, `CreatorProfile`, `CreatorProgramme`, `ReferralStats`, `ReferralAttribution`, `CreatorRewards`, `TripEligibility`; `CreatorDashboard` gains `overview`, `remainingToThreshold`, `tripEligibility` and `reversedReferrals` becomes nullable | Additive, breaking for the draft, `Referral` and `reversedReferrals` | I, C-data (`PlusGate`), Demo |
| `core/model` Wishlist | `WishlistChange`, `WishlistSyncPage` | Additive | H, C-data |
| `core/data` `ExploreRepository`, `WishlistRepository`, `UserPreferencesRepository` | Unchanged signatures | — | C-data |
| `core/data` `SearchRepository.search` | `type: SearchType = ALL` parameter | Additive (callers) | F |
| `core/data` `DestinationRepository` | `nearby(center, radius, categories, cursor)` | Additive (implementers) | G, C-data |
| `core/data` `CrowdRepository` | `conditionsIn(bounds)`, `forecast(id, day)` replaces `predictions(id, from, to)` | Breaking (predictions) | G, C-data |
| `core/data` `CrowdContributionRepository` | New interface (`POST /crowds/observations`) | New | C-data |
| `core/data` `LocalAwarenessRepository` | `feed(area, categories, cursor)` returns `LocalAwarenessTipFeed`; `tip`, `post`, `vote`, `removeVote`, `flag`, `delete`; `insight()` and `manualRefresh` removed | Breaking (fundamental) | F, C-data |
| `core/data` `FootprintRepository` | `community(..., sort, destinationId)`, `communitySummary`, `create(draft, idempotencyKey)`, `update`, `delete`, `react`, `removeReaction`, `wallet(cursor)` | Breaking (draft type) / additive | F, C-data |
| `core/data` `MapRegionRepository` | `regions(query, cursor, bounds)`; `terrainManifest(regionId): TerrainAvailability` | Breaking (terrain) | D, C-data |
| `core/data` `NotificationRepository` | `inbox(cursor, unreadOnly)`, `markAllRead`, `unregisterPushToken` | Additive | H, C-data |
| `core/data` `ProfileRepository` | `completeOnboarding`, `accountPreferences`, `setConsent`, `exportData`; `deleteAccount` returns `AccountDeletion` | Additive / breaking (return type) | E, H, C-data |
| `core/data` `SupportRepository` | `submit(request, idempotencyKey)` returns `SupportTicket`; `contact()` | Breaking (return type) | H, C-data |
| `core/data` `PlansRepository` | `catalog(market)` | Additive | I, C-data |
| `core/data` `PurchaseRepository` | New interface (`POST /billing/verify`) | New | I, C-data |
| `core/data` `CreatorRepository` | `apply(draft, idempotencyKey)`, `applications`, `withdraw`, `overview`, `rewards`, `applyReferralCode`; `referrals(cursor)` returns `ReferralStats` | Breaking (referrals) / additive | I, C-data |
| `core/network` | New `@BaseOkHttpClient`; `ApiHttpClient`, `AuthHttpClient`, `ApiRetrofit` and `AuthRetrofit` are now RUNTIME-retained; `AuthTokenSource` unchanged; `CrowdContributionClient` removed | Additive | C-data (session binds `AuthTokenSource`), D (downloads), Demo (environment interceptors) |

## Requests and questions for Kiro Cloud

| ID | Topic | Android need | Status |
|---|---|---|---|
| CC-01 | Hidden Gems endpoint | Provided by `GET /api/v1/explore/hidden-gems` | RESOLVED (0.2.0) |
| CC-02 | Points wallet | Provided by `GET /api/v1/creators/rewards`. Points scope is configurable (B-14). | RESOLVED (0.2.0), scope OPEN (B-14) |
| CC-03 | Local Awareness limits | The brief and onboarding rules describe a free limit of 5 insights per region with no manual refresh. The canonical model is community tips (ADR-B011) with no quota; Android follows the contract. See `research/LOCAL_AWARENESS_REQUIREMENTS.md`. | OPEN (owner decision, A-LA-01) |
| CC-04 | Trip Pass purchase semantics | The backend implements multi-quantity: 1 unit = 1 day, server rejects < 3 (B-16). Android research is in `research/BILLING_TRIP_PASS.md`. | OPEN |
| CC-05 | Offline entitlement policy | Provided by the Ed25519 offline proof plus `GET /entitlements/keys` (ADR-B009, `docs/backend/OFFLINE_ENTITLEMENTS.md`) | RESOLVED (0.2.0) |
| CC-06 | Crowd percentage denominator | Confirmed against the schemas: there is no percentage or capacity field. Only `observed` data has `estimated_visitors`. Android never shows a percentage. | RESOLVED (0.2.0) |
| CC-07 | Notification read state | Provided by `POST /notifications/{id}/read` and `POST /notifications/read-all` | RESOLVED (0.2.0) |
| CC-08 | Map package format | PMTiles v3 through signed, Range-capable `GET /maps/files/{token}` (ADR-B010) | RESOLVED (0.2.0) |
| CC-09 | Excluded copy | The server must not return experience content in `/explore`. `ExploreSection.key` is only `nearby_favourites` or `discover`, but `category` is free text. | OPEN (to confirm) |
| CC-10 | B-25 acknowledgement | Android acknowledges contract **0.2.0** (hash above). The typed client and conformance tests pass against it; no integration test has run. | ACKNOWLEDGED |
| CC-11 | Quiet Nearby photo credit | `QuietAlternative` has only `primary_photo_url`, without the attribution that `Photo` carries elsewhere. Android shows licensed photos only with their credit. **Question:** does this URL need attribution? If yes, either add `primary_photo: Photo \| null` (additive), or Android fetches `GET /destinations/{id}` per card. Until then Android maps the URL with no credit, and the UI must not show it uncredited. | OPEN (question) |
| CC-12 | Single Local Awareness tip | API_ROUTES.md lists `rova://local-awareness/{id}` as a notification deep link, but there is no `GET /local-awareness/{report_id}`. Android cannot open the tip on a cold start (notifications must deep-link to valid destinations). **Request:** an additive `GET /api/v1/local-awareness/{report_id}` → `LocalAwarenessItem` (`public+`, 404 when expired or hidden), or confirm that the link is never sent. | OPEN (request) |
| CC-13 | Single footprint | Same problem for `rova://footprints/{id}` and `CommunityFootprintDetailRoute` on a cold start: `/footprints/{footprint_id}` has no GET. **Request:** an additive `GET /api/v1/footprints/community/{footprint_id}` → `CommunityFootprint` (anonymous, community-visible only), or confirm that the link is never sent. | OPEN (request) |

## Breaking-change handling

Kiro Cloud records changes in the breaking-change log in `docs/INTEGRATION_MATRIX.md`. Android flow when a new version is published:
1. Re-pin the version and hash in `android/contract/CONTRACT_PIN`.
2. Run `./scripts/gw.ps1 :core:network:verifyContractPin :core:network:testDebugUnitTest`. `ContractConformanceTest` lists every method, path, parameter, property, nullability and enum difference, plus any app-facing operation without a Retrofit method. `ResponseDecodingTest` decodes the contract's examples and generated samples of every response.
3. Fix DTOs, mappers and services, then repositories and model if needed.
4. Update `API_CONSUMPTION.md` (endpoint catalogue), this file and the matrix in the same commit.
