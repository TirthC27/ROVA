# Research access and limitations (Phase 0)

Access date for every check: 2026-12-31 (sandbox clock).

## 1. Web research: available

A web search tool and a web fetch tool both returned results. Plain `curl` GETs, with no API key and no API endpoint called:

| Page | Publisher | URL | Result |
|---|---|---|---|
| BestTime API reference | BestTime | https://documentation.besttime.app/ | 200 |
| BestTime home | BestTime | https://besttime.app/ | 200 |
| BestTime pricing | BestTime | https://besttime.app/subscription/pricing | 200 |
| (guessed pricing path) | BestTime | https://besttime.app/pricing | **404**; use the path above |
| Android location overview | Google | https://developer.android.com/develop/sensors-and-location/location | 200 |
| Android geofencing | Google | https://developer.android.com/develop/sensors-and-location/location/geofencing | 200 |
| `opening_hours` tag | OpenStreetMap Wiki | https://wiki.openstreetmap.org/wiki/Key:opening_hours | 200 |

Phase 0 checked reachability only and draws no price or capability conclusions from these pages. Agents citing them must record the source fields section 24 requires. The web fetch tool returns only the first part of a long page unless full or selective mode is used.

## 2. BestTime credentials (name, state and length only)

| Variable | State | Length |
|---|---|---|
| `ROVA_BESTTIME_API_KEY_PRIVATE` | set | 36 |
| `ROVA_BESTTIME_API_KEY_PUBLIC` | set | 36 |

They were not used. No BestTime API request was made and no credit was consumed. All provider calls in this audit stay mocked. `besttime_enabled` defaults to `False` (`backend/app/core/config.py:107`).

`ROVA_DEVDATA_GITHUB_TOKEN` is set (length 93) and was used only for read requests that downloaded the catalogue release assets.

## 3. Environment limits

| Limit | Effect |
|---|---|
| The GitHub gateway rejects GraphQL, so `gh pr list` and `gh repo clone` fail | Used `gh api` (REST) and `git clone` |
| No system PostgreSQL; `dnf` cannot write its log; Docker is unavailable | `pg_restore` came from conda-forge into the git-ignored scratch folder. No database server was run |
| Phase 0 ran no tests, Android build, emulator or device check | No runtime behaviour is VERIFIED by this phase |
| No production or staging deployment is known (`docs/BLOCKERS.md:16`, B-07) | No live traffic, usage or cost measurements exist to inspect |
| The catalogue is OpenStreetMap data from a 2026-12-25 extract | Presence, hours and boundaries reflect OSM mapping, not ground truth |

## 4. Model selection

The user's addendum asks to use "connet 5.6" instead of heavy Opus use. The workflow architect interpreted this as `claude-sonnet-5.6`. **This is an open interpretation that the user has not confirmed.** By workflow design, `claude-sonnet-5.6` runs every step except agents C, E, F, J and the correction rounds, which use `claude-opus-5.5`.
