# Local Awareness requirements verification

Owner: Kiro Local (Lane B research, consumed by Lane F `feature/localawareness` and Lane C `core/network`). Status: verification complete, owner decision pending (A-LA-01, CC-03).

This document checks four Local Awareness monetization claims against every input that mentions Local Awareness, then records the categories, filter, detail ("polaroid") UI, source and as-of display, and the conflicts. It ends with what the Android client displays, what the server must enforce, and questions for Kiro Cloud.

## Sources checked

| Source | Date / version | Authority |
|---|---|---|
| `ROVA_UI/KIRO_LOCAL.md` | 2026-12-17 17:22 | Highest (resolution rule 1) |
| `ROVA_UI/Onboarding/ROVA_ONBOARDING_DESIGN_RULES.md` §7 "Scope guardrails" | 2026-12-17 16:12, "Visual direction approved" | Approved rules for onboarding |
| `ROVA_UI/local awareness/ROVA_Local_Awareness_01_Feed.png`, `_02_Filter.png`, `_03_Polaroid.png` | 2026-12-17 14:30 | Approved layout |
| `ROVA_UI/ROVA PLUS/ROVA Plus Amalfi travel app mockup.png` | 2026-12-17 15:51 | Approved layout, older than the Plus modal board |
| `ROVA_UI/ROVA PLUS/Four ROVA Plus modal concepts (1).png` | 2026-12-17 16:56 | Approved layout, newest Plus reference |
| `contracts/openapi.yaml` | 0.2.0, SHA-256 `dbd8af62…f640` | Canonical API (Kiro Cloud) |
| `docs/ARCHITECTURE_DECISIONS.md` ADR-B011 | 2026-12-17 | Backend decision |
| `docs/backend/DATABASE_SCHEMA.md`, `DATA_PROVIDERS.md`, `AUTHENTICATION.md` | 2026-12-17 | Backend documentation |
| `android/core/model/.../LocalAwareness.kt`, `Plus.kt` | `android/initial` | Android domain model (Lane C) |

## Verdict summary

| Claim | Verdict | One-line reason |
|---|---|---|
| (a) Free users get at most 5 insights per state or equivalent region | **CONFLICT. Not confirmed, not implemented.** | Stated only in onboarding rules §7. KIRO_LOCAL lists Local Awareness as free with no limit. No reference screen draws a limit. The contract has no quota. |
| (b) No manual refresh for free users | **NOT CONFIRMED. Consistent with the drawings by absence.** | Stated only in onboarding rules §7. No reference draws a refresh control for anyone. The contract has no refresh flag. |
| (c) ROVA Plus removes the limit | **CONFLICT. Not implemented.** | Onboarding rules §7 and the older Amalfi Plus mockup ("Unlimited Local Awareness") say yes. KIRO_LOCAL, the newest Plus reference and the contract `Features` schema list only three Plus features. |
| (d) Critical safety information is always free | **CONSISTENT IN PRINCIPLE, NOT IMPLEMENTABLE TODAY.** | Nothing contradicts it, but no safety category, flag or content type exists in the references, the contract or ADR-B011. With no limit in force, everything is free, so the rule is satisfied vacuously. |

## Evidence by claim

### (a) Five insights per state or equivalent region for free users

