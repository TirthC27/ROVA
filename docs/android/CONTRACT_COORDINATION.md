# Contract coordination (Android ↔ Kiro Cloud)

Owner: Kiro Local. Kiro Cloud owns `contracts/openapi.yaml` and Android only consumes it. Android never edits `contracts/`, `backend/` or `docs/backend/`.

## Pinned contract

| Item | Value |
|---|---|
| Source | `contracts/openapi.yaml`. Merged read-only from `origin/backend/initial` (commit `f421d54`) into `android/initial`. |
| Version | **0.2.0** |
| SHA-256 | `dbd8af62170e78a4be09e28af11a08a2df9034ccba2f8602fa0393f15750f640`. Matches `contracts/openapi.sha256`, verified locally with `Get-FileHash` on 2026-12-17. |
| Pin file | `android/contract/CONTRACT_PIN` |
| Temporary Android draft | **None in use.** The draft planned before publication was discarded. No code or docs depend on it (ADR-A012). |
| Integration verified? | **No.** Android has not called a running backend. Integration rows stay below `INTEGRATED` until real API tests pass. |

## Model comparison (canonical 0.2.0 vs Android domain/interfaces)

Lane C maintains the detailed model-by-model comparison in the section below. It covers missing endpoints, incompatible models and the Android changes made.

_Comparison in progress (Task 7)._

## Requests and questions for Kiro Cloud

