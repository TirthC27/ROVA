# Hidden Gems development status

**Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED** (spec §31.1). It stays in this state until the product owner explicitly approves completing it. Nothing here is a launch defect or launch blocker, and none of it counts in readiness figures. It has no task in the current roadmap. No change to its code or UI is recommended now.

Written by Agent K from the Hidden Gems notes of Agents A to I (`.agents/tasks/rova-full-stack-audit/hidden-gems/`) and the phase reports. Snapshot `21b66d148f5c474e3d59be78e90ea65ceed542bf`. Feature ID FEAT-011, journey S17-04 (JOURNEY-2004).

## 1. Existing implementation

### Android

- `HiddenGemsRoute` / `HiddenGemsScreen` (SCREEN-017), module `android/feature/hiddengems/`: swipe stack with skip, save, unsave, restart, open destination and photo credit.
- States: loading, empty, error, offline, locked (Plus), area required, offline entitlement expired.
- Data: `GET /explore/hidden-gems` with `limit=50` and a cursor; the next page loads when 2 cards remain. The first page is cached per area; a 403 drops the cache, so a lapsed Plus user sees no stale page.
- Gating: `PlusGate(HIDDEN_GEMS)`. Saves use the normal wishlist.
- Entry point: the Explore hero only. Plus users see the first gem; free users see artwork that opens the Plus dialog; checking, offline-expired and unknown states leave it inert and send no request.
- Location: rounded query point (3 decimals) or chosen area. Without either it asks for an area.
- Tests: 2 test files (19 `@Test` annotations) under `feature/hiddengems/src/test`, not run (no Android SDK).

### Backend and database

- Storage is one flag: `destinations.is_hidden_gem boolean NOT NULL DEFAULT false`, partial index `ix_destinations_hidden_gem` (`backend/app/domains/discovery/models.py`).
- `GET /api/v1/explore/hidden-gems` (Plus): nearest first within 50 km, distance cursor (`backend/app/domains/discovery/router.py`).
- `ExploreResponse.hidden_gems` is `available` or `plus_required`.
- Curation: `PATCH /api/v1/internal/admin/destinations/{id}`; the demo seed marks up to 10 Goa places. No importer or migration sets the flag, so a live database starts with 0 gems.
- Entitlement flag `features.hidden_gems`, listed in the offline entitlement proof.
- Not stored: curator, reason, curation date, order or editorial text. Changes are only in `audit_events`.
- The `hidden_gem` footprint experience tag is a separate user tag; it feeds the community `discoveries` sort.

### Contract compatibility

Every Hidden Gems field record is COMPATIBLE. Runtime: a free user gets 403 `plus_required` (TEST-2508, TEST-3500); a Plus user gets 200 and the Android DTOs decode it (TEST-2503); the Android request is accepted (TEST-2504); the demo returned 5 gems near the simulated location (TEST-3510). Android rendering was not run (TEST-3516 BLOCKED).

### Performance and cost

10 SQL statements for both `limit=50` and `limit=1` (TEST-4000). No BestTime call (TEST-4009). No image prefetch.

## 2. Effects on launch features (reported normally)

| Effect | Severity | Where |
|---|---|---|
| Explore loads a 50-item Hidden Gems page to show one hero card, for Plus users, on every load and refresh (about 19,964 bytes against 1,470 for one item with 20 gems) | P3, FINDING-536 (roadmap B9-2: request fewer items; no Hidden Gems behaviour changes) | `ExploreViewModel.kt` |

No crash, navigation error, paid call or failure in another launch feature caused by Hidden Gems code was found (static reading and server runtime; no device run).

Product-owner questions while it is deferred (not defects):

- The Explore hero, onboarding page 2 ("Discover hidden gems.") and the Plus benefit list still promote it. Keep, label "coming soon", or leave unchanged?
- Sell ROVA Plus with this benefit listed? Neither of the other two Plus benefits works today (FINDING-5501, decision D4).

## 3. Remaining development work

| Area | Remaining |
|---|---|
| Product | Curation criteria; what completes the feature; whether free users may know which places are gems |
| Content | Curated gems per launch area, each with a credited photo and description |
| Database | Curation record (curator, reason, date, order) if wanted |
| Backend | Validate the endpoint's cursor fields (a malformed cursor gives 500, this endpoint only); curation tooling; decide whether `is_hidden_gem` stays in every `DestinationSummary` |
| Gating | Today Quiet Nearby, search and lists also return gems to free users; only the dedicated list is Plus-only. Decide whether to keep that |
| Contract | No "why it is hidden" or summary field (Android sets both null); no category filter; `lat`/`lon` only, no `place_id` |
| Android | No gap found that blocks the existing screen. Product open points: vote buttons and save semantics, contributor identity, teaser data for free users |
| Verification | Build, run Android tests, run the journey on a device |

## 4. Dependencies

| Dependency | Why |
|---|---|
| Destination photo and description enrichment (FINDING-3000, roadmap B0-2) | A photo-led swipe stack needs credited photos; Android hides photos without a credit |
| Catalogue per launch area (B0-1) | Curation needs stable destination IDs from the canonical dump |
| Play Billing (FINDING-507, D4) | The feature is Plus-only; live builds cannot sell Plus |
| Saved-area handling (FINDING-500) | Users must be able to return to device location |
| Transient refresh handling (FINDING-4502) | The screen must not turn into "session expired" |

## 5. Seeding requirements (separate from launch seeding)

Do not set `is_hidden_gem` in Workflow 2 unless the product owner approves the feature.

1. Agree curation criteria.
2. Per launch area, a curated set of destinations, each with at least 1 credited photo and a description.
3. Record curator, reason, date and order (needs a small schema addition).
4. Decide whether free users may see membership.
5. Load through an admin or seed command with provenance, not ad-hoc SQL.
6. Verify: count per area, every gem has a photo and description, a free user gets 403 on the list.

## 6. Recommended future integration steps (after approval)

1. Record the product decisions in section 2 and section 3.
2. Add the curation record and tooling; fix the cursor validation.
3. Curate and load content per area (section 5).
4. Decide gating across Quiet Nearby, search and lists; change the contract additively if membership is hidden.
5. Add any rationale fields additively and map them on Android.
6. Keep crowd data on the stack at `fetch=cache`. A swipe stack must never send `fetch=demand` per card.
7. Consider thumbnail prefetch for the next 1 or 2 cards on unmetered networks.
8. Keep the 403 cache invalidation.
9. Run contract tests, Android tests and the device journey before enabling.

## 7. Compatibility to preserve

Keep the flag, the index, the endpoint, `ExploreResponse.hidden_gems`, the Plus gate and wishlist saves as they are. Later contract changes must be additive.
