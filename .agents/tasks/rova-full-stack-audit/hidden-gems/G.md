# Hidden Gems notes from Agent G (for K's HIDDEN_GEMS_DEVELOPMENT_STATUS.md)

Status: **UNDER DEVELOPMENT — INTENTIONALLY DEFERRED** (spec §31.1). Nothing below is filed as a defect or launch blocker. Snapshot `21b66d1`.

## What ran (journey S17-04, JOURNEY-2004)

| Request | Account | Result | Test |
|---|---|---|---|
| `GET /api/v1/explore/hidden-gems?lat&lon&limit=50` | free (live, empty DB) | 403 `plus_required` | TEST-3500 |
| same | free traveller (demo) | 403 `plus_required` | TEST-3510 |
| same | Plus (demo) | 200, 5 gems near the simulated Palolem fix, no next page | TEST-3510 |
| `GET /api/v1/destinations/{first gem}` | Plus (demo) | 200 | TEST-3510 |
| `GET /api/v1/explore` | free | `hidden_gems: "plus_required"` | TEST-3510 |

The demo seed marks 10 of 303 destinations as hidden gems.

## Observations for the future integration

1. **Gems are visible by name to free users elsewhere.** The Explore hero deliberately gives free users no gem name or photo (`android/feature/explore/.../ExploreViewModel.kt:56-57`, "CC-14"). Other endpoints do not filter gems: `GET /quiet-nearby` offered 10 gem alternatives to a free user across the 55-origin demo sweep (TEST-3512) and one in a synthetic run (TEST-3502), and a free user's `beach` search returned one gem on page 1 (TEST-3514). The only filter is `hidden_gems_only` on the Plus endpoint (`backend/app/domains/discovery/service.py:440-441`). When the feature is finished, the product owner should decide whether gems stay discoverable through Quiet Nearby, search and lists, or are withheld from free users everywhere.
2. **Explore asks for 50 gems to show one card** (FINDING-536, P3, Agent A; launch-scope performance, `tags.hiddenGems=true`). Seen at runtime: the Plus request returned 5 items, so the cost depends on area density.
3. **No harm to launch features was found at runtime.** The 403 path is handled and the gem filter does not affect other queries. No crash or failure caused by Hidden Gems code was observed on the server side; Android rendering was not run (TEST-3516 BLOCKED).
4. **Content need:** gem classification is a curated flag (`destinations.is_hidden_gem`). The demo has 10; the live catalogue state is unknown (private dump).
