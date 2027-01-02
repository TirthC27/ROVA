# Android integration handoff: contract 0.14.0 through 0.16.0

One handoff for everything the backend changed since 0.14.0, so the Android migration is done once. It replaces
`ANDROID_INTEGRATION_HANDOFF_BATCH1.md` (0.14.0) and `ANDROID_INTEGRATION_HANDOFF_BATCH2.md` (0.15.0) as the
document to work from; their detailed flows are still correct and are referenced below rather than repeated.

- Branch `integration/backend-0.16.0`: PR #24 (account lifecycle, with the three Batch 2 follow-up fixes) plus a
  merge of PR #23 (regional destinations) @ `44aecad`. Not merged to main, not deployed.
- Contract **0.16.0**, `contracts/openapi.sha256` =
  `5032e8a63f343aedacb26667f4406138a7e8a881210c86d29edafb2c3d51252c`. Android main pins 0.11.0.
- Fixtures (synthetic; tokens and e-mails are placeholders): `backend/tests/fixtures/android_contract_0_16_0/`.
  They differ from the frozen 0.15.0 set only in `manifest`, 01-02 (Quiet Nearby reason text), 10a-10b
  (`destination_available`) and the new 16a-16c.
- Nothing here has been run against an Android build or a device.

## Breaking changes from 0.14.0

Schema (in the OpenAPI):

1. **Account creation needs `registration`** (0.15.0). `POST /auth/google` for a new account without it is 422
   `registration_required`. The shipped sign-in cannot create accounts until it sends it.
2. **`POST /me/delete` starts a 30-day recovery period** (0.15.0) instead of deleting at once. Sign-in during the
   period is 403 `account_pending_deletion`; restore is `POST /auth/account/restore`.
3. **Creator handles are validated per platform** (0.15.0): links from the other platform, X names with "." or over
   15 characters, Instagram names with a leading, trailing or doubled period are 422.
4. **New required response fields.** Additive, but a decoder that rejects unknown keys or requires every declared
   field in its DTO will fail: `DeleteAccountResult.status/requested_at/recovery_deadline`,
   `ReferralStats.referral_link` (0.15.0), and `WishlistEntry.destination_available`,
   `Footprint.destination_available` (0.16.0).

Behaviour (no schema change; a client that relied on the old behaviour sees different results):

5. **Unavailable saved places and footprints** (0.16.0). See "Historical destinations" below. A saved place whose
   destination was withdrawn from publication now comes back as a historical summary; PR #23 alone returned
   `destination: null` for it. `destination: null` again means only a tombstone.
6. **Merged destinations** (0.16.0). When a reviewer has confirmed that a destination the import merged is a
   duplicate and named the surviving destination, the user's saved place and footprints move to the survivor on the
   next import run. A merge the import found by itself (same name close by) moves nothing: the old destination stays
   saved and in the history as unavailable, like any deactivated one. A `since` sync shows the old id as a tombstone (`saved: false`) and the survivor
   as a saved entry. Crowd alerts for the merged id are not sent; Local Awareness posts drop their link to it
   (`destination_id: null`).
