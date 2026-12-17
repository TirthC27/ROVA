# Trip Pass and Google Play multi-quantity: verification

Owner decision: keep a customisable Trip Pass duration at INR 100 per day, minimum 3 days, with no product-defined
maximum. Do not replace it with fixed-duration packages.

## What Google Play supports

Source: [Integrate the Google Play Billing Library: Handle multi-quantity purchases](https://developer.android.com/google/play/billing/integrate#multi-quantity),
fetched 2026-12-17. Content was rephrased for compliance with licensing restrictions.

| Question | Finding |
|---|---|
| Can one one-time product be bought in quantity? | Yes, with Billing Library 4.0 or later and multi-quantity enabled on the product in Play Console |
| Maximum per transaction | **10 units** |
| Who chooses the quantity? | The **customer, in the Play purchase cart**. The documentation describes no API for the app to preset the quantity |
| Product type | Intended for **consumable** one-time products (buy, consume, buy again) |
| How the server learns the quantity | `Purchase.getQuantity()` on device; `purchases.products.quantity` from the Developer API. ROVA uses the server value only |
| Minimum quantity | No minimum setting is documented. Play cannot enforce "at least 3" |

## Consequences for ROVA

1. **Customisable duration works** for 3-10 days in one transaction: 1 unit = 1 day, quantity = days.
2. **More than 10 days** needs several purchases. The backend already stacks Trip Passes back-to-back
   (`apply_trip_pass`), so 14 days = 10 + 4, with no gap or overlap. This keeps "no product-defined maximum"
   without fixed packages, at the cost of a second checkout.
3. **The in-app day stepper cannot preset Play's quantity.** The approved popup shows a stepper and a total
   (e.g. "3 days · ₹300"). With multi-quantity, the user picks the quantity again in Play's cart, and the server
   grants exactly what Play reports. Android must show the granted days from the `/billing/verify` response, not
   the stepper value.
4. **Below 3 days**: Play may accept a quantity of 1 or 2. The backend marks such purchases `invalid` and grants
   nothing (`422 trip_pass_duration_invalid`), so a refund would be needed. To avoid this, Android should
   explain the 3-day minimum before checkout. An owner-approved alternative would allow purchases below 3 days
   to top up an existing pass. That is not implemented.
5. Pricing: Play charges `quantity × INR 100`, which matches the catalogue. INTL Trip Pass pricing is not approved,
   so the product stays India-only.

## Status

| Item | Status |
|---|---|
| Backend multi-quantity handling, minimum check, stacking, consumption | IMPLEMENTED and tested (test-only Play client and demo provider) |
| Real Play verification of quantity | BLOCKED: needs Play Console product and license testers (B-02) |
| UX for quantity re-selection in the Play cart | Owner + Kiro Local decision (B-16) |