- Onboarding rules §7, quoted in full: "Local Awareness is limited to five insights per state/equivalent region for free users, without manual refresh; Plus removes this limit. Critical safety information is free."
- KIRO_LOCAL "Monetization and creator rules": "Free: standard Explore and discovery, Local Awareness, current crowd conditions and Quiet Nearby when reliable data exists, standard 2D offline maps, profile, wishlist and footprints." and "ROVA Plus: Hidden Gems, advanced 3D terrain, future crowd predictions." No limit is stated for Local Awareness. KIRO_LOCAL also says: "Local Awareness uses backend sourced content, agreed category labels and availability." and "If details or sources are unspecified, record the dependency and do not invent an approved taxonomy or claim live awareness without evidence."
- Visual evidence, `01_Feed.png`: two full-width tip cards ("Taxi overcharge", "Cash only here") under the title "Local Awareness" and the area row "South Goa". There is no counter, no "n of 5" text, no lock, no blurred or truncated card, no Plus badge and no upgrade prompt. `02_Filter.png` and `03_Polaroid.png` show none either.
- Visual evidence, `ROVA Plus Amalfi travel app mockup.png`: the Plus feature card lists four lines: "Crowd predictions", "Hidden nearby gems", "Advanced 3D terrain", "Unlimited Local Awareness" (infinity icon). The word "Unlimited" implies a free limit exists. This is the only visual support for (a), and it is indirect.
- Visual evidence, `Four ROVA Plus modal concepts (1).png` (newer): the Plus page behind the dialogs lists "Unlimited trip planning", "Save and organise trips", "Offline access". It does not mention Local Awareness.
- Contract 0.2.0: `GET /api/v1/local-awareness` is `public+`. Its query `limit` (1–50, default 20) is a page size, with `cursor` pagination. `LocalAwarenessFeed` has `categories`, `items`, `next_cursor`, `coverage` (const `community_reports`) and `freshness`. There is no quota, remaining count, tier or reset time. `Features` (in `EntitlementsResponse`) has only `hidden_gems`, `terrain_3d`, `crowd_predictions`. The only limits are `429 rate_limited` (abuse protection) and the posting limit "10 posts per user per day".
- ADR-B011 and `docs/backend/*`: no read limit is mentioned. DATA_PROVIDERS lists "Cost / quota —" for Local Awareness.
- Ambiguity in the claim itself: "insight" came from a source-backed model. Under ADR-B011 the content unit is a community tip (`LocalAwarenessItem`). "State/equivalent region" has no counterpart in the contract: the feed is scoped by `place_id` (a `PlaceRef` with `kind` and `admin_name`) or by `lat`/`lon` plus `radius_m` (500–50,000 m). The claim also does not say whether five means five per day, per session, per visit or forever.

### (b) No manual refresh for free users

- Onboarding rules §7: "…for free users, without manual refresh…" (quoted above). No other source mentions refresh.
- Visual evidence: none of the three Local Awareness PNGs draws a refresh button, a pull-to-refresh indicator or a "last updated" line. The drawings therefore show no manual refresh for anyone.
- Contract: no `can_refresh` or similar field. `Freshness` gives `generated_at`, `as_of`, `stale_after`, `max_age_seconds`, which supports automatic re-fetch when data is stale.
- Android model: `LocalAwarenessFeed.canRefresh` exists in `LocalAwareness.kt` but has no contract counterpart.

### (c) Plus removes the limit

- For: onboarding rules §7 "Plus removes this limit"; Amalfi Plus mockup line "Unlimited Local Awareness".
- Against: KIRO_LOCAL ROVA Plus list (three features); KIRO_LOCAL scope table row "ROVA Plus | Hidden Gems, standalone advanced 3D terrain in maps, future crowd predictions"; the coordinator's resolution rule 7 ("Plus covers only Hidden Gems, 3D terrain and crowd predictions"); the newer Plus modal board (no Local Awareness line); contract `Features` (three booleans).
- Android model: `PlusFeature.LOCAL_AWARENESS_UNLIMITED` exists in `Plus.kt` with no contract counterpart.

### (d) Critical safety information is always free

- Onboarding rules §7: "Critical safety information is free." No other source mentions safety.
- Visual evidence: the filter offers only Transport, Expenses and Food. The polaroid shows the category "TRANSPORT". No safety label, icon, colour or banner appears.
- Contract: `LocalAwarenessCategory.code` enum is `transport`, `expenses`, `food`. `LocalAwarenessItem` has no safety flag. ADR-B011 fixes the categories to Transport / Expenses / Food.
- Android model: `LocalAwarenessInsight.isCriticalSafety` exists with no contract counterpart.
- Note: under the community-tip model, a tip is user-generated and unverified beyond `location_verified`. Treating community tips as "critical safety information" would make an authority claim that KIRO_LOCAL forbids ("do not … claim live awareness without evidence"). Safety content, if wanted, needs a separate authorized source.

## Categories and labels

| Reference (`02_Filter.png`, `03_Polaroid.png`) | Icon drawn | Contract `LocalAwarenessCategory` | Backend reference data | Android model |
|---|---|---|---|---|
| "Transport" (menu), "TRANSPORT" (polaroid, uppercase, letter-spaced) | Front view of a bus | `code: transport`, `label: string` | `local_awareness_categories` row "Transport" (DATABASE_SCHEMA) | `InsightCategory(id, label)` |
| "Expenses" | Stack of coins (three discs) | `code: expenses` | "Expenses" | same |
| "Food" | Fork and knife | `code: food` | "Food" | same |

