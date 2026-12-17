# Screen spec: Creator Programme

Owner module: `feature/creator` (Lane I). Entry point: the Explore "Refer a Friend" card (`explore.md`, INV-EXP-01).

Inventory IDs:
- INV-CR-01 Creator Program (landing)
- INV-CR-02 Creator application (bottom sheet over INV-CR-01)
- INV-CR-03 Creator Dashboard

References (folder name `Referral pagess` as on disk; all dated 2026-12-16 20:48; boards about 491–498 × 1024 px, phone screen about 438 px wide, about 0.82 dp per px at 360 dp; mockup status bars "10:24", "100%"):
- `ROVA_UI/Referral pagess/ROVA_Creator_Program.png`
- `ROVA_UI/Referral pagess/ROVA_Creator_Application.png`
- `ROVA_UI/Referral pagess/ROVA_Creator_Dashboard.png`

Governing text (KIRO_LOCAL):
- "Creator Programme | Applications, creator approvals, verified referrals, points and reward eligibility"
- "Initially 100 approved creators; creator application includes Instagram/X audience information, approved creators receive complimentary Plus. 1 point per qualifying footprint, 10 per verified referral. 2,500 active paying subscribers attributed to one eligible creator qualifies that creator for a sponsored international trip for up to four people; record eligibility for review, do not automatically book. Prevent duplicates, fraud and self-referral abuse; support legitimate reversals and audit history."
- "Creator Programme: application with Instagram/X fields, approval status, referral/reward dashboard based on verified backend data, accurate progress/eligibility, handling rejected and pending states. Travel-agency contact via configured email only."

Backend: B-15 (whether Trip Pass holders count toward 2,500; currently subscriptions only), B-17 (programme terms not published: applications return `503 creator_terms_not_published`). Android: A-LINK-01 (no verified domain for referral links).