7. **Imported opening hours are `unknown`** (PR #23, migration rd04). Hours from OpenStreetMap that nobody reviewed
   are served as `opening_hours.status: "unknown"`, `open_now: null`. Reviewed editorial hours stay `verified`.
8. **Quiet Nearby "nearby" reason text** (PR #23): "1.1 km from <origin name> in a straight line", or "1.1 km away
   in a straight line" without an origin, instead of "1.1 km away". Show the text as sent; do not parse it. `verified_quieter` now needs a
   current authorized-source reading on both places; contributor, BestTime and demo levels give at most
   `verified_low`.
9. **Private and non-visitor places are never suggested** (PR #23). A place reviewed as `private_residence` or
   `not_visitor` is left out of lists, search, maps, feeds and Quiet Nearby. Its detail page by id still works.
10. **Footprint verification uses the destination boundary** (PR #23, FINDING-1007). A fix inside the old radius
    but outside the destination's polygon is not `location_verified`, so `share_with_community: true` answers 422
    `location_not_verified` more often near polygon edges.
11. **Presence `superseded`** (PR #23) is decided by `observation_window`, not arrival order: an event for another
    venue with the same or an earlier window than the account's current record is `superseded`.
12. **Publication filter** (PR #23, `ROVA_PUBLICATION_FILTER_ENABLED`, off by default and needs owner approval
    before production). When on: an unpublished destination is 404 on detail, boundary, wishlist save, footprint,
    crowd alert and Local Awareness creation, is left out of every list, and detail, boundary and geofence cells are
    sent with `Cache-Control: no-cache` (revalidate with the ETag). Handle the 404 as "no longer available".

Nothing was removed from the contract and no type was narrowed between 0.14.0 and 0.16.0.

## Still required from 0.14.0 (Batch 1)

Unchanged; details in `ANDROID_INTEGRATION_HANDOFF_BATCH1.md`:

- `consent_generation` on presence events and location authorization (FINDING-7004): store the value held when the
  observation was made and never rewrite it; adopt a new value from any response and drop events stamped otherwise.
- Bearer token on ROVA `/api/v1/media/` image requests, API origin only (FINDING-1501). User media is
  `private, no-store`; others see a photo only while a public post shows it.
- `QuietAlternative.primary_photo` with attribution, preferred over `primary_photo_url` (FINDING-7005).
- Destination detail and boundary: keep the weak `ETag`, send `If-None-Match`, reuse the cached body on 304. JSON
  of 1 KB or more is gzip-encoded when accepted. Lists use opaque `cursor` / `next_cursor`.
- Crowd data keeps `status` (`observed | estimated | predicted | unavailable`), `basis`, `confidence`, `source` and
  `as_of`; unavailable never means quiet.

## Required from 0.15.0 (Batch 2)

Unchanged; flows, error codes and DTO list in `ANDROID_INTEGRATION_HANDOFF_BATCH2.md`:

- Registration step (date of birth, Terms and Privacy versions from `GET /auth/policies`), `POST /auth/registration`
  for older accounts.
- Deletion with recovery: deadline display, explicit "Restore account", `account_recovery_expired`,
  `account_not_found`.
- Creator form: either handle is enough (`&&`, not `||`, in `CreatorApplicationForm.errors()`, FINDING-7003).
- Referrals: `registration.referral {manual_code?, install_code?, selected?}`, `referral.status`, `POST
  /creators/referrals {code, source}`, App Link `https://its-rova.app/r/{code}` and Play Install Referrer (not built).
- Sign-out keeps the manual area; clears account data and the image/HTTP cache (FINDING-500 still open).

## New in 0.16.0: historical destinations

`GET /wishlist` and `GET /footprints` (and the footprint returned by create and update) carry
`destination_available`:

| State of the destination | `destination` | `destination_available` | Detail page |
|---|---|---|---|
| Served (active, published when the filter is on) | full summary | `true` | 200 |
| Withdrawn from publication, or deactivated with no replacement | historical summary: `id`, `name`, `category`, `location`, `place`, `country_code`; `primary_photo` and `crowd` null, `is_hidden_gem` false, `boundary_type` `none` | `false` | 404 |
| Tombstone (`saved: false`, only in `since` syncs) | null | `false` | - |

- Show an unavailable entry as "currently unavailable": no photo, no crowd, no navigation to the detail page, no
  Quiet Nearby or alerts from it. Keep the user's data. Do not show cached crowd data for it.
- Let the user remove it: `DELETE /wishlist/{destination_id}` returns 204 whatever the destination's state. A
  footprint of it can still be edited and deleted.
- The server never moves a user's entries because of name or distance alone. Entries move only when a reviewer
  named the survivor of a merge (breaking change 6); otherwise they stay on the unavailable destination.
- Fixtures: `16a_wishlist_unavailable_destination`, `16b_footprints_unavailable_destination`,
  `16c_wishlist_remove_unavailable_destination`.

## Acceptance tests

1. Re-pin to 0.16.0 with the checksum above and run the contract conformance test. Expected failures until the DTOs
   are updated: the 0.15.0 fields and Retrofit methods, `destination_available`, and
   `everyRequestSchemaRoundTripsThroughItsDto` on the root `anyOf` of `ApplicationCreate` (see the Batch 2 handoff,
   acceptance test 8).
2. Decode every file in `android_contract_0_16_0/` with the app's JSON settings.
3. Batch 1 acceptance tests (consent generation, media, ETag) and Batch 2 acceptance tests 1-7 pass.
4. A saved place whose destination is deactivated shows as unavailable, opens no detail page, and can be removed;
   the footprint stays in the history.
5. After a `since` sync that contains a merge, the list shows the survivor once and not the old id.
6. Opening hours `unknown` and `open_now: null` show as unknown, never as closed.