- Categories match exactly between the reference, ADR-B011 and the contract. Use server `label` for display text and `code` to choose the icon. The icon mapping is client-side because the contract carries no icon.
- The polaroid renders the label in uppercase with wide tracking. This is a text style, not a separate string. Use `category_label` with `textTransform`-equivalent uppercase styling.
- `LocalAwarenessFeed.categories` is the list the filter menu shows, in server order. If the server ever adds a code the client does not know, show it with a generic icon (`Icons.Outlined.Label`) and the server label. Never invent a category.
- Android `InsightCategory(id, label)` maps `id` ← `code`.

## Filter UI (`02_Filter.png`)

- Trigger: 44 dp circular button at the right of the area row. Idle (`01_Feed.png`): blush fill (#EED8D2) with an espresso funnel. Open (`02_Filter.png`): terracotta fill (#B5523F) with an ivory funnel.
- Menu: anchored popup below the button with a small upward caret pointing at it. About 172 × 160 dp, 16 dp corners, ivory surface (#FBF1EC), soft shadow. Three rows about 52 dp tall separated by 1 dp dividers. Each row: 24 dp outline icon, 16 dp gap, label about 17 sp espresso.
- Not drawn: which option is selected, whether several can be selected, an "All" or clear option, and whether the button stays terracotta while a filter is applied.
- Contract: `category` accepts one or more codes. Absent means all categories.
- Interim behaviour (Lane F, reversible, A-INV-18): single selection. Tapping a row applies that category and closes the menu. The selected row shows a trailing `Icons.Filled.Check`. Tapping the selected row again clears the filter. The button keeps the terracotta fill while a filter is applied, so the active state is visible after the menu closes. Changing the filter re-queries the server (no client-side filtering of a truncated list).

## Polaroid UI (`03_Polaroid.png`)

- Presentation: full-screen dialog over the feed. The feed behind is blurred and darkened (about 35% black). A 40 dp close button (dark translucent circle, white ×) sits at the top right.
- Card: about 306 dp wide, centred, ivory paper (#F5EDE3) with a faint paper texture, chamfered corners and one semicircular notch on each side edge (ticket shape).
- Contents top to bottom: brand lockup (mockup "ROVE" mark, replaced by `RovaBrandLockup`, A-BRAND-01); "LOCAL AWARENESS" in letter-spaced uppercase; photo with the contributor avatar at the top left; category label "TRANSPORT"; title "Taxi overcharge"; meta row with a pin and "Margao station", a vertical divider, a clock and "2h ago"; a divider; body "Taxi ₹800. Took the bus for ₹50."; the vote pill at the bottom right.
- Field mapping: photo ← `photo_url` (always null today, B-18); avatar ← no contract field (`LocalAwarenessAuthor` has only `display_name`); category ← `category_label`; title ← `title`; "Margao station" ← `location_label`; "2h ago" ← relative time from `created_at`; body ← `body`; votes ← `votes.up`, `votes.down`, `votes.my_vote`. Detail spec: `screen-specs/local-awareness.md` INV-LA-03.
- Data gap: there is no `GET /local-awareness/{report_id}`. The polaroid can only open from an item already in the feed. The backend deep link `rova://local-awareness/{id}` cannot be resolved after process death or from a notification (CC-03 item 5).

## Source and as-of display

| What KIRO_LOCAL asks | What the references draw | What the contract provides | Client display |
|---|---|---|---|
| "build source-backed geographically relevant information" | Contributor avatar only (feed and polaroid). No name, no source line. | `author.display_name` (nullable), `location_verified`, `coverage = community_reports` ("Items are community contributions, not an official or live feed.") | Avatar slot shows initials from `display_name`, or `Icons.Outlined.Person` when null. The display name goes into the avatar's content description. No "official", "verified source" or "live" wording anywhere. |
| "Display stale sourced/crowd data with timestamps" | Polaroid "2h ago" (item age). Feed shows no time. | Item `created_at`, `valid_until` (30 days after posting). Feed `freshness.as_of`, `freshness.stale_after`. | Polaroid: relative time from `created_at`. Feed: when showing cached data offline or after `stale_after`, `RovaStatusBanner` shows the feed as-of time. Items past `valid_until` are dropped from the cache. |
| Distinguish evidence quality | Not drawn | `location_verified` (author's device was near the subject) | Not displayed until the owner approves a label (A-COPY-10). Never shown as a trust badge without copy. |
| Location | Pin + "Margao station" (polaroid). Area row "South Goa" (feed). | `location_label` (author text), `location` (coarsened to about 110 m), `place` (`PlaceRef`) | Show `location_label`. The coarsened point is not drawn; no map is shown. |

A visible "community tips" disclosure is not drawn anywhere. KIRO_LOCAL's "do not … claim live awareness without evidence" is met by not adding any live or official wording. The owner should still approve a short disclosure line (A-COPY-10), because the feed title "Local Awareness" does not say the content is user-generated.

## Conflicts between documents

| # | Topic | Source A | Source B | Resolution used now |
|---|---|---|---|---|
| 1 | Content model | KIRO_LOCAL: "source-backed geographically relevant information", "backend sourced content" | ADR-B011 and contract: community tips, `coverage = community_reports` | The approved references show user tips (contributor avatar, personal phrasing "Took the bus"), and ADR-B011 was derived from them. Android follows the contract. KIRO_LOCAL also says "Follow the approved references for its categories and content". |
| 2 | Free limit | Onboarding rules §7: 5 per state, no manual refresh | KIRO_LOCAL: Local Awareness is free, no limit stated; contract: no quota | KIRO_LOCAL wins (rule 1). No limit is applied or displayed. |
| 3 | Plus scope | Onboarding rules §7 and Amalfi mockup: Plus removes the limit / "Unlimited Local Awareness" | KIRO_LOCAL, rule 7, newer Plus modal board, contract `Features`: three Plus features | KIRO_LOCAL wins. "Unlimited Local Awareness" is removed from Plus copy (A-COPY-15). |
| 4 | Critical safety | Onboarding rules §7: safety is always free | No safety category anywhere | Vacuous today. Any future limit must exempt safety content, which needs a contract flag or category first. |
| 5 | Android domain model | `LocalAwareness.kt`: `source`, `summary`, `publishedAt`, `asOf`, `isCriticalSafety`, `InsightQuota`, `canRefresh`, `sourcesAvailable`; `Plus.kt`: `LOCAL_AWARENESS_UNLIMITED` | Contract `LocalAwarenessItem`/`LocalAwarenessFeed` | Lane C should map to the contract and drop or leave unpopulated the fields with no counterpart (see "Android model reconciliation"). This document does not change code. |
| 6 | Notification type | Setup permissions row "Crowd and local alerts"; Settings board notification "Local awareness / New insights for Goa" | `NotificationOut.type` enum has no Local Awareness value | Recorded in CC-17. |
| 7 | Naming of the read scope | `LocalAwarenessRoute(regionId)` in `Routes.kt` | Contract scopes by `place_id` or `lat`/`lon` | Proposed rename to `placeId` (SCREEN_INVENTORY "Proposed route changes"). |

## Recommendation

### What the Android client displays (now)

1. The feed exactly as returned by `GET /api/v1/local-awareness` for the current area (`place_id` when the area is a chosen place, otherwise `lat`/`lon` with the default `radius_m`), newest first, paged with `next_cursor`.
2. No quota counter, no lock, no Plus badge and no upgrade popup in Local Awareness. The client never truncates the list itself.
3. No manual refresh control for any user, because none is drawn. The feed re-queries automatically when the area or filter changes, when the screen opens, and when the cached feed passes `freshness.stale_after`.
4. If a future contract version adds an access block (proposal below), the client renders it as data: it shows the server's counts and, only if `upgrade_available` is true, a compact Plus popup trigger. Copy for both is missing (A-COPY-10). Until then, nothing is shown.
5. Remove "Unlimited Local Awareness" from every Plus surface (A-COPY-15).

### What the server must enforce (if the owner confirms the limit)

1. Count and cut on the server only. The client cannot be trusted with a limit (KIRO_LOCAL: "Never consider client flags sufficient authorization").
2. Define the region unit (for example `PlaceRef.kind = state`, or the state containing the requested place or point) and the time window (per day, per rolling 24 hours, or per visit).
3. Decide which five items a free user sees, keep that set stable inside the window, and return the same set for repeated or paged requests, so a refresh or a new cursor cannot reveal more.
4. Exempt items marked as critical safety from the count, which requires a safety flag or category in the contract first.
5. Apply the same rule to anonymous `public+` callers, or require sign-in, so that signing out does not bypass the limit.
6. Expose the outcome in the response so the UI can be honest about truncation.
7. If Plus removes the limit, add `local_awareness_unlimited` to `Features` and to the plan catalogue, and update KIRO_LOCAL's Plus list. This is an owner decision because it changes the approved monetization scope.

### Proposed additive contract change (CC-03)

Minor version, all fields nullable or defaulted so 0.2.0 clients keep working:

```yaml
LocalAwarenessFeed:
  access:            # null = no limit applies to this caller
    limit: integer            # e.g. 5
    shown: integer            # items counted against the limit in this window
    total_available: integer | null   # null if the server will not disclose it
    window_ends_at: date-time | null
    scope: PlaceRef | null    # the state/equivalent region the limit applies to
    manual_refresh_allowed: boolean
    upgrade_available: boolean        # true only if a Plus plan lifts the limit
LocalAwarenessItem:
  is_critical_safety: boolean (default false)   # exempt from any limit
GET /api/v1/local-awareness/{report_id} -> LocalAwarenessItem   # for deep links and the polaroid after process death
```

If the owner rejects the limit, only the `GET /local-awareness/{report_id}` addition is still needed.

## Android model reconciliation (for Lane C)

| `LocalAwareness.kt` field | Contract field | Action proposed |
|---|---|---|
| `LocalAwarenessInsight.id` | `LocalAwarenessItem.id` | Map |
| `regionId`, `regionName` | `place?.id`, `place?.name` | Map (nullable) |
| `category: InsightCategory(id, label)` | `category` (code), `category_label` | Map |
| `title` | `title` | Map |
| `summary` | none | Drop or leave null |
| `body` | `body` (required, 3–280 chars) | Map (non-null) |
| `photo` | `photo_url` (string, always null today, B-18) | Map to a `Photo` with no attribution, or keep a plain URL |
| `source: InsightSource` | none (`author.display_name`, `location_verified`) | Replace with author and verification fields |
| `publishedAt` | `created_at` | Map |
| `asOf` | feed `freshness.as_of` | Move to the feed |
| `isCriticalSafety` | none | Leave false until the contract adds it |
| missing | `location_label`, `location`, `destination_id`, `votes`, `valid_until`, `is_mine` | Add |
| `LocalAwarenessFeed.quota: InsightQuota` | none (proposed `access`) | Leave null |
| `canRefresh` | none | Remove from UI decisions; no refresh control is drawn |
| `sourcesAvailable` | `coverage` | Replace with `coverage` |
| `PlusFeature.LOCAL_AWARENESS_UNLIMITED` | none in `Features` | Do not map from the server; do not gate anything on it |

## Questions for Kiro Cloud

1. Will the server implement the onboarding-rules limit (five per state or equivalent region for free users)? The owner must decide first, because KIRO_LOCAL lists Local Awareness as free with no limit.
2. If yes: what is the region unit (`PlaceRef.kind` value or admin level), the time window, and which items are chosen (newest, most up-voted, nearest)?
3. Does the limit apply to anonymous callers of the `public+` feed, and how is bypass by signing out prevented?
4. Is a critical-safety category or flag planned? Who authors safety content, given that community tips are unverified user content?
5. Can you add `GET /api/v1/local-awareness/{report_id}` so `rova://local-awareness/{id}` and the polaroid work after process death and from notifications?
6. Will `LocalAwarenessAuthor` carry an avatar (the references show contributor photos), or should the client always show initials?
7. When will user photo uploads (B-18) be available? The feed and polaroid layouts are photo-led.
8. Is there a notification type for Local Awareness (`NotificationOut.type` has none, while the setup screen promises "Crowd and local alerts")?
9. Should the client show `coverage = community_reports` to users? If yes, the owner must supply the disclosure text.