| ID | Topic | Android need | Status |
|---|---|---|---|
| CC-01 | Hidden Gems endpoint | Provided by `GET /api/v1/explore/hidden-gems` | RESOLVED (0.2.0) |
| CC-02 | Points wallet | Provided by `GET /api/v1/creators/rewards`. Points scope is configurable (B-14). | RESOLVED (0.2.0), scope OPEN (B-14) |
| CC-03 | Local Awareness limits and fetch-by-id | Onboarding rules §7 describe a free limit (5 per state/region, no manual refresh, Plus unlimited, safety free). KIRO_LOCAL lists Local Awareness as free with no limit; 0.2.0 has no quota. Android ships no limit (A-LA-01). **Proposal (additive, minor version):** (1) only if the owner confirms the limit, add `LocalAwarenessFeed.access` (null = no limit) `{limit, shown, total_available \| null, window_ends_at \| null, scope: PlaceRef \| null, manual_refresh_allowed, upgrade_available}`, enforced server-side with a stable item set per window, applied to anonymous `public+` callers too; (2) `LocalAwarenessItem.is_critical_safety: boolean = false`, exempt from any limit, or a separate safety category with an authorized source; (3) if Plus lifts the limit, `Features.local_awareness_unlimited` plus a KIRO_LOCAL scope change; (4) always: `GET /api/v1/local-awareness/{report_id}` → `LocalAwarenessItem` so `rova://local-awareness/{id}` and the detail dialog work after process death; (5) optional author avatar. Questions: `research/LOCAL_AWARENESS_REQUIREMENTS.md` "Questions for Kiro Cloud". | OPEN (owner decision for 1–3; item 4 requested now) |
| CC-04 | Trip Pass purchase semantics | The backend implements multi-quantity: 1 unit = 1 day, server rejects < 3 (B-16). Android research is in `research/BILLING_TRIP_PASS.md`. | OPEN |
| CC-05 | Offline entitlement policy | Provided by the Ed25519 offline proof plus `GET /entitlements/keys` (ADR-B009, `docs/backend/OFFLINE_ENTITLEMENTS.md`) | RESOLVED (0.2.0) |
| CC-06 | Crowd percentage denominator | Android shows percentages only when the server sends them | OPEN (Lane C confirms against schemas) |
| CC-07 | Notification read state | Provided by `POST /notifications/{id}/read` and `POST /notifications/read-all` | RESOLVED (0.2.0) |
| CC-08 | Map package format | PMTiles v3 through signed, Range-capable `GET /maps/files/{token}` (ADR-B010) | RESOLVED (0.2.0) |
| CC-09 | Excluded content in server data | Checked against 0.2.0: no enum or path names an excluded feature (`ExploreSection.key` is `nearby_favourites` \| `discover`; Local Awareness categories are `transport` \| `expenses` \| `food`; `experience_tags` are footprint tags, not Local Experiences; plan kinds are `subscription` \| `trip_pass`). The remaining risk is free-text server fields that Android renders verbatim: `DestinationSummary.category` / `category_label` (Wikidata ingestion could bring hiking-trail or tour-operator categories; mockups show "Cabo de Rama Trail"), `ExploreSection.title`, `QuietReason.text`, `PlanOut.name`, `ContactInfo.help_topics`, `NotificationOut.title` / `body`, `Rewards.note`. Request: Kiro Cloud confirms these never carry Local Experiences, booking, trekking/trail, group-travel, itinerary or yearly-plan wording, and that trail-type categories are excluded from ingestion. | OPEN (to confirm) |
| CC-10 | B-25 acknowledgement | Android acknowledges contract **0.2.0** (hash above) on `android/initial`. Consumption is pinned but not yet verified by integration tests. | ACKNOWLEDGED |
| CC-11 | Quiet Nearby, destination and crowd display fields | References draw fields 0.2.0 lacks. Requests: (1) a server-chosen reference place summary in `QuietNearbyResponse` (`origin_destination` as `DestinationSummary`) so the hero does not depend on `/explore` ranking; (2) `travel_minutes` or confirm it stays out; (3) a free "best time" hint, or confirm best time is Plus-only (Android treats it as Plus-only); (4) `QuietAlternative.primary_photo` as a `Photo` with `attribution` instead of the bare `primary_photo_url`; (5) `PredictionWindow.relative_intensity` (0–1) for bar heights inside a level; (6) `timezone` on `PredictionResponse`; (7) a bbox parameter on `GET /destinations` for map pins; (8) confirm `HeatCell` has no radius and the client chooses one. Android meanwhile hides (1–3), fetches detail for (4), uses level-only heights (5), uses `opening_hours.timezone` (6), centre + radius (7). | OPEN |
| CC-12 | Creator programme visibility and referral link | (1) Who should see the Explore "Refer a Friend" card (all users, non-creators, creators)? (2) `CreatorProfile.referral_link` once a verified domain exists (A-LINK-01). (3) Does the server enforce "at least one social profile" on `ApplicationCreate`? (4) Human-readable labels for `audience_range`? (5) Is re-application allowed after `rejected`? | OPEN |
| CC-13 | Route preview data | 0.2.0 has no routing endpoint (only `Navigation.geo_uri`, `offline_routing_available = false`). Proposal: `GET /api/v1/destinations/{id}/route?from_lat=&from_lon=&mode=drive\|walk` → `{mode, duration_minutes, distance_m, summary, polyline, bounds, provider_attribution, as_of}` from an authorized routing provider (owner choice; no paid provider selected). Until then the route preview screen is not registered (A-INV-15). | OPEN |
| CC-14 | Explore home previews and Hidden Gems teaser | `ExploreResponse` has `hidden_gems: available \| plus_required` only, no Local Awareness preview and no Community Footprints preview. The approved hero shows a named gem with a photo. Requests: (1) a non-revealing teaser for free users (`hidden_gems_teaser {cover_photo: Photo, count_nearby?}` or confirmation that the free hero stays blank); (2) optional `local_awareness_preview` (newest items) to save a request. Android meanwhile: blank hero chip for free users, separate `GET /local-awareness?limit=1`. | OPEN |
| CC-15 | Community footprints gaps | (1) `GET /api/v1/footprints/community/{footprint_id}` → `CommunityFootprint` (the backend deep link `rova://footprints/{id}` cannot be resolved otherwise); (2) a presence pre-check or the destination geofence radius so "Verified location" can be shown before submit; (3) photo upload fields (B-18); (4) confirm there is no draft state (Android treats Drafts as a local offline queue); (5) confirm unverified community footprints never appear (the detail screen says "Verified visitors only"). | OPEN |
| CC-16 | Points wallet fields | `LedgerEntry` has `source_type` but no subject name or description, and `Rewards` has no contribution or verified-visit counts. Requests: `LedgerEntry.subject_name` (for example the destination name) and `Rewards.counts {qualifying_footprints, verified_visits}` or confirmation they stay out (Android hides them). Points scope B-14 and values B-19 unchanged. | OPEN |
| CC-17 | Profile, notifications and settings fields | (1) `Me.photo_url` (Android otherwise uses the Google profile photo held on the device); (2) totals for my footprints and wishlist (`FootprintPage.total_count`, `WishlistPage.total_count`) or a `/me` stats block; (3) a `NotificationOut.type` for Local Awareness (setup promises "Crowd and local alerts"; the Settings board shows a Local Awareness item) and confirmation that "offline map ready" stays a client-local event; (4) does push delivery require the `push_notifications` consent in addition to the OS permission?; (5) do `ContactInfo.help_topics` carry answers? (6) align deep-link formats with Android (A-INV-10). | OPEN |
| CC-18 | Offline region search fields | `MapRegion` has no parent or admin name (the reference subtitle "Goa, India"), and no label for `kind`. Requests: `MapRegion.parent_name` (nullable) and either a fixed `kind` vocabulary or a `kind_label`. Android meanwhile shows the country name only. | OPEN |
| CC-19 | Hidden Gems card fields and access | The card draws a gem summary or quote, a named contributor and up/down vote counts. 0.2.0 `DestinationSummary` has none, and footprints are anonymous by design. Requests: (1) a gem `summary` (curated text) on Hidden Gems items; (2) confirm that no contributor identity will be exposed; (3) whether gem votes are wanted at all (Android does not build them); (4) `GET /destinations/{id}` is `public+` and returns `is_hidden_gem = true` places to anyone with the id: confirm this is acceptable or gate gem details. | OPEN |

## Breaking-change handling

Kiro Cloud records changes in the breaking-change log in `docs/INTEGRATION_MATRIX.md`. Android flow when a new version is published:
1. Re-pin the version and hash.
2. Run `verifyContractPin`, the conformance tests and a diff against the previous version.
3. Fix DTOs, mappers and repositories.
4. Update `API_CONSUMPTION.md` and the matrix in the same commit.
