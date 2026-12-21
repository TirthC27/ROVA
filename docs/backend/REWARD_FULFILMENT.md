# Rewards operations

Apply Alembic through 0007 before deploying the new app. Database 0004 had two conflicting definitions. Revision 0005 reconciles databases that applied either the location or sticker version. Back up and inspect user consent and contribution fields before production migration. A legacy location-contribution consent cannot authorize the broader location purpose.

## Catalogue and billing

The existing creators wallet still exposes the ledger. GET /api/v1/creators/rewards/catalogue returns four configurable rows in price order with the caller's spendable balance, reserved amount and history. The catalogue is private to the signed-in account. POST /api/v1/creators/rewards/orders takes a UUID Idempotency-Key. Preserve the key and request across transport retries. A changed price or terms requires a fresh review. A server lock on the user serializes purchases and correction reversals. The catalogue row lock serializes stock changes. The negative adjustment with source reward reserves the points. Final success leaves that debit in place. Failed or cancelled orders produce exactly one ledger reversal.

Use the reward_catalogue table for authorized operational changes. The four code values are fixed. Set price, conditions, enabled, stock, and optional per_user limit there. With append policy, a Plus order creates an unpaid grant starting at the end of the contiguous Plus period. A month ends on the corresponding calendar day or month end. An indefinite benefit blocks redemption. The inactive_only policy excludes existing beneficiaries. The paid purchase is never overwritten. No external store renewal schedule is changed.

## Manual fulfilment

Only Plus is enabled initially. Configure actual capacity before enabling bag, book or hotel. A hotel offer needs property, date (ISO calendar date), occupancy and max_inr in hotel_offer. Publish a confirmed allocation and clear cancellation terms. Do not replace a limited allocation while orders for that allocation are open. A request alone is never a reservation with a hotel.

Authorized operators can list open order IDs and codes from reward_orders. Use GET /api/v1/internal/admin/rewards/orders/{order_id}/production to obtain a single active order's delivery address, approved JPEG pages or hotel terms. Access is logged. The app sends personal photos only on Confirm and upload. Each page stores 1–4 photos in user order in the app. The server limits the book to 25 pages, 100 photos and 16 MB of base64 content. This is a manual production handoff. The production system still needs a secure print process, encrypted storage and backups, an approved retention policy, a request size limit at ingress, carrier integration and a hotel operator. Keep these rewards disabled until those controls exist.

PATCH /api/v1/internal/admin/rewards/orders/{order_id} advances requested → pending_confirmation → confirmed → processing → fulfilled. A verified cancellation or permanent failure may set cancelled or failed from any open step. Terminal transitions clear private production fields. Operators must verify the outcome before marking it fulfilled. The app displays server history with no fabricated shipping or booking references.
