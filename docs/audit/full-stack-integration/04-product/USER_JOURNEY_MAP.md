# User journey map (Agent D)

Snapshot `21b66d1`. Source reading only: nothing was built or run, so no journey here is verified end to end. Agent G owns the cross-stack trace.

**UI path status** says only whether the Android app gives the user a way to attempt the journey.

| Status | Meaning |
|---|---|
| PRESENT | Every UI step exists |
| GAPS | The path exists but has the defects listed |
| BROKEN | A required UI step is missing |
| NOT PRESENT | The feature does not exist |
| DEFERRED | Intentionally deferred (Hidden Gems) |

Screen names map to `SCREEN` IDs in `TMP/ID_REGISTRY.json`. `JOURNEY-2001` to `-2024` are spec §17 journeys `S17-01` to `S17-24`.

## Entry gate (applies to every journey)

`StartGate.decide` (`android/app/src/main/kotlin/com/rova/app/ui/AppShellViewModel.kt:128-133`):

1. Not signed in → `SignInRoute` (Google only; no guest mode).
2. Signed in, intro not completed → `IntroRoute`.
3. Setup incomplete → `SetupNameRoute` → theme → permissions.
4. Otherwise → `ExploreRoute`.

So a first launch is sign-in, then intro, then setup. A live build cannot pass step 1 until the OAuth client IDs exist (FINDING-2017).

## Spec §17 journeys

| ID | S17 | Journey | UI path | Status | Gaps and notes |
|---|---|---|---|---|---|
| JOURNEY-2001 | 01 | First launch, location granted | Sign-in → Intro → Name → Theme → Permissions (Allow) → Explore | GAPS | Terms/Privacy inert (2005); OAuth config (2017); placeholder icon (2015) |
| JOURNEY-2002 | 02 | First launch, location denied | … → Permissions (Not now or deny) → Explore "Choose area" → Search(area) → back | GAPS | No search or cards until an area is chosen (2010); no in-context permission request (2012); the chosen area can never be cleared (2004) |
| JOURNEY-2003 | 03 | Explore, scroll all sections | Explore: hero + three cards | GAPS | By owner rule Explore has no feed sections and does not scroll (`docs/android/OWNER_UI.md:7,10`). Status doc says otherwise (2016) |
| JOURNEY-2004 | 04 | Hidden Gems, select destination | Explore hero → Hidden Gems → Destination; free users get the Plus dialog | DEFERRED | See `TMP/hidden-gems/D.md` |
| JOURNEY-2005 | 05 | Local Experiences | none | NOT PRESENT | Excluded by the approved spec; Local Awareness replaces it (2009) |
| JOURNEY-2006 | 06 | Quiet Nearby | Tab → hero carousel, alternative card, favourites row | GAPS | Empty area has no action (2011) |
| JOURNEY-2007 | 07 | Destination with live crowd | Search / Quiet Nearby / Wishlist → Destination → Crowd insights | PRESENT | Data truth is for G |
| JOURNEY-2008 | 08 | Destination with estimated crowd | same | PRESENT | Labelling of estimated vs live is for G |
| JOURNEY-2009 | 09 | Destination without crowd | same | PRESENT | `crowdDisplay` shows "unavailable", never low (`DestinationViewModel.kt:42-52`) |
| JOURNEY-2010 | 10 | Quieter alternative | Quiet Nearby → alternative card → Destination | PRESENT | Only `VERIFIED_QUIETER` with current evidence is labelled quieter (`QuietNearbyViewModel.kt:451-458`) |
| JOURNEY-2011 | 11 | Search | Explore search icon → Search → Destination | PRESENT | No suggestions, filters or sorting |
| JOURNEY-2012 | 12 | Filters and changing locations | Area pickers; LA category; Footprints sort | GAPS | No destination filters; manual area is one-way (2004) |
| JOURNEY-2013 | 13 | Save and reopen destination | Bookmark → Profile → Wishlist → Destination | PRESENT | Offline-first queue |
| JOURNEY-2014 | 14 | Community Footprints | Explore card → feed → detail → Destination; react | GAPS | No report action (2006) |
| JOURNEY-2015 | 15 | Community profile and post | none | NOT PRESENT | No profiles or posts (2008) |
| JOURNEY-2016 | 16 | Refer a Friend | Explore card → Creator Programme → Apply → Dashboard → Share code | BROKEN | Only approved creators get a code (2003); the recipient cannot enter it (2002) |
| JOURNEY-2017 | 17 | Edit profile | Profile → Edit → Save | PRESENT | Display name only; no photo or bio |
| JOURNEY-2018 | 18 | Pull-to-refresh with valid cache | Explore, Quiet Nearby | PRESENT | Other screens have retry or resume refresh only |
| JOURNEY-2019 | 19 | Switching bottom tabs repeatedly | Explore ↔ Quiet Nearby ↔ Offline Maps | PRESENT | `saveState`/`restoreState` (`RovaAppShell.kt:239-246`); performance is for H |
| JOURNEY-2020 | 20 | Returning after backgrounding | Activity resume | PRESENT | Not runtime tested |
| JOURNEY-2021 | 21 | Unreliable connectivity | Offline banner; cached content; retry | GAPS | Explore without cache hides its entry points (2010) |
| JOURNEY-2022 | 22 | Continuing after auth expires | Snackbar → Sign-in | PRESENT | Back stack is cleared (`RovaAppShell.kt:127-133`) |
| JOURNEY-2023 | 23 | Fresh unpopulated database | All tabs show empty states | GAPS | Quiet Nearby dead end (2011); community screens empty until users post |
| JOURNEY-2024 | 24 | Representative populated fixtures | All tabs | PRESENT | Needs catalogue, photos, crowd data, footprints, tips, map packages; no profile content (2008) |

