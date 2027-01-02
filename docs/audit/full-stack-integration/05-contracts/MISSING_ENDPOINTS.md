# Missing endpoints and missing contract fields (Agent E, Phase 2)

Snapshot `21b66d1`. "Missing" means one of three things:

1. Android calls something the backend does not serve.
2. An Android flow needs data that no operation provides.
3. A launch-proposition capability has neither an operation nor a screen.

## 1. Android calls without a backend route: 0

All 78 Retrofit operations have an identical registered backend route, with the same method and path. Evidence:

- TEST-2501 dumped the operations, and the endpoint join is in `API_COMPATIBILITY_MATRIX.json`.
- TEST-2504 replayed all 78 operations (85 requests). No response was a framework 404 or 405.
- The repository conformance test `everyRetrofitMethodExistsInTheContract` passed (TEST-2500).

## 2. Data Android needs that no operation provides

| Need | Android consumer | Current behaviour | Missing contract element | Related findings | Launch scope |
|---|---|---|---|---|---|
| Read one Local Awareness tip by ID | `LocalAwarenessRepository.tip` (`core/data/.../community/CommunityRepositories.kt:117-123`), deep link `rova://local-awareness/{id}` (`core/navigation/.../DeepLinks.kt:22`) | Found only in loaded or cached pages; otherwise `NotFound` | `GET /api/v1/local-awareness/{report_id}` | FINDING-526 (A), FINDING-2014 (D) | LAUNCH. Latent: the backend allows the prefix (`notifications/service.py:22-31`) but no producer emits it today |
| Read one community footprint by ID | `FootprintRepository.communityFootprint` (`CommunityRepositories.kt:217-222`), deep link `rova://footprints/{id}` | Same as above | `GET /api/v1/footprints/{footprint_id}` (only PATCH and DELETE exist) | FINDING-526, FINDING-2014 | LAUNCH (latent) |
| Credited photo for quiet alternatives | `QuietNearbyViewModel.withPhotos` (`QuietNearbyViewModel.kt:257-280`) | One extra `GET /destinations/{id}` per shown alternative; placeholder otherwise | `QuietAlternative.primary_photo: Photo` (attribution). [not in snapshot: origin/backend/perf-batch2] adds it in 0.13.0 | FINDING-2500, FINDING-523 | LAUNCH |
| Required policy version per consent purpose | Privacy, footprint and tip consent prompts (`'pending-b13'`) | Any string is accepted | A server-published `required_policy_version` per purpose, as `LocationAuthorization.required_disclosure_version` already does for location | FINDING-503, CONTRACT-2704 | LAUNCH |
| Profile photo upload and public profile | `EditProfileRoute`, `ProfileRepository.updatePhoto` returns `NotConfigured("profile_photo_upload")` | No request | Profile photo field and upload; public contributor profile and posts | FINDING-508, FINDING-1015, FINDING-1502, FINDING-2008 | Product decision (seeding plan) |
| Destination category list | Discovery filters | No filter UI; categories are hard-coded where used | `GET /destinations/categories` or a list in `/explore` | FINDING-1026 | LAUNCH, P3 |
| Hidden Gem rationale (`summary`, `whyHidden`) | `HiddenGem` model | Null (`DiscoveryMappers.kt:205-228`) | Rationale fields | none (deferred) | DEFERRED (Hidden Gems) |
| Per-reason point totals and an https referral link | `PointsWallet`, `CreatorDashboard` | Null | Totals and link | CONTRACT_COORDINATION.md (B-19, A-LINK-01) | LAUNCH, secondary |

## 3. Launch-proposition capabilities with no operation and no screen

These come from Agents A, B and D and are recorded here for the contract view. Each needs a product decision before any contract work.

| Capability | Contract status | Findings |
|---|---|---|
| Community profiles, travel posts, post details, comments, follows | No schema, no operation | FINDING-508, FINDING-1015, FINDING-2008 |
| Local Experiences | No schema, no operation; excluded by the approved spec | FINDING-1025, FINDING-2009 |
| Destination sharing | No share URL or deep-link field in `DestinationDetail` | D: FEAT not present |
| Referral code entry for normal users | The operation exists (`POST /creators/referrals`); no screen, and codes exist only for approved creators | FINDING-504, FINDING-1024, FINDING-2002 |

## 4. Not missing (checked)

- **Location-authorization disclosure version:** provided (`GET /me/location-authorization.required_disclosure_version`). Only the uncalled setup path ignores it (FINDING-2501).
- **Crowd freshness and source:** `as_of`, `valid_until`, `retrieved_at`, `source`, `basis` and `typical` are all present and decoded (TEST-2507).
- **Navigation hand-off:** `DestinationDetail.navigation.geo_uri` is present.
