# Blockers (shared)

External inputs that are missing. Unaffected work continues in every case. Kiro Local records `BLK-*` entries that block Android. Kiro Cloud adds backend entries under its own heading. Never resolve a blocker by inventing a value, choosing a paid provider or simulating success.

Status values: `OPEN`, `MITIGATED` (unaffected work continues with an honest unavailable state), `RESOLVED`.

| ID | Blocker | Needed from | Affects | Current handling | Status |
|---|---|---|---|---|---|
| BLK-BRAND-01 | Owner-approved vector masters for the angular ROVA symbol and custom wordmark (option 10). Only `ROVA Brand Preview.png` is present, and tracing it is forbidden. | Owner | Headers, splash, login, Plus lockup, launcher icon, store assets | Brand components render a labelled "BRAND ASSET PENDING" placeholder. The release brand check fails while it is in use. | MITIGATED |
| BLK-BRAND-02 | Final Mountain palette approval and dark-mode token sets for both themes | Owner | Theme tokens | Misty Pine and both dark palettes are used as proposed tokens behind a configurable token source. | MITIGATED |
| BLK-BRAND-03 | Final font approval. IBM Plex Mono is a candidate only. | Owner | Typography | Platform sans-serif and monospace are used as interim fonts (ADR-A007). | MITIGATED |
| BLK-ART-01 | Onboarding Rive/Lottie art layers for the three intro pages. The mockups are static keyframes and may not be used as assets. | Owner / designer | Onboarding animation | The `IntroIllustration` slot shows "illustration pending" in debug builds. | MITIGATED |
| BLK-ART-02 | Unbranded sunset login artwork with no baked-in ROVA lettering | Owner / designer | Google sign-in screen | A neutral background with a native brand overlay slot is used. | MITIGATED |
| BLK-AUTH-01 | Google OAuth web client ID (server client ID) and the Android OAuth client registered with the debug, staging and release signing SHA-1s | Owner / Kiro Cloud | Sign-in | The app shows "Sign-in not configured" when `rova.auth.googleWebClientId` is empty. | OPEN |
| BLK-API-01 | Canonical `contracts/openapi.yaml` from Kiro Cloud. The file did not exist at 2026-12-17. | Kiro Cloud | All API integration | Android consumes a temporary draft at `android/contract/openapi.android-draft.yaml` (ADR-A008). | MITIGATED |
| BLK-API-02 | Reachable staging API base URL | Kiro Cloud | Integration tests, staging builds | Debug builds can point at a local fixture server. Staging stays unconfigured. | OPEN |
| BLK-PUSH-01 | Push provider decision and Firebase project config (`google-services.json`) | Owner / Kiro Cloud | Push notifications | The push adapter is behind configuration. The in-app inbox works without push. | OPEN |
| BLK-BILL-01 | Play Console product IDs for monthly India, monthly international and Trip Pass, plus licence testers | Owner | Purchases | Purchase actions show "not available" until IDs are configured. | OPEN |
| BLK-BILL-02 | Trip Pass billing channel compatibility (INR 100/day, minimum 3 days, no product-defined maximum) | Research (Task 29), then owner | Trip Pass | See `docs/android/research/BILLING_TRIP_PASS.md`. | OPEN |
| BLK-MAP-01 | Production map tile and terrain hosting decision. Development uses self-hosted open data. | Owner / Kiro Cloud | Release maps | See `docs/android/research/MAPS_DATA_EVALUATION.md`. | OPEN |
| BLK-CONTACT-01 | Support email and travel-agency contact email | Owner | Help and Support | The screens show "contact not configured" when the email is empty. | OPEN |
| BLK-LA-01 | Local Awareness content sources and the category taxonomy | Owner / Kiro Cloud | Local Awareness | Categories come from the server only. An honest unavailable state is shown when no sources are configured. | OPEN |
| BLK-ENT-01 | Offline premium entitlement policy (how long cached Plus access is honoured offline) | Owner / Kiro Cloud | Plus features offline | See `docs/android/OFFLINE_ENTITLEMENT_POLICY.md`, which is a proposal. | OPEN |
| BLK-COPY-01 | Approved replacement copy where the references contain excluded features. Example: the Explore subtitle "Discover hidden places, local experiences, and real travel stories." and the "Local Experiences" card. | Owner | Explore | The excluded wording is removed without inventing new copy, and the slot is used for Local Awareness. See `SCREEN_INVENTORY.md`. | OPEN |
| BLK-RELEASE-01 | Final application ID, release keystore and Play Console listing | Owner | Release | Interim `com.rova.app` (ADR-A011). There is no release signing and no production deployment. | OPEN |
| BLK-LINK-01 | Verified domain for https App Links and referral links | Owner | Deep links, creator referrals | Only the `rova://` scheme with an allowlist is used. | OPEN |

## Backend (Kiro Cloud)

_Owned by Kiro Cloud. No backend blockers are present in this checkout._
