# Screen spec: Google sign-in and first-run setup

> [Owner UI rules](../OWNER_UI.md) take precedence over older design notes below. The private APK uses consumer-facing copy with no environment indicators.

Owner modules: `feature/auth` (sign-in) and `feature/setup` (name, theme, permissions), Lane E.
Inventory IDs: INV-AUTH-01, INV-SET-01 to INV-SET-03.

Binding sources: `KIRO_LOCAL.md` ("Android Google-only sign-in over unbranded sunset artwork with native canonical logo overlay. No email/password/phone login or password recovery."), brand rules §5 (login and setup rows), onboarding rules §6, Mountain rules §5.

Measurement note: the sign-in reference is 853 px wide (about 0.42 dp per px at 360 dp). The setup references are 898 px wide (about 0.40 dp per px). All dp values are approximate.

Flow order used: `IntroRoute` → `SignInRoute` → `SetupNameRoute` → `SetupThemeRoute` → `SetupPermissionsRoute` → `ExploreRoute` (as in `NAVIGATION_ROUTES.md`). Mountain rules §5 list sign-in before the intro. Recorded as A-INV-02.

---

## INV-AUTH-01 Google sign-in

Reference: `ROVA_UI/auth/exec-8f490569-6e9b-410c-939a-29d2832e97ff.png`. Route `SignInRoute`. Composable `SignInScreen`.

### Layout (top to bottom)

1. **Full-bleed artwork** behind the status bar: a painted tropical beach at sunset. Leaning palms top left, jungle headland, pink and orange clouds, sun on the horizon, turquoise surf, wet sand reflections, red hibiscus flowers bottom left, a dark rock mid-beach. From about 60% of the height the art fades into a dark espresso gradient that fills the bottom 35%.
   - The mockup art cannot ship. A-ART-02 requires an unbranded sunset artwork with no baked-in lettering.
2. **Brand overlay**, top centre, about 37 dp below the status bar. The reference shows spaced ivory letters "R O V A" followed by a terracotta dot. The dot matches the forbidden "rova." with an added dot (brand rules §3). Replace with the approved reversed wordmark or symbol plus wordmark as a native overlay (`RovaWordmark` reversed treatment, A-BRAND-01). Add a subtle scrim only if contrast is poor (brand rules §6).
3. **Headline** centred at about 63% of the height: "Find your own way." on two lines ("Find your" / "own way."). Ivory, monospace, regular weight, about 28 sp.
4. **Google button**, about 24 dp below the headline. Pill, about 264 dp wide (about 52 dp side inset), about 42 dp tall in the reference. Use at least 48 dp. Fill ivory, 1.5 dp terracotta border, multicolour Google "G" mark 20 dp at the left, label in espresso, monospace, medium weight, about 14 sp.
5. **Legal links**, about 20 dp below: "Terms • Privacy", ivory, about 12 sp, centred, bullet separator.
6. Remaining bottom area: espresso gradient, empty, down to the navigation bar inset.

Corner style: the button is a full pill. No other containers.

### Strings

| String | Kind | Notes |
|---|---|---|
| "R O V A" + dot | Removed | Mockup lettering and invented dot. Canonical reversed wordmark overlay. |
| "Find your" / "own way." | Static | Shown only in this reference. Keep. |
| "Continue with Google" | Static | Allowed by Google Sign-In branding guidelines. Use Google's official "G" asset, not a redrawn icon. |
| "Terms" | Static link | Target URL does not exist in any input. A-INV-01. |
| "•" | Static | Separator. |
| "Privacy" | Static link | Target URL missing. A-INV-01. |

No email, phone, password, guest or "forgot password" control appears, which matches `KIRO_LOCAL.md`. Onboarding rules §6 propose email sign-in and guest access. `KIRO_LOCAL.md` wins and neither is built.

### Components

