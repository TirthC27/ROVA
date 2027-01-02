# Missing functionality on the journey paths (Agent G, Phase 3)

Snapshot `21b66d1`. Each row is a step a §17 journey needs that does not exist on one or both sides, or that depends on data or infrastructure that is not there. Connections where both sides exist but fail are in `BROKEN_CONNECTIONS.md`.

Columns: **Missing on** says which layer lacks it. **Decision** says whether the product owner must decide before engineering can act. Hidden Gems is excluded (deferred, §31.1).

## 1. Missing features and steps

| Journey | What is missing | Missing on | Evidence | Finding | Launch scope | Decision |
|---|---|---|---|---|---|---|
| S17-15 | Community profiles, travel posts, post detail, follows, comments | Android, backend, database | `GET /api/v1/users/{id}` and `/api/v1/posts` → 404 (TEST-3500); footprints are anonymous | FINDING-508, 1015, 1502, 2008 | UNKNOWN | **Yes**: what the ~100 initial profiles become (Workflow 2 PD-1) |
| S17-05 | Local Experiences | All layers | `GET /api/v1/local-experiences` → 404 | FINDING-1025, 2009 | Excluded by the repo spec, listed in the brief | **Yes** |
| S17-16, JOURNEY-2044 | A screen to enter a referral code; a code for normal users | Android UI; programme rules | Backend accepts a code (201, TEST-3510); `applyReferralCode` has no caller | FINDING-2002, 504, 2003, 1024 | LAUNCH | **Yes**: should "Refer a Friend" stay creator-only |
| S17-12 | Destination filters, sorting, search suggestions | Android and backend | No category list endpoint; search has no filters | FEAT-2012; FINDING-1026 | UNKNOWN | Yes |
| S17-02, S17-12, JOURNEY-2040 | A way back to device location after choosing an area | Android | Manual area persisted and never cleared | FINDING-500, 2004 | LAUNCH | No |
| S17-01 | Opening Terms of Service and Privacy Policy | Android (links), content (documents) | Plain text on sign-in, nothing in Settings | FINDING-502, 2005 | LAUNCH | Documents needed |
| S17-14, JOURNEY-2045 | Report control on shared footprints | Android | Server flag route answers 204 (TEST-3506) | FINDING-539, 2006 | LAUNCH | No |
| S17-17 | Profile photo and bio | All layers | `PATCH /me` with `avatar_url`/`bio` has no effect | FINDING-1015, 1502 | Depends on PD-1 | Yes |
| JOURNEY-2036 | Push delivery (device token registration) | Android | `PUT /devices/push-token` never called | FINDING-505, 2007 | LAUNCH | No |
| S17-20, JOURNEY-2037 | Fetching a single tip or footprint by id for deep links | Backend route and Android | Deep links work only from the local cache | FINDING-526, 2014 | LAUNCH | No |
| S17-01, S17-14 | Approved policy and disclosure versions | Content and configuration | Android sends `pending-b13`; live has no disclosure version (503 in TEST-3500) | FINDING-503, 2501, 1018 | LAUNCH | Legal texts needed |

## 2. Missing data or infrastructure that stops a journey at runtime

| Journey | Dependency | State at the snapshot | Effect seen at runtime | Finding |
|---|---|---|---|---|
| S17-01, S17-22, JOURNEY-2025 | Google OAuth client IDs (Android and backend) | Unset by default | No sign-in in a live build | FINDING-2017, 509, 1018 |
| S17-06, 07, 08, 10 | A current crowd source (BestTime keys and budget, an authorized source, or the contributor pipeline) | All off by default | Every crowd read `unavailable`; Quiet Nearby `unverified_only` or `no_candidates` (TEST-3500) | FINDING-1002 |
| S17-06 | Nearby Favourites (3 distinct users saving a place) | Empty at launch; cannot be seeded truthfully | No Quiet Nearby hero | FINDING-511, 3001 |
| S17-03, 06, 07, 24 | Destination photos and descriptions in the live catalogue | 0 photos documented; enrichment off | Cards without photos; extra detail requests for credited photos | FINDING-3000, 2500 |
| S17-23 | Venue catalogue, places and timezone areas | Empty after migration; dump in a private repository | Every discovery surface empty (TEST-3500) | FINDING-1518, 3002 |
| S17-10 | Destination timezone for hours | Depends on load order (timezone areas before venues) | With hours but no timezone, a closed place is still offered (TEST-3502) | FINDING-1518 (dependency) |
| JOURNEY-2033 | Built and registered offline map packages | None without an operator build | 0 regions (TEST-3500, TEST-3510) | FINDING-3003 |
| JOURNEY-2034 | Google Play billing | Not implemented for live | `purchasable=false` (TEST-3500) | FINDING-507 |
| S17-07, Plus | Crowd prediction history | Needs 6 weeks of contributor data | Predictions unavailable in live | FINDING-1003, 2001 |
| JOURNEY-2035, S17-16 | Published creator programme terms | Unpublished | 503 `creator_terms_not_published` (TEST-3500) | FINDING-1024 |
| JOURNEY-2039 | Support and agency e-mail addresses | Unset | `/support/contact` returns null addresses (TEST-3500) | FINDING-1018, 1521 |

## 3. Missing correctness rules found in this phase

| Journey | Missing rule | Where it belongs | Finding |
|---|---|---|---|
| S17-06, S17-10 | Label alternative distances with their reference, or send the user point | Android (preferred) or contract | **FINDING-3500** |
| S17-06, S17-10, S17-24 | De-duplicate one real place across destination rows | Catalogue preparation, then `quiet.rank` | **FINDING-3501** |
| S17-02, S17-12 | Scope a chosen area by its boundary on every endpoint | Backend | **FINDING-3502** |
| S17-01, S17-06 | Match crowd claims in copy to the enabled crowd source | Product owner | **FINDING-3503** |

## 4. Not counted as missing

- **Hidden Gems** (S17-04): deferred by product decision. Notes in `TMP/hidden-gems/G.md`.
- **Crowd data offline** (S17-21): crowd reads are never cached by design (ADR-A270), so "unavailable" offline is intended.
- **Distance unit "mi"**: the account field exists, but no screen offers it and every screen uses km consistently.
