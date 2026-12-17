# Screen spec: ROVA Plus upgrade, plans, Trip Pass and purchase results

Owner modules: `feature/plus` (dialogs, gating UI), `feature/billing` (Google Play Billing, verification), Lane I. Entitlements: `core/entitlements` (Lane C).

Inventory IDs:
- INV-PLUS-01 Plus page behind the modal concepts (full-screen layout, not built as a page)
- INV-PLUS-02 Trip pass dialog
- INV-PLUS-03 "Your subscription" bottom sheet
- INV-PLUS-04 Purchase success dialog
- INV-PLUS-05 Payment unsuccessful dialog
- INV-PLUS-06 Amalfi full-screen paywall (older, not built as a page)

References:
- `ROVA_UI/ROVA PLUS/Four ROVA Plus modal concepts (1).png` (1774 × 887, dated 2026-12-17 16:56): four phones, each screen about 400 px wide (about 0.9 dp per px). Mockup status bars "10:24", "92%". Panel 1 Trip pass dialog, panel 2 subscription sheet, panel 3 success, panel 4 failure. The same Plus page (INV-PLUS-01) is drawn behind all four under a dark scrim.
- `ROVA_UI/ROVA PLUS/ROVA Plus Amalfi travel app mockup.png` (1024 × 1536, dated 2026-12-17 15:51; screen about 645 px wide, about 0.56 dp per px). Mockup status bar "12:30".

Governing text:
- KIRO_LOCAL: "ROVA Plus: Hidden Gems, advanced 3D terrain, future crowd predictions. India monthly: INR 499. International monthly: USD 5. Trip Pass: INR 100/day, minimum three days, no product-defined maximum. Prices and entitlements supplied by server and reconciled with configured billing channel; do not assume unapproved foreign Trip Pass pricing. Use the compact approved upgrade/payment popups, not invented full-screen paywalls." "ROVA Plus: approved compact upgrade, plan and trip pass dialogs. Validate duration, use server-supplied catalog and confirmed billing channel, real purchase pending/error/cancel/restore/expiry states, server verification and entitlement sync. Never unlock paid functionality through local flags. Unknown product IDs or keys are explicit integration blockers."
- Brand rules §4/§5: "Premium lockup: canonical wordmark/symbol plus a separate text label 'Plus'; never invent a second premium logo." "Plus paywall: Canonical wordmark plus 'Plus' label; dotted accents can frame the heading only as decoration." "Trip-pass/payment dialogs: Text heading and status icon normally sufficient; avoid a new logo inside a small modal." Never "ROVA PLUS+".
- Backend: B-21 (no yearly plan; trip-planning copy excluded), B-16 (Trip Pass multi-quantity), B-02 (Play products not configured: plans return `purchasable: false, unavailable_reason: billing_not_configured`).
- Demo mode: purchases are simulated, labelled "Simulated purchase. No payment is taken." and verified through `POST /api/v1/billing/verify` on the demo backend (DEMO_MODE.md). The UI is the same in both modes.

Typography: technical monospace (both boards).

Prices drawn (₹499/month, ₹100/day, ₹300, ₹4,999/year) are illustrative. Every price comes from `GET /plans`; Google Play's localised price is authoritative at checkout (`PlanOut.price` description).

---

## INV-PLUS-01 Plus page behind the modal concepts (not built as a page)

Drawn behind every dialog on the 16:56 board, full screen, under a 50% espresso scrim:
- Beach photo background (palms, white building, sea), mockup photography.
- "ROVA PLUS" typed in spaced uppercase monospace with a superscript "+" (forbidden: "ROVA PLUS+", brand rules §3).
- Tagline, two lines: "Plan, explore and travel" / "with more flexibility."
- Feature list (icon + text): `Bolt` "Unlimited trip planning"; `Map` "Save and organise trips"; `Download` "Offline access".
- Two plan cards side by side: "Monthly" / "₹499/month" with a selected radio; "Yearly" / "₹4,999/year" / "Save 16%" chip with an empty radio.
- Full-width button "Get ROVA Plus" and the underlined link "Restore purchase".