| Element | Component |
|---|---|
| Artwork | Full-bleed `Image` with `ContentScale.Crop`, separate from the brand layer |
| Brand | `RovaWordmark` (reversed) or `RovaBrandLockup` |
| Google button | `RovaSecondaryButton` variant with leading Google mark, or Google's Credential Manager "Sign in with Google" button. Lane E chooses. It must keep the reference's pill shape and ivory fill. |
| Legal links | Text links. No registry entry yet. Proposed `RovaTextButton` / link style. |
| State messages | `RovaStateView` / inline message under the button |

### Colours

| Element | Theme role | Approx. hex |
|---|---|---|
| Headline, legal links | `onScrim` (fixed ivory on art) | #F7EBD6 |
| Button fill | `surface` (fixed ivory) | #F8EBD3 |
| Button border | `primary` | #C0532F (Burnt Terracotta #BD623E) |
| Button label | `onSurface` | #2B1A10 (Espresso #432719) |
| Bottom gradient | fixed scrim | #5A2A18 → #2A140C |

These colours are fixed over the artwork in both themes, because the artwork does not change with the theme.

### Interactions

| Control | Action | Target |
|---|---|---|
| Continue with Google | Credential Manager Google ID flow, then `POST /api/v1/auth/google` with the ID token | First run: `SetupNameRoute` (replaceAll). Returning user with setup complete: `ExploreRoute` (replaceAll). |
| Terms | Open the configured URL in a Custom Tab | A-INV-01 |
| Privacy | Open the configured URL in a Custom Tab | A-INV-01 |
| System back | Exit app | n/a |

### Backend data

Canonical 0.2.0 (revised):
- `POST /api/v1/auth/google` (public, 20/min per IP) with `GoogleSignInRequest` → `SignInResponse {token_type, access_token, access_expires_at, refresh_token, refresh_expires_at, is_new_user, user: Me}`.
- `Me {id, display_name, email, setup_required, onboarding_completed_at, created_at, roles, is_creator, preferences, consents}`. **There is no `photo_url`.** The avatar uses the Google account photo URI from the Credential Manager result, kept locally (CC-17).
- Routing after sign-in: `user.setup_required = true` (no display name yet) → `SetupNameRoute`. Otherwise, if the local `OnboardingProgress` shows theme and permissions done or `user.onboarding_completed_at` is set → `ExploreRoute`; else continue at the first unfinished local step. At the end of setup the client sends `PATCH /api/v1/me {onboarding_completed: true}`.
- `display_name` (from the Google profile on the device, or `Me.display_name` if already set) pre-fills the name setup field.
- Errors: `503 google_sign_in_not_configured` (B-01, NOT_CONFIGURED state), `401 invalid_id_token` / `id_token_expired` / `id_token_replayed` (retry once with a fresh token, then ER), `503 identity_provider_unavailable` (ER with retry), `403 account_suspended` (message copy missing, A-COPY-04).
- Sessions: `POST /auth/refresh` rotates the single-use refresh token; `401 session_revoked` or `refresh_token_reused` → `SignInRoute` with the session-expired message (copy missing, A-COPY-04).

### States

| State | Shown | Handling |
|---|---|---|
| Default | Yes | As above |
| Signing in | No | Button shows progress and is disabled. Copy needed (A-COPY-04). |
| User cancelled | No | Return to default silently |
| Offline | No | `RovaStatusBanner` offline variant. Copy from system-states offline banner does not fit (it mentions downloaded maps). A-COPY-04. |
| Not configured (`rova.auth.googleWebClientId` empty) | No | "Sign-in not configured" per A-AUTH-01 |
| Server error / token rejected | No | Inline error. Generic error copy from INV-SYS-06 may be reused. |
| Session expired / revoked (arrived from expiry) | No | Message explaining the user was signed out. Copy missing (A-COPY-04). |
| No Google account on device | No | Credential Manager handles the add-account prompt |

### Mountain theme notes

No Mountain sign-in reference exists. The sign-in screen appears before the theme is chosen on first run, so the sunset artwork is used. A returning Mountain user who signed out also sees it. Whether a Mountain-specific artwork is wanted is an open owner question (listed under A-INV-04).