## Additional journeys found in code

| ID | Journey | UI path | Status | Gaps and notes |
|---|---|---|---|---|
| JOURNEY-2025 | Sign in with Google | Sign-in → Credential Manager → `POST /auth/google` | GAPS | 2005, 2017 |
| JOURNEY-2026 | Intro and setup | Intro (Skip allowed) → Name → Theme → Permissions | PRESENT | Setup "Back" on name step closes the app (`SetupNameScreen.kt:49`) |
| JOURNEY-2027 | Session restore on relaunch | Splash → Explore | PRESENT | Waits up to 2 s for a cached and 2 s for a fresh profile |
| JOURNEY-2028 | Sign out and switch account | Profile or Settings → Sign out → Sign-in | PRESENT | Onboarding flags, theme and manual area carry over to the next account (`DataCleanup.kt:46-53`); privacy review is for I |
| JOURNEY-2029 | Export data and delete account | Settings → Privacy → Export / Delete | PRESENT | |
| JOURNEY-2030 | Local Awareness tip: post, vote, flag, delete | Explore card → feed → sheet or dialog | PRESENT | Posting needs consent and a fix within 5 km |
| JOURNEY-2031 | Leave, edit, delete a footprint | Destination or feed → Leave; Profile → My Footprints | PRESENT | Submit stays disabled until a sticker or photo is chosen (`FootprintScreens.kt:479`) |
| JOURNEY-2032 | Points wallet and redemption | Footprints rewards card → Wallet → Ledger | PRESENT | Only the Plus month is redeemable in the seed |
| JOURNEY-2033 | Offline region: download, view, route preview | Offline tab → Search → Region → Viewer → Directions | GAPS | Needs published packages; 3D button shows "unavailable" (2000) |
| JOURNEY-2034 | Buy, restore, manage Plus | Plus dialogs → store; Settings → Subscription | GAPS | Store not configured by default; benefits unavailable (2000, 2001) |
| JOURNEY-2035 | Apply to Creator Programme | Creator Programme → Application → Dashboard | GAPS | Disabled until terms are published (2003) |
| JOURNEY-2036 | Notifications and crowd alerts | Profile → Inbox → Preferences; Quiet Nearby alert | GAPS | No push (2007); alert needs consent granted in Settings first |
| JOURNEY-2037 | Open a `rova://` link | Intent → gate → screen | GAPS | Uncached footprint/tip fails (2014) |
| JOURNEY-2038 | Theme, appearance, replay intro | Settings | PRESENT | |
| JOURNEY-2039 | Support and licences | Profile → Help; Settings → Open data | GAPS | Inert topics (2013) |
| JOURNEY-2040 | Change area, return to device location | Area picker | BROKEN | No return path (2004) |
| JOURNEY-2041 | Opt in to venue crowd contribution | Settings → Privacy → disclosure → permissions | PRESENT | Store approval and legal review open |
| JOURNEY-2042 | Navigate to a destination | Navigate button → maps app | PRESENT | |
| JOURNEY-2043 | View destination on crowd map | "View on map" → Map discovery → Destination | PRESENT | Needs a map style URL or an offline package |
| JOURNEY-2044 | Enter a referral code | none | BROKEN | 2002 |
| JOURNEY-2045 | Report community content | Tip dialog: flag. Footprint: none | BROKEN (footprints) | 2006 |

## Per-feature expected outcomes and recovery

Entry point, actions, expected outcome, data, backend capability, persistence, dependencies, failure conditions, recovery, reachability and launch scope for each feature are in `MASTER_FEATURE_INVENTORY.json`.