Resolution:
- The full-screen page is not built. KIRO_LOCAL asks for compact popups and forbids "invented full-screen paywalls". The page is approved only as the backdrop of the dialogs. Its approved parts (plan cards, button, restore link) are reused inside the compact plans dialog below.
- "Unlimited trip planning" and "Save and organise trips": **removed** (AI itinerary and trip planning are excluded; B-21).
- "Offline access": **removed**. Standard 2D offline maps are free (KIRO_LOCAL), so listing offline access as a Plus benefit is false.
- "Yearly", "₹4,999/year", "Save 16%": **removed** (B-21: no yearly plan).
- Tagline: interim deletion-only variant "Explore and travel with more flexibility." ("Plan," removed, first letter capitalised). Owner to approve (A-COPY-15).
- Typed "ROVA PLUS⁺": replaced by `RovaPlusLockup` (canonical mark + separate "Plus" label).

## INV-PLUS-06 Amalfi full-screen paywall (older, not built as a page)

Layout as drawn: close × at the top left; "Restore" text at the top right; dot-grid accents framing spaced "R O V A  P L U S"; a full-bleed Amalfi coast photo (not a ROVA destination, mockup); a dark translucent feature card with four rows; two price cards; a full-width "Get ROVA Plus" pill.

Feature rows (icon, text):
| Icon drawn | Text | Status |
|---|---|---|
| Group of people | "Crowd predictions" | **Used** (approved string for `CROWD_PREDICTIONS`) |
| Map pin | "Hidden nearby gems" | **Used** (approved string for `HIDDEN_GEMS`) |
| Mountain outline | "Advanced 3D terrain" | **Used** (approved string for `TERRAIN_3D`) |
| Infinity | "Unlimited Local Awareness" | **Removed**. KIRO_LOCAL lists Local Awareness as free and Plus as three features; the contract `Features` has no such feature (A-LA-01, research doc). |