---

## Setup screens: shared chrome

The three setup references share:
- **Header**, 56 dp: back arrow (`Icons.AutoMirrored.Filled.ArrowBack`, espresso, 24 dp, 48 dp target) at the left, about 20 to 30 dp inset; centred spaced "R O V A". Replace the letters with the canonical centred `RovaWordmark` (brand rules §5: "Same approved centered wordmark in consistent header position").
- **Stepper** centred below the header: three nodes joined by 1 dp lines about 33 to 40 dp long, with a step label below in espresso monospace about 12 sp.
- **Decorative layer**: blush organic blobs in the top-right and bottom corners, thin dotted contour lines, sage leaf sprigs. No card or border.
- **Primary button** anchored at the bottom: full-width pill (about 12 to 16 dp side inset), deep terracotta fill, ivory label about 15 sp. The reference height is about 44 dp. Use 52 to 56 dp to meet the 48 dp minimum.

**Stepper inconsistency (A-INV-03, A-COPY-03):**

| Screen | Label | Completed node | Active node | Upcoming node |
|---|---|---|---|---|
| Name | "Step 1 of 3" | n/a | Deep terracotta filled dot | Pale beige filled dot |
| Theme | "2 / 3" | Terracotta filled dot with white check | Terracotta filled dot | Ivory dot with beige outline |
| Permissions | "Setup 3 of 3" | Sage filled dot, no check | Terracotta filled dot | n/a |

The permissions reference is the newest file (16:43 against 16:39). Proposal for owner confirmation: one `RovaSetupStepper` component using the theme screen's check mark for completed steps (the only variant that does not rely on colour alone) and one label format. The label format is copy and is not chosen here. Until the owner decides, each screen shows its own reference label.

| Element | Theme role | Approx. hex |
|---|---|---|
| Background | `background` | #FAF0EA (warm ivory with a blush cast) |
| Decorative blobs | `surfaceVariant` | #F3E1DC (Blush #F5E9E6) |
| Primary button | `primary` (strong) | #A54A40 (Deep terracotta #A9433E) |
| Button label | `onPrimary` | #FAF3E7 |
| Text | `onBackground` | #3A2418 (Espresso) |
| Secondary text | `onSurfaceVariant` | #7A5E50 |
| Sage accents | illustration token | #8C9572 |

---

## INV-SET-01 Name setup

Reference: `ROVA_UI/Setup Screen/ROVA Beach Name Setup Screen-1.png`. Route `SetupNameRoute`. Composable `SetupNameScreen`.

### Layout

