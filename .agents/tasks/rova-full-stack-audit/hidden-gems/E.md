# Hidden Gems notes from Agent E

Hidden Gems (FEAT-011) is **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED**. These notes cover its contract and how compatible it is today. Nothing below is a defect or a launch blocker.

## Contract surface (snapshot 21b66d1, contract 0.11.0)

| Element | Backend | Android | Compatibility evidence |
|---|---|---|---|
| `GET /api/v1/explore/hidden-gems?lat&lon&radius_m&limit&cursor` (CONTRACT-2532, API-1015) | Plus-only; returns `DestinationPage` | `ExploreService.getHiddenGems`; `DestinationSummaryDto.toHiddenGem()` (`summary=null`, `whyHidden=null`) | Free user: 403 `plus_required` → `RovaError.Forbidden(plus_required)` (TEST-2508). Plus user: response decoded and mapped (TEST-2503). The Android request was accepted (TEST-2504). |
| `ExploreResponse.hidden_gems` | `available` or `plus_required` | `HiddenGemsAccess` (anything other than `available` → `PLUS_REQUIRED`) | Decoded in every Explore capture |
| `DestinationSummary.is_hidden_gem` / `DestinationDetail.is_hidden_gem` | `destinations.is_hidden_gem` boolean | `HiddenGem` detail via `GET /destinations/{id}`; NotFound unless `is_hidden_gem` | Decoded (d3 fixture is a hidden gem) |

Every Hidden Gems field record in `API_COMPATIBILITY_MATRIX.json` is COMPATIBLE. The `DestinationPage`, `DestinationSummary` and `ExploreResponse.hidden_gems` records have no mismatch.

## Remaining development requirements (contract side, future)

- **No rationale fields.** There is no "why it is hidden" or summary field. Android sets `whyHidden=null` and `summary=null` (`DiscoveryMappers.kt:205-228`; CONTRACT_COORDINATION.md lists this). A future contract version would add these additively.
- **No category or filter parameters** on the hidden-gems endpoint.
- **Location input:** the endpoint takes only `lat`/`lon` (no `place_id`). A manual area needs a centre (Android `AreaQuery.pointOnly`).

## Effects on launch features (checked)

- **Explore hero page size.** Explore loads a 50-item hidden-gems page for one hero card (FINDING-536, Agent A, P3). This is an existing request-size issue, filed by A.
- **Shared schemas.** No contract mismatch caused by Hidden Gems code affects other operations. The shared `DestinationPage` and `DestinationSummary` schemas pass all checks.