Shared chrome on all three boards: a back arrow and the angular "M" mark with "Rove" in a toolbar row (no bell or avatar). Mark and spelling: canonical `RovaBrandLockup` (A-BRAND-01, rule 5). The inner-screen header with a lockup follows the reference (A-INV-14). A snowy-peak illustration bleeds off the top right and dot grids sit at the top right (no asset, A-INV-04). Typography: geometric sans. Background blush (#F8E4E1). Primary coral-terracotta (#C24D45 as drawn, gradient on buttons #CC5A50 → #B6443D; approved Deep terracotta #A9433E, A-BRAND-02).

Every photo, count, code and person is mockup data (rule 6).

---

## INV-CR-01 Creator Program

Route `CreatorProgramRoute`. Composable `CreatorProgramScreen`. Account.

### Layout (top to bottom)

1. Toolbar row, 48 dp: back arrow 24 dp at 16 dp inset; lockup about 22 dp tall, 16 dp after the arrow.
2. **Title**, about 16 dp below, 20 dp inset: "Creator" espresso and "Program" `primary`, bold about 28 sp. **Tagline**, 4 dp below: regular about 17 sp espresso.
3. **Hero card**, about 18 dp below, 12 dp inset: about 336 × 230 dp. Organic shape: top edge rises in a wave from the left to a raised right section; 28 dp bottom corners; 3 dp ivory outline. Full-bleed photo (Amalfi coast, mockup).
   - Glass chip in the raised section, 14 dp from the top and right: pill about 186 × 36 dp, white 25% fill, 1 dp white 60% border, `Icons.Outlined.Group` 20 dp white and the label (medium about 15 sp white).
4. **Benefits card**, 16 dp below, 16 dp inset: about 324 × 107 dp, 20 dp corners, white 55%, 1 dp white border. Two rows divided by a 1 dp line, each about 53 dp:
   - 40 dp rounded-square tile (10 dp corners, blush #F6DAD5) with an icon 24 dp `primary`, a 1 dp vertical `primary` divider about 24 dp tall, then the label (semibold about 17 sp espresso).
   - Row 1: crown icon "Free ROVA Plus". Row 2: `Icons.Outlined.Flight` "Sponsored trip for up to 4".
5. Decorative contour lines and a dot grid, about 40 dp tall.
6. **Threshold line**, centred, two lines: semibold about 16 sp espresso.
7. **"Apply now" button**, 16 dp below, 16 dp inset: full-width pill about 321 × 52 dp, `primary` gradient, label bold about 20 sp ivory.
8. **"Program terms"** underlined link, 14 dp below, centred: regular about 14 sp espresso.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Rove" | removed | Canonical lockup |
| "Creator" / "Program" | static | Title. KIRO_LOCAL spells "Programme"; the reference says "Program". Keep the drawn copy; owner to confirm one spelling (A-COPY-16). |
| "Create. Inspire. Get away." | static | |
| "100 creator spots" | server value, static template | "{n} creator spots" from `Programme.capacity` (100 initially). Whether the chip should show capacity or remaining spots (`capacity − active_creators`) is not stated; interim capacity, as drawn (A-INV-22). |
| "Free ROVA Plus" | static | Matches "approved creators receive complimentary Plus" |
| "Sponsored trip for up to 4" | static | Matches KIRO_LOCAL "up to four people" |
| "Reach 2,500 paid referrals to unlock your trip." | static with a server number, **wording issue** | Number from `Programme.trip_threshold`. KIRO_LOCAL: "2,500 active paying subscribers … qualifies that creator … record eligibility for review, do not automatically book". "unlock your trip" implies an automatic reward, and "paid referrals" is not the same measure as active paying subscribers. Kept as drawn pending owner copy (A-COPY-16). |
| "Apply now" | static | |
| "Program terms" | static | Link to `Programme.terms_url` |

### Components

`RovaToolbar` (back + lockup), two-colour title, `RovaOrganicHeroCard`, `RovaGlassChip` (proposed), `RovaBenefitList` (proposed: icon tile, divider, label), `RovaPrimaryButton` (gradient variant if Lane B keeps gradients), text link.

### Icons

`ArrowBack` (auto-mirrored), `Group` (outlined), crown (no Material Icons match; Material Symbols "crown", or `Icons.Outlined.WorkspacePremium` as the nearest), `Flight` (outlined).

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | Explore |
| Apply now | Open the application sheet. Disabled with a not-configured message when `terms_version` is null (B-17); disabled with a full message when `Programme.is_full` (copy missing, A-COPY-16). | `CreatorApplicationRoute` (bottom sheet) |
| Program terms | Open `terms_url` in a Custom Tab. Hidden when null (B-17). | external |

Routing by status (on entry, from `GET /creators/me`):

| `application_status` / `creator.status` | Screen |
|---|---|
| `none`, `withdrawn` | INV-CR-01 with Apply now |
| `pending` | INV-CR-01 with a pending state instead of Apply now. Not drawn (A-COPY-16, A-INV-22). |
| `rejected` | INV-CR-01 with a rejected state. Not drawn. Whether re-application is allowed is a server rule (`409 application_exists` otherwise). |
| `approved` with `creator.status = active` | Redirect to `CreatorDashboardRoute` |
| `creator.status = suspended` or `revoked` | Not drawn (A-COPY-16) |

### Contract data

`GET /api/v1/creators/me` (user) → `CreatorMe {application_status (none | pending | approved | rejected | withdrawn), application (Application | null), creator (CreatorProfile | null), programme (Programme {capacity, active_creators, is_full, terms_version, terms_url, trip_threshold})}`.

### States

Loading; terms not published (B-17: Apply disabled, terms link hidden, message wording from the not-configured pattern); programme full; pending; rejected; offline (cached `CreatorMe`, Apply disabled); session expired; error.

---

## INV-CR-02 Creator application

Route `CreatorApplicationRoute`, presented as a modal bottom sheet over INV-CR-01 (presentation change; SCREEN_INVENTORY). Composable `CreatorApplicationSheet`.

### Layout

1. Backdrop: INV-CR-01 dimmed with a black 30% scrim.
2. Sheet: full width, top corners 28 dp, `surface` blush (#F8E4E1), starting about 100 dp below the status bar. Drag handle 44 × 4 dp `primary`. Close `Icons.Filled.Close` 24 dp at the top right (48 dp target).
3. Title, 16 dp below the handle, 24 dp inset: "Become a" espresso and "creator" `primary`, bold about 26 sp. Subtitle, 4 dp below, regular about 15 sp.
4. Banner, 12 dp below: organic wavy strip about 334 × 76 dp with sky and clouds and a line-drawn plane. Mockup art, no asset (A-INV-04). Omitted when the asset is missing.
5. Fields, 12 dp below, 24 dp inset, 14 dp between groups. Each: label (semibold about 14 sp espresso, optional marker in regular), 6 dp gap, field about 316 × 40 dp visible (use 56 dp), 12 dp corners, white 60% fill, 1 dp white border, placeholder regular about 14 sp `onSurfaceVariant`.
   - "Full name" / "Your name"
   - "Email address" / "you@example.com"
   - "Instagram profile (optional)" / "@username or profile link"
   - "X profile (optional)" / "@username or profile link"
   - "Total audience": dropdown field with "Select follower range" and `Icons.Filled.KeyboardArrowDown` `primary`.
6. Helper, 8 dp below: "At least one social profile required." (regular about 12 sp espresso).
7. Terms row, 14 dp below: 24 dp checkbox (6 dp corners, 1.5 dp `primary` outline), 14 dp gap, "I agree to the " + underlined link "creator program terms" (regular about 15 sp).
8. "Submit application" primary pill, 16 dp below, full width, about 52 dp.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Become a" / "creator" | static | |
| "Tell us a little about yourself." | static | |
| "Full name" / "Your name" | static | Label / placeholder |
| "Email address" / "you@example.com" | static | Placeholder is an example address, not data |
| "Instagram profile" + " (optional)" / "@username or profile link" | static | |
| "X profile" + " (optional)" / "@username or profile link" | static | |
| "Total audience" / "Select follower range" | static | |
| Follower range options | **missing** | Contract enum `under_1k`, `1k_10k`, `10k_50k`, `50k_100k`, `100k_500k`, `500k_plus`. Labels not drawn. Proposal pending approval: "< 1K", "1K–10K", "10K–50K", "50K–100K", "100K–500K", "500K+" (A-COPY-16). |
| "At least one social profile required." | static | |
| "I agree to the " / "creator program terms" | static | Link opens `Programme.terms_url` |
| "Submit application" | static | |

### Validation (from `ApplicationCreate`)

| Field | Contract rule | Client check |
|---|---|---|
| `full_name` | 2–120 chars, required | Same |
| `contact_email` | email, required | Same. Pre-fill from `Me.email` is not drawn; interim empty. |
| `instagram_handle` | optional; `^@?[A-Za-z0-9._]{1,30}$` or an instagram.com / x.com / twitter.com profile URL | Same pattern |
| `x_handle` | optional; same pattern | Same pattern |
| at least one handle | "At least one social profile required." (drawn) | Submit disabled until one is valid. Server enforcement not stated in the schema (CC-12). |
| `audience_range` | enum, required | Dropdown |
| `accepted_terms_version` | 1–32 chars, required | The checkbox sends `Programme.terms_version`. With `terms_version` null, the sheet cannot be submitted (B-17). |

Field errors from `422 validation_failed` map to `field_errors[].field`. Error copy not drawn (A-COPY-16).

### Interactions

| Element | Action |
|---|---|
| Close, drag down, Back | Dismiss. If fields have input, confirm discard (copy missing). |
| Total audience | Dropdown menu of the six ranges |
| Terms link | Custom Tab |
| Submit application | `POST /api/v1/creators/applications` with `ApplicationCreate` and an `Idempotency-Key`. `201 Application {status: pending}` → close the sheet; INV-CR-01 shows the pending state. Errors: `409 application_exists`, `already_creator`, `creator_capacity_reached`; `422 terms_version_mismatch` (reload terms, re-accept); `503 creator_terms_not_published`. |

### States

Editing; submitting (button progress); submitted (sheet closes); field errors; offline (submit disabled); session expired; error.

---

## INV-CR-03 Creator Dashboard

Route `CreatorDashboardRoute`. Composable `CreatorDashboardScreen`. Account, approved creators only. Deep link `rova://creator/dashboard` (Android parser) / `rova://creator` (backend list): mismatch, A-INV-10.

### Layout (top to bottom)

1. Toolbar row (back + lockup).
2. Title "Creator" espresso + "Dashboard" `primary`, bold about 28 sp; tagline regular about 17 sp.
3. Plus chip, 10 dp below: crown icon 22 dp `primary` at the left of a blush pill about 160 × 32 dp (#F6DAD5) with "ROVA Plus active" (medium about 15 sp espresso).
4. **Progress hero**, 12 dp below: organic photo card about 340 × 205 dp (same shape as INV-CR-01), photo of a coast. Over the photo, 18 dp inset:
   - 44 dp rounded-square glass tile (12 dp corners, white 25%, 1.5 dp white border) with `Icons.Outlined.Flight` 24 dp white.
   - "684 / 2,500" white bold about 30 sp, 14 dp right of the tile; "Paid subscribers" white regular about 16 sp below.
   - Progress bar, 20 dp below: about 196 × 14 dp, fully rounded, white 50% track, `primary` fill proportional to progress, 1 dp white border.
   - "1,816 to go" white regular about 14 sp, 8 dp below.
5. **Referral code card**, 14 dp below, 16 dp inset: about 328 × 66 dp, 20 dp corners, white 55%, 1 dp white border. "Your referral code" (regular about 14 sp), code (bold about 22 sp, letter-spaced lightly). Copy button at the right: 40 dp rounded square (12 dp corners, white, 1 dp border) with `Icons.Outlined.ContentCopy` 22 dp `primary`.
6. **"Share referral link" button**, 12 dp below: full-width pill about 328 × 50 dp, `primary` gradient, `Icons.AutoMirrored.Outlined.Send` 24 dp and the label (semibold about 18 sp ivory).
7. **Stats card**, 12 dp below: about 328 × 64 dp, 20 dp corners, two halves split by a divider. Left: `Icons.Outlined.Group` 26 dp `primary`, "Joined" (regular about 14 sp) over the count (bold about 20 sp). Right: `Icons.Outlined.HowToReg` 26 dp `primary`, "Subscribed" over the count.
8. **"Referral activity" row**, 12 dp below: about 328 × 48 dp, 20 dp corners, white 55%: `Icons.Outlined.BarChart` 22 dp `primary`, label (semibold about 16 sp), `Icons.AutoMirrored.Filled.KeyboardArrowRight` 24 dp `primary`.
9. Decorative contour lines; "Program terms" underlined link at the bottom.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Creator" / "Dashboard" | static | |
| "Make every share count." | static | |
| "ROVA Plus active" | static, conditional | Shown when `CreatorProfile.plus_included` is true and `GET /entitlements` has an active `creator_grant` entitlement. Other states not drawn. |
| "684 / 2,500" | server | `Rewards.active_paying_subscribers` / `Rewards.trip_threshold`. "{a} / {b}" with grouping separators. |
| "Paid subscribers" | static | Label for `active_paying_subscribers`. Accurate only if "paid" means active paying (B-15: Trip Pass excluded today). |
| "1,816 to go" | server value, static template | `Rewards.remaining_to_threshold`, "{n} to go". At 0 or below: eligibility state, not drawn (see below). |
| "Your referral code" | static | |
| "ROVA-TIRTH" | server | `CreatorProfile.referral_code` (also `ReferralStats.referral_code`) |
| "Share referral link" | static | See referral link below |
| "Joined" / "960" | static / server | `ReferralStats.joined` |
| "Subscribed" / "684" | static / server | `ReferralStats.subscribed` (verified paid conversions, not reversed). Can differ from the hero number, which counts currently active paying subscribers. |
| "Referral activity" | static | |
| "Program terms" | static | |

### Interactions

| Element | Action | Target |
|---|---|---|
| Back | Pop | previous |
| Copy | Copy the code to the clipboard. Android 13+ shows the system confirmation; below 13 a snackbar (copy missing, A-COPY-16). | n/a |
| Share referral link | No referral link exists: the contract has only `referral_code`, and links need a verified domain (A-LINK-01). Interim: Android share sheet with the referral code string only (server data, no added sentence). Share text copy is missing (A-COPY-16). | system share |
| Referral activity | No target layout is drawn. Proposed `CreatorReferralActivityRoute` listing `ReferralStats.items[]` (`status`, `attributed_at`, `converted_at`; referred users are anonymous). Until a layout and status labels are approved, the row is hidden (no inert controls, A-INV-22). | proposed `CreatorReferralActivityRoute` |
| Program terms | Custom Tab to `Programme.terms_url` | external |

### Eligibility and points (required by KIRO_LOCAL, not drawn)

- `Rewards.eligibility {reward: sponsored_international_trip, status: pending_review | approved | rejected, qualified_at, active_paying_subscribers_at_qualification}` is not drawn. When non-null, the hero needs a state that says the eligibility is recorded for review, never that a trip is booked. `Rewards.note` (server text, default "Rewards are reviewed manually. Nothing is booked or paid automatically.") is the only available wording. Interim: show `note` under the progress hero when `eligibility` is non-null. Labels for the statuses are missing (A-COPY-16).
- Points (`Rewards.points_balance`, 10 per verified referral) are not drawn on the dashboard; they appear in the FP Wallet (INV-FP-04). No change.
- Reversals (`ReferralItem.status = reversed`) are only in the activity list, which has no layout.

### Contract data

- `GET /api/v1/creators/me` → `CreatorMe` (status routing, `creator.referral_code`, `creator.plus_included`, `programme.trip_threshold`, `programme.terms_url`).
- `GET /api/v1/creators/rewards` → `Rewards {points_balance, recent_entries, next_cursor, is_creator, active_paying_subscribers, trip_threshold, remaining_to_threshold, eligibility, note}`.
- `GET /api/v1/creators/referrals?limit=&cursor=` → `ReferralStats {referral_code, joined, subscribed, active_paying_subscribers, items[ReferralItem {status (joined | converted | reversed | rejected), attributed_at, converted_at}], next_cursor}`. `403 not_a_creator` for non-creators.
- `GET /api/v1/entitlements` for the Plus chip.

Progress bar fraction: `active_paying_subscribers / trip_threshold`, clamped to 0–1. Both are server values; the client computes only the bar width, never the counts.

### States

Loading; not a creator (`403 not_a_creator` → `CreatorProgramRoute`); suspended or revoked (not drawn, A-COPY-16); eligibility recorded (above); zero referrals (counts 0, no empty copy needed); offline (cached values with as-of, share still works); session expired; error.

### Mountain notes (all three screens)

No Mountain reference. Mountain `primary` for title accents, buttons, icons and the progress fill; `surfaceSecondary` for icon tiles; `background` and `surfaceCard`. Photos keep natural colours. The organic hero shapes do not change.

---

## Explore "Refer a Friend" card and referral code entry

- The Explore card ("Refer a Friend", "10 ROVA Points per verified referral.", "+10") opens `CreatorProgramRoute` (NAVIGATION_ROUTES). It reads as open to every user, while only approved creators have referral codes. Who should see the card (everyone, or non-creators as a pitch, or creators as a shortcut to the dashboard) is not stated (CC-12, A-INV-22). Interim: everyone; the route decides the screen by status (table above).
- Applying someone else's code (`POST /api/v1/creators/referrals {code}`) has no drawn UI. Not built until a placement is approved (A-INV-22). Errors to handle when it is: `404 invalid_referral_code`, `409 referral_already_applied`, `422 self_referral`, `creators_cannot_be_referred`, `referral_window_closed`, `already_subscribed`.

## Discrepancies

| Topic | Resolution |
|---|---|
| "Rove" and the "M" mark | Canonical lockup (A-BRAND-01) |
| "Program" vs "Programme" | Drawn copy kept; owner to choose (A-COPY-16) |
| "unlock your trip", "paid referrals" | Wording conflicts with "record eligibility for review" (A-COPY-16) |
| Referral link without a domain | Share the code only (A-LINK-01) |
| Referral activity target | Proposed route, hidden until a layout exists (A-INV-22) |
| Pending, rejected, suspended, eligibility states | Not drawn (A-COPY-16, A-INV-22) |
| Audience range labels | Not drawn; numeric proposal (A-COPY-16) |
| Travel-agency contact | Not on these screens; belongs to Help and Support (INV-PRF-07, A-INV-21) |