1. Header (shared).
2. Stepper at about 80 dp from the top, label "Step 1 of 3" at about 100 dp.
3. Illustration, about 137 dp tall, centred: a cream luggage tag with dotted stitching and a terracotta string loop, a dashed sage route ending at a terracotta location pin on the left, a palm tree, a setting peach sun and teal waves on the right, dot-matrix sand under the tag. Bundled flat art (asset not available, A-INV-04).
4. Headline, centred, two lines: "What should we" / "call you?". Espresso, monospace, about 28 sp.
5. Subtitle, centred, about 14 sp: "Make ROVA a little more yours."
6. About 40 dp gap.
7. Text field: outlined, about 322 dp wide (about 19 dp inset), about 63 dp tall, 12 to 16 dp corner radius, 1 dp beige border (#D8C3B5), ivory fill. Floating label "Your name" in sage (#8A9470), about 12 sp. Value in espresso about 15 sp. Terracotta cursor.
8. Helper text, centred, about 12 sp, about 36 dp below the field: "You can change this later."
9. Bottom decorative wave and sage leaves.
10. "Continue" primary pill.

### Strings

| String | Kind | Notes |
|---|---|---|
| "R O V A" | Removed | Canonical wordmark |
| "Step 1 of 3" | Static | See stepper inconsistency |
| "What should we call you?" | Static | Wraps after "we" in the reference |
| "Make ROVA a little more yours." | Static | Spelling ROVA is correct |
| "Your name" | Static | Field label |
| "Tirth Chudasama" | **Illustrative data** | Never ship. Pre-fill from the Google account `display_name` when available (Mountain rules §5: "prefilled from Google where available"). Empty field otherwise. |
| "You can change this later." | Static | |
| "Continue" | Static | |

### Interactions

| Control | Action | Target |
|---|---|---|
| Text field | Edit display name. IME action Done submits. | n/a |
| Continue | Save the name (`PATCH /api/v1/me` `display_name`), mark `nameConfirmed` | `SetupThemeRoute` |
| Back arrow | **Ambiguous.** The reference shows a back arrow on step 1, but sign-in replaces the stack, so there is no earlier in-flow destination. Options: exit the app, or sign out and return to sign-in. Lane E decides. Do not hide the arrow, since it is in the approved layout. | n/a |

### Backend data

`GET /api/v1/me` → `Me.display_name`. `PATCH /api/v1/me` with `MeUpdate {display_name}`. Contract constraint: `display_name` 1–60 characters (no character-class rule). Server errors come as `422 validation_failed` with `field_errors[{field: "display_name", code, message}]`. Setting the name clears `Me.setup_required`.

### States

| State | Shown | Handling |
|---|---|---|
| Pre-filled | Yes | |
| Empty | No | Continue disabled. No copy needed. |
| Invalid (server rule) | No | Field error text. Copy missing (A-COPY-04). |
| Saving | No | Button progress |
| Offline / save failed | No | Save locally as pending, continue, sync later. Only if the contract allows pending `/me` updates. Otherwise show an error with retry. |
| Session expired | No | `SignInRoute` (replaceAll) |

---

## INV-SET-02 Theme setup

Reference: `ROVA_UI/Setup Screen/ROVA theme setup_ beach or mountain-2.png`. Route `SetupThemeRoute`. Composable `SetupThemeScreen`.

### Layout

1. Header (shared). Sage palm leaves bleed in from the top right.
2. Stepper: completed node with check, terracotta line, active node, pale line, upcoming outlined node. Label "2 / 3".
3. Headline, centred, one line: "Where do you feel at home?" about 22 to 24 sp.
4. Subtitle, centred, in secondary brown, about 13 sp: "Choose your app theme."
5. **Beach option card**, about 24 dp below. About 322 dp wide, about 191 dp tall, 16 dp corner radius. A painted illustration fills the top about 155 dp, clipped to the card's top corners with a rounded bottom-right corner. Label "Beach" at the bottom left, espresso, about 16 sp. Selected state: 2 dp deep terracotta border and a 22 dp filled terracotta circle with a white check at the top right of the image.
6. **Mountain option card**, about 16 dp below, same size. Snow-capped peak, pine forest and a flower meadow. Label "Mountain". Unselected state: 1 dp beige border and a 22 dp empty circle with an espresso outline.
7. Helper text, centred, about 12 sp: "Change anytime in Settings."
8. "Continue" primary pill. A sage leaf sprig bleeds in at the bottom left.

### Strings

| String | Kind | Notes |
|---|---|---|
| "2 / 3" | Static | See stepper inconsistency |
| "Where do you feel at home?" | Static | Mountain rules §5: theme "is not a gender question and does not determine destination recommendations". The copy is compatible. |
| "Choose your app theme." | Static | |
| "Beach" | Static | Matches brand naming table |
| "Mountain" | Static | Matches brand naming table |
| "Change anytime in Settings." | Static | |
| "Continue" | Static | |

### Components

| Element | Component |
|---|---|
| Option cards | No registry entry. Proposed `RovaSelectableImageCard` (Lane B). Semantics: radio group (`Modifier.selectableGroup`, `Role.RadioButton`). The check icon plus border width shows selection without colour alone. |
| Card artwork | Bundled flat illustrations. They are illustrations, not destination photos, so they do not need to depict a real place. The mockup art is not an asset (A-INV-04). |

### Interactions

| Control | Action | Target |
|---|---|---|
| Beach card | Select `VisualTheme.BEACH` | n/a |
| Mountain card | Select `VisualTheme.MOUNTAIN` | n/a |
| Continue | Persist locally (DataStore) and sync `PATCH /api/v1/me/preferences` with `PreferencesUpdate {travel_theme: beach \| mountain}`. Mark `themeChosen`. | `SetupPermissionsRoute` |
| Back | Previous step | `SetupNameRoute` |

**Ambiguity:** the reference shows Beach already selected. It is not stated whether this is a default or the state after a tap. Proposal: preselect the theme currently applied (Beach on first run) so Continue is always enabled. Also not stated: whether the screen re-tints immediately when Mountain is selected. Proposal: apply on selection so the user sees the result, which Mountain rules §6 allow ("Switch theme without resetting navigation"). Lane E to confirm.

### Backend data

`GET/PATCH /api/v1/me/preferences` → `Preferences {travel_theme (beach | mountain | null until chosen), appearance (light | dark | system), locale, distance_unit, updated_at}`. The Android `VisualTheme.BEACH/MOUNTAIN` maps to `travel_theme`. A null `travel_theme` on a returning user means the theme step is still due. Appearance is separate and is not asked here (Settings, INV-PRF-06).

### States

Default and selected are shown. Required but not shown: offline (persist locally, sync later), sync failed (silent retry, no blocking), session expired.

### Mountain theme notes

This screen is where the theme is chosen. When Mountain is selected: background #EEF1ED, primary #25493F, selected border and check in #25493F, card surface #F7F8F3 (proposed tokens, A-BRAND-02). The card artwork does not change.

---

## INV-SET-03 Permission setup

Reference: `ROVA_UI/Setup Screen/ROVA beach permissions onboarding screen.png`. Route `SetupPermissionsRoute`. Composable `SetupPermissionsScreen`.

### Layout

1. Header (shared).
2. Stepper: two sage completed nodes, sage lines, terracotta active node. Label "Setup 3 of 3".
3. Illustration banner, full width, about 145 dp tall, with a wavy organic bottom edge: palm tree, sage headland, teal sea, a large terracotta location pin with sun-ray ticks, a dotted terracotta route.
4. Headline, **left aligned** (unlike the name and theme screens), about 28 sp: "Ready to explore?"
5. Subtitle, left aligned, about 14 sp, secondary brown: "Choose what ROVA can access."
6. **Permission row card: Location.** About 340 dp wide (about 10 dp inset), about 65 dp tall, 16 dp corner radius, lighter ivory fill (#FBF3EE), no border. Contents left to right: outlined location pin icon 24 dp; 1 dp sage vertical divider; title "Location" about 16 sp; subtitle "Nearby places and navigation" about 12 sp; trailing "Allow" button (outlined pill, blush fill #F6E0DA, 1 dp terracotta border, terracotta label about 14 sp, about 70 × 27 dp visible, 48 dp touch target).
7. **Permission row card: Notifications**, about 10 dp below, same structure. Bell icon. Title "Notifications", subtitle "Crowd and local alerts", "Allow".
8. **Consent note**, about 28 dp below, inset 20 dp: shield-with-check outline icon and two lines of text, about 13 sp: "With your consent, location data helps estimate crowds."
9. Flexible spacer.
10. "Start exploring" primary pill.
11. "Not now" underlined terracotta text link, centred, about 14 sp.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Setup 3 of 3" | Static | See stepper inconsistency |
| "Ready to explore?" | Static | |
| "Choose what ROVA can access." | Static | |
| "Location" | Static | |
| "Nearby places and navigation" | Static | Foreground location only (onboarding rules §6) |
| "Allow" (×2) | Static | |
| "Notifications" | Static | |
| "Crowd and local alerts" | Static | Maps to `NotificationType.CROWD_ALERT` and `LOCAL_AWARENESS` |
| "With your consent, location data helps estimate crowds." | Static | See consent gap below |
| "Start exploring" | Static | |
| "Not now" | Static | |

### Components

| Element | Component |
|---|---|
| Permission rows | No registry entry. Proposed `RovaPermissionRow` (Lane B), reused in Settings and Privacy if that reference uses the same pattern. |
| Allow | `RovaSecondaryButton` small variant (outlined pill) |
| Start exploring | `RovaPrimaryButton` |
| Not now | Text link |

### Icons

| Element | Material icon |
|---|---|
| Location | `Icons.Outlined.LocationOn` (outlined pin with a circle) |
| Notifications | `Icons.Outlined.Notifications` |
| Consent note | `Icons.Outlined.VerifiedUser` (shield with check) |

### Interactions

| Control | Action | Target |
|---|---|---|
| Allow (Location) | Native `ACCESS_FINE_LOCATION` + `ACCESS_COARSE_LOCATION` request (user may grant approximate only). Never background location. | n/a |
| Allow (Notifications) | Android 13+: native `POST_NOTIFICATIONS` request. Below Android 13 the permission is granted at install, so the row shows the granted state. | n/a |
| Start exploring | Mark `permissionsExplained`, finish setup | `ExploreRoute` (replaceAll) |
| Not now | Same as Start exploring without requesting anything | `ExploreRoute` (replaceAll) |
| Back | Previous step | `SetupThemeRoute` |

### Consent gap (onboarding rules §6)

Rules §6: "Crowd heatmap data contribution is a distinct, optional consent; never equate device location permission with consent to upload location samples. Clearly describe actual collection, aggregation and retention behavior and offer a way to revoke consent."

The reference shows only an informational sentence with no control. It does not describe collection, aggregation or retention, and there is no opt-in. Resolution:
- `UserPreferences.crowdContributionConsent` stays `false` by default. Granting location does not change it.
- The consent control and its disclosure copy are missing. A-COPY-04. Do not invent the disclosure.
- Until resolved, keep the reference sentence as shown. The only approved control is the Settings "Crowd data contribution" switch (INV-PRF-06, `profile-settings.md`). It still lacks the disclosure copy and policy version, so it cannot be turned on yet.

### Backend data

None for the OS permissions. Consent, once a control exists: `PUT /api/v1/me/consents/location_contribution` with `ConsentUpdate {granted, policy_version}` (the version of the privacy text shown, 1–32 chars; B-13 supplies it) → `Me` with `consents[] {purpose, granted, policy_version, updated_at}`. The contract has four consent purposes: `location_contribution`, `community_sharing`, `crowd_alerts`, `push_notifications`. Granting the Android notification permission is not the `push_notifications` consent; whether the server needs that consent before sending push is a question for Kiro Cloud (CC-17). The Settings board draws the crowd-contribution switch (INV-PRF-06), which is the only drawn consent control.

The subtitle "Crowd and local alerts" promises Local Awareness alerts, but `NotificationOut.type` has no Local Awareness value (CC-17).

### States

| State | Shown | Handling |
|---|---|---|
| Both not requested | Yes | As above |
| Granted | No | Row trailing control must change. Copy and visual not in reference (A-COPY-04). |
| Approximate location only | No | Treat as granted for nearby features. Copy for "precise location off" not in reference. |
| Denied / permanently denied | No | Row offers system Settings. Copy missing (A-COPY-04). The app continues with manual area selection. |
| Notifications not applicable (pre-13) | No | Show granted |

### Mountain theme notes

Setup permissions runs after the theme choice, so Mountain users see this screen in Mountain tokens: primary #25493F replaces the terracotta button, Allow border and active node; blush surfaces become #DEE5DB / #F7F8F3. The beach illustration banner has no Mountain counterpart in the references (A-INV-04). Mountain rules §3 allow mountain motifs for decorative backgrounds, so a Mountain variant is expected but not supplied.