Price cards: "₹499/month"; "₹100/day" / "Min. 3 days.". These match the server catalogue values and give the Trip Pass card content that the newer board lacks (the newer board's second card was Yearly, now removed).

Not built as a page for the same reason as INV-PLUS-01. It is the source of the feature strings and the Trip Pass card.

---

## Compact upgrade and plans dialog (composed from approved parts)

Routes `PlusUpgradeRoute(feature: String)` and `PlusPlansRoute`, both dialog destinations. Composable `PlusPlansDialog`. No reference draws a compact upgrade dialog with plan selection. The composition below uses only approved strings and components from INV-PLUS-01/02/06 and the dialog style of INV-PLUS-02/04/05. **Owner approval needed (A-INV-16).** It is reversible.

Presentation: modal bottom sheet (as INV-PLUS-03), top corners 28 dp, `surface` ivory (#FAF0E6), drag handle 40 × 4 dp, close × at the top right (40 dp target 48 dp), 20 dp padding. Scrim black 40%.

Content top to bottom:
1. `RovaPlusLockup`, about 24 dp tall, left aligned. No dot grids inside the small sheet (brand rules: decoration only around paywall headings).
2. Tagline (interim, A-COPY-15): "Explore and travel with more flexibility." about 15 sp.
3. Feature rows (16 dp gap): for `PlusUpgradeRoute(feature)`, the row for that feature first; for `PlusPlansRoute`, all three in the Amalfi order. Each row: 24 dp outline icon (`Icons.Outlined.Groups` crowd predictions, `Icons.Outlined.LocationOn` hidden gems, `Icons.Outlined.Terrain` 3D terrain), 16 dp gap, label about 15 sp. The list shows only features the server reports in `PlanOut`/`Features` (three today).
4. Plan cards, 16 dp below, side by side, 10 dp gap, each about 160 × 72 dp, 12 dp corners, 1 dp border, radio at the top right (selected: `primary` filled radio; unselected: outline). From INV-PLUS-01's card style:
   - Monthly: "Monthly" (medium about 15 sp) / price + "/month" (about 15 sp). Plan: `kind = subscription`, `billing_period = P1M`, the market returned by the server (`IN`: INR 499; `INTL`: USD 5).
   - Trip pass: "Trip pass" (title taken from INV-PLUS-02) / price + "/day" / "Min. {n} days" (from `min_units`). Shown only when the server returns a `trip_pass` plan for the market. For `INTL`, no Trip Pass price is approved (KIRO_LOCAL), so the card is absent unless the server returns one.
5. "Get ROVA Plus" primary pill, full width, 48 dp (INV-PLUS-01).
6. "Restore purchase" underlined text link, centred (INV-PLUS-01).

Interactions:

| Element | Action |
|---|---|
| Close, scrim, Back | Dismiss to the screen that opened it |
| Plan card | Select |
| Get ROVA Plus, Monthly selected | Launch the Play subscription flow for `provider_products[0]` (`product_id`, `base_plan_id`) with `setObfuscatedAccountId(billing_account_id)`. On a purchase: `POST /api/v1/billing/verify {provider: google_play, kind: subscription, product_id, purchase_token}` with an `Idempotency-Key`. Show INV-PLUS-04 or INV-PLUS-05. |
| Get ROVA Plus, Trip pass selected | Open `TripPassRoute` (INV-PLUS-02) |
| Restore purchase | `queryPurchasesAsync` for subscriptions and in-app products, verify each unacknowledged or active purchase, then refresh `GET /entitlements`. Result copy not drawn (A-COPY-15). |
| Plan not purchasable (`purchasable = false`) | Card selectable, button disabled, reason shown. Copy for `unavailable_reason` (for example `billing_not_configured`) missing (A-COPY-15, A-BILL-01). |
| Signed out | Plus needs an account. Route to `SignInRoute` first. |

After a granted purchase the dialog closes and the locked screen re-reads entitlements (NAVIGATION_ROUTES "Dialogs"). Nothing unlocks from the Play result alone: only `VerifyPurchaseResponse.entitlements` or `GET /entitlements` unlocks.

---

## INV-PLUS-02 Trip pass dialog

Route `TripPassRoute` (dialog). Composable `TripPassDialog`. Reference: modal board, panel 1.

### Layout

Centred dialog about 273 dp wide (wrap to 280–312 dp), 16 dp corners, `surface` ivory (#FAF0E6), 20 dp padding, no shadow beyond the scrim.
1. Title row: "Trip pass" (monospace about 18 sp espresso) at the left; `Icons.Filled.Close` 22 dp at the right (48 dp target).
2. Duration stepper, 18 dp below: pill about 232 × 40 dp, `surfaceVariant` (#F1E3DA), `Icons.Filled.Remove` 22 dp at the left, value "3 days" centred (about 16 sp), `Icons.Filled.Add` 22 dp at the right. Each button 48 dp target.
3. Rate line, 10 dp below, centred: "₹100/day · Min. 3 days" (about 12 sp `onSurfaceVariant`).
4. 1 dp divider, 14 dp below.
5. Total row, 14 dp below: "Total" (about 16 sp) at the left, amount (about 16 sp, medium) at the right.
6. "Continue to payment" primary pill, 16 dp below, full dialog width, 48 dp.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Trip pass" | static | KIRO_LOCAL calls the product "Trip Pass"; the dialog title uses lower-case "pass". Keep as drawn. |
| "3 days" | computed, static template | "{n} days" |
| "₹100/day · Min. 3 days" | server values, static template | "{price}/day · Min. {min_units} days" from `PlanOut.price` and `min_units` |
| "Total" | static | |
| "₹300" | computed | `price.amount_minor × n`, formatted in `price.currency`. Display only; Play's price for the quantity is authoritative at checkout. |
| "Continue to payment" | static | |

### Interactions

| Element | Action |
|---|---|
| − | Decrease by 1; disabled at `min_units` (3) |
| + | Increase by 1. No product maximum (`max_units = null`). The practical upper bound is the Play multi-quantity limit configured for the product (B-16, A-BILL-02); disable + at that bound. |
| Continue to payment | Launch the Play one-time purchase for the `trip_pass` product with quantity `n` (multi-quantity, B-16). Then `POST /billing/verify {kind: trip_pass, …}`. Server rejects fewer than 3 (`422 trip_pass_duration_invalid`). Show INV-PLUS-04 or INV-PLUS-05. |
| Close | Back to the plans dialog |

---

## INV-PLUS-03 "Your subscription" bottom sheet

Proposed route `SubscriptionRoute` (bottom-sheet dialog, no arguments; SCREEN_INVENTORY "Proposed route changes"). Composable `SubscriptionSheet`. Reached from Settings "Manage subscription" and the Profile Plus banner for Plus users. Reference: modal board, panel 2.

### Layout

Bottom sheet, top corners 28 dp, `surface` ivory, drag handle 40 × 4 dp (`outline` grey), 20 dp padding.
1. Title row: "Your subscription" (about 20 sp) and × at the right.
2. Status chip, 12 dp below: pill about 70 × 26 dp, sage container (#CFE0B8), "Active" (about 14 sp, dark green #2F4A2A).
3. Plan line, 10 dp below: "Monthly plan · ₹499/month" (about 15 sp).
4. Billing line, 6 dp below: "Next billing date: 17 Jan 2027" (about 15 sp).
5. 1 dp divider, 14 dp below.
6. Rows, 48 dp each, divided: `Icons.Outlined.Settings` "Manage subscription" >; `Icons.Outlined.ReceiptLong` "Billing history" >.

### Strings

| String | Kind | Notes |
|---|---|---|
| "Your subscription" | static | |
| "Active" | static, chosen by status | `EntitlementOut.status = active`. Labels for `grace`, `on_hold`, `paused`, `expired`, `revoked`, `refunded` are not drawn (A-COPY-15). |
| "Monthly plan · ₹499/month" | static template + server | "Monthly plan · {price}/month" from the `PlanOut` matching `plan_code` |
| "Next billing date: 17 Jan 2027" | static template + server | "Next billing date: {date}" from `ends_at` when `auto_renewing = true`. Non-renewing ("ends on") wording not drawn (A-COPY-15). |
| "Manage subscription" | static | |
| "Billing history" | static | |

### Interactions

| Element | Action |
|---|---|
| Manage subscription | Open Google Play subscription management (`https://play.google.com/store/account/subscriptions?sku={product_id}&package={applicationId}`) |
| Billing history | No contract endpoint. Interim: open Google Play order history (`https://play.google.com/store/account/orderhistory`). A-INV-16. |
| Close, drag down, Back | Dismiss |

Other entitlement sources are not drawn (A-COPY-15): Trip Pass (`source = trip_pass`, ends at `ends_at`, not renewing), creator complimentary Plus (`source = creator_grant`), support grant (`admin_grant`). Interim: same sheet with the status chip and a date line only where the drawn template fits; otherwise only the chip.

### Contract data

`GET /api/v1/entitlements` → `EntitlementsResponse {tier, plus_until, features {hidden_gems, terrain_3d, crowd_predictions}, entitlements[EntitlementOut {id, source, status, starts_at, ends_at, auto_renewing, plan_code}], offline_proof, offline_valid_until, as_of}`. Plan price from `GET /plans` (`PlansResponse.plans[]` by `code`).

---

## INV-PLUS-04 Purchase success dialog

State of the purchase flow inside `PlusPlansRoute` / `TripPassRoute` (no separate route). Reference: modal board, panel 3.

Layout: centred dialog about 270 dp wide, 16 dp corners, ivory, 20 dp padding, × at the top right. Centred 48 dp sage circle (#C9D3B5) with `Icons.Filled.Check` 28 dp green (#4E7A3E). Title, 14 dp below: "You're now Plus." (about 18 sp). Detail line, 8 dp below: "3-day pass · ₹300 paid" (about 13 sp). "Start exploring" primary pill, 16 dp below. "View receipt" underlined link, 12 dp below.

| String | Kind | Notes |
|---|---|---|
| "You're now Plus." | static | Typographic apostrophe |
| "3-day pass · ₹300 paid" | static template + values | "{n}-day pass · {total} paid" for Trip Pass. The Monthly variant is not drawn (A-COPY-15); interim: omit the detail line for subscriptions. |
| "Start exploring" | static | Closes the dialog and returns to the locked screen, which re-evaluates access |
| "View receipt" | static | No contract endpoint. Interim: Google Play order history (A-INV-16). |

Shown when `VerifyPurchaseResponse.result` is `granted` or `already_processed` and `entitlements.tier = plus`. In demo mode the dialog also carries the simulated-purchase label (DEMO_MODE.md).

## INV-PLUS-05 Payment unsuccessful dialog

State of the purchase flow. Reference: modal board, panel 4.

Layout: as INV-PLUS-04, with a 48 dp blush circle (#F3CFC6) holding `Icons.Outlined.WarningAmber` 28 dp in error red (#B23A2E). Title "Payment unsuccessful" (about 18 sp), body "We couldn't confirm your payment." (about 13 sp, two lines), "Try again" primary pill, "Close" underlined link.

| String | Kind |
|---|---|
| "Payment unsuccessful" | static |
| "We couldn't confirm your payment." | static (typographic apostrophe) |
| "Try again" | static: re-run verification if a purchase token exists, otherwise relaunch the Play flow |
| "Close" | static: dismiss |

Shown for Play errors other than user cancellation, `VerifyPurchaseResponse.result = not_entitled`, `403 purchase_account_mismatch`, `409 purchase_belongs_to_another_account`, `422 purchase_not_found`, `503 billing_provider_unavailable`. User cancellation returns silently to the plans dialog.

---

## States across the Plus flow

| State | Drawn | Handling |
|---|---|---|
| Plans loading | no | Sheet skeleton (plan cards) |
| Plans unavailable offline | no | `RovaStateView(OFFLINE)` in the sheet; no prices are shown from memory as current |
| Not purchasable (`billing_not_configured`) | no | Button disabled, reason copy missing (A-COPY-15) |
| Purchase pending (Play `PENDING`, or `result = pending`) | no | Copy missing (A-COPY-15). Do not unlock. Re-check on app start and via RTDN-driven entitlement refresh. |
| Cancelled by user | no | Silent return |
| Granted | yes | INV-PLUS-04 |
| Failed | yes | INV-PLUS-05 |
| Restore with nothing to restore | no | Copy missing (A-COPY-15) |
| Entitlement expired while using a Plus feature | no | The feature re-locks on the next entitlement check and opens the compact popup; offline use follows `offline_valid_until` |
| Session expired during purchase | no | Keep the purchase token, sign in, then verify (idempotent) |

## Colours

| Element | Theme role | Approx. hex (Beach) | Mountain |
|---|---|---|---|
| Dialog and sheet surface | `surface` | #FAF0E6 | `surfaceCard` #F7F8F3 |
| Primary pill, selected radio | `primary` | #A9493A (Deep terracotta #A9433E) | #25493F |
| Stepper track | `surfaceVariant` | #F1E3DA | #DEE5DB |
| Success circle / icon | `success` container / `success` | #C9D3B5 / #4E7A3E | same (semantic) |
| Failure circle / icon | `error` container / `error` | #F3CFC6 / #B23A2E | same (semantic) |
| Active chip | `success` container | #CFE0B8 / text #2F4A2A | same |
| Scrim | fixed | espresso 50% | same |

## Icons

`Close`, `Remove`, `Add`, `Check` (filled), `WarningAmber` (outlined), `Settings` (outlined), `ReceiptLong` (outlined), `KeyboardArrowRight` (auto-mirrored), `Groups`, `LocationOn`, `Terrain` (feature rows). Removed: `Bolt`, `Map`, `Download`, `AllInclusive`.

## Mountain notes

No Mountain reference. Dialog surfaces use `surfaceCard`, buttons and radios Mountain `primary`. Success, failure and status colours are semantic and unchanged. `RovaPlusLockup` keeps its geometry; only the tint changes (brand rules §6).

## Discrepancies

| Topic | Resolution |
|---|---|
| Full-screen Plus pages (both references) | Not built as pages; compact sheet composed from approved parts (A-INV-16) |
| "ROVA PLUS⁺" / "R O V A  P L U S" typed | `RovaPlusLockup` |
| Trip planning, organise trips, offline access as Plus benefits | Removed (B-21, KIRO_LOCAL exclusions and free scope) |
| Yearly plan and "Save 16%" | Removed (B-21) |
| "Unlimited Local Awareness" | Removed (A-LA-01) |
| Tagline starts with "Plan" | Deletion-only interim (A-COPY-15) |
| Billing history, View receipt | No contract endpoint; Play pages interim (A-INV-16) |
| Monthly success line, non-active statuses, pending, restore results | Copy missing (A-COPY-15) |
| International Trip Pass | Not shown unless the server returns it |
