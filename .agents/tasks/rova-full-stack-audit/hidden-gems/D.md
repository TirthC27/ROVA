# Hidden Gems notes (Agent D, product view)

Status: UNDER DEVELOPMENT — INTENTIONALLY DEFERRED (FEAT-011). Snapshot 21b66d1, static reading.

## Existing UI
- `HiddenGemsRoute` / `HiddenGemsScreen`: swipe stack with skip, save, unsave buttons and gestures, open destination, photo credit, end-of-stack restart, locked and upgrade states (`android/feature/hiddengems/...`).
- Save/unsave writes to the normal wishlist.
- Entry point: the Explore hero only (`ExploreViewModel.kt:163-171`). Free users get the Plus dialog; CHECKING/OFFLINE_EXPIRED/UNKNOWN make the hero inert.
- Backend: `GET /explore/hidden-gems` (`backend/app/domains/discovery/router.py:161`).

## Effects on launch features
- For entitled users, Explore calls `GET /explore/hidden-gems` on every load to fill the hero (`ExploreViewModel.kt:139-160`). Extra request only; H should check cost. No crash or navigation problem seen statically.

## Launch surfaces that promote the deferred feature (product decision, not a defect)
- Explore hero labelled "Hidden Gems" is the largest element on the home tab.
- Onboarding page 2: "Discover hidden gems." (`feature/onboarding/.../strings.xml:9`).
- Plus benefit list and upgrade dialog name "Hidden nearby gems" (`PlusViewModels.kt:36`).

Question for the product owner: while Hidden Gems is deferred, should these surfaces stay as they are, be labelled "coming soon", and should Plus be sold with it listed? No change is recommended to the Hidden Gems code or UI. Related: FINDING-2000 and FINDING-2001 (the other two Plus benefits).

## Remaining work seen from the product side
- Vote buttons and Save/heart semantics (A-INV-20), contributor identity (A-COPY-13), teaser data for free users (CC-14).
- Content: destinations classified as hidden gems per launch area.
