# Android integration handoff: backend batch 1

> Superseded as the working document by `ANDROID_INTEGRATION_HANDOFF_0_16_0.md` (contract 0.16.0, covering 0.14.0
> through 0.16.0). The flows below are still correct.

Contract **0.14.0**, `contracts/openapi.sha256` =
`a7aabd87540275596d8b60636cb31f600ff5d1ebe98bcba6134e1b30fa43cb8b`. This batch does not change the contract.
Android main pins 0.11.0. All findings below stay open until the Android tests pass.

## Required changes

1. **Consent generation (FINDING-7004).** Android main (63bcb0e) has no `consent_generation` on
   `PresenceEventInDto`, `PresenceEventResultDto` or `LocationAuthorizationDto`. After an account's first
   withdrawal the server answers `stale` to every event from it. Commit c1483b4 (on the backend stack, not on
   main) adds the field and must survive the merge into Android main.
2. **Authenticated image requests (FINDING-1501).** `RovaApplication.newImageLoader` uses `@BaseOkHttpClient`,
   which sends no bearer token. Owners' private-footprint photos will not display until ROVA `/api/v1/media/`
   requests carry it. Send it to the API origin only, never to third-party image hosts. Needed before release.
3. **Quiet Nearby photo (FINDING-7005).** Add `QuietAlternativeDto.primary_photo: PhotoDto?`, prefer it over
   `primary_photo_url` (still sent) and show the attribution.
4. **Re-pin to 0.14.0** with the checksum above and run the Android contract conformance test (not yet run).
5. **Historical places (FINDING-1001).** A saved wishlist entry or footprint for an inactive destination now has a
   summary with `primary_photo` and `crowd` null, `is_hidden_gem` false and `boundary_type` `none`. Its detail
   page returns 404. A null wishlist `destination` still means a tombstone. Confirm the UI handles this.

## Presence events

`POST /api/v1/crowds/presence`. Fields: `venue_id`, `event_id` (UUID, reused on retry), `boundary_version`,
`event_type`, `observation_window` (UTC, floored to 300 s), `accuracy_band`, `consent_generation`. Unknown fields
are rejected. `consent_generation` is the value held **when the observation was made**: store it with the queued
event and never rewrite it. Read it from `GET`/`PUT /me/location-authorization` or any presence response.

Valid payload for an account at generation 2:

```json
{"venue_id": "00000000-0000-4000-8000-000000000007", "event_id": "00000000-0000-4000-8000-000000000008",
 "boundary_version": "0b6e849859845025", "event_type": "confirmed_presence",
 "observation_window": "2027-01-01T00:40:00+00:00", "accuracy_band": "high", "consent_generation": 2}
```

Stale payload (queued before the withdrawal): the same shape with `"consent_generation": 1`, or without the field.

| Case | Response |
|---|---|
| Current generation | 200 `status`: `accepted`, `duplicate`, `too_soon` or `superseded` |
| Old, missing (after a withdrawal) or never-issued generation | 200 `stale`, `expires_at: null`, current `consent_generation` |
| Older than the queue expiry plus one bucket (defaults 1800 s + 300 s) | 200 `stale` |
| Location withdrawn, never granted, or disclosure outdated | 403 `location_authorization_required` |
| No 18+ declaration | 403 `age_confirmation_required` |

Every 200 status and both 403s are final: do not retry the event. Errors are
`{code, message, request_id, field_errors}`.

## Client state transitions

1. Grant: adopt `consent_generation` from the response before queueing the first event.
2. Withdraw: stop monitoring and clear the queue. Deliver a pending offline withdrawal before any new grant.
3. Re-grant: adopt the new value. Do not reuse the earlier one.
4. Any response with a different `consent_generation`: adopt it and drop queued events stamped otherwise.
5. Sign-out, account switch or account deletion: clear the queue. The payload has no account id.
6. 403: clear the queue and stop until a new authorization.

## Acceptance tests

- Grant, send: `accepted`.
- Queue offline, withdraw, re-grant, upload: old events are not sent, or come back `stale` and are dropped.
- The first observation after re-grant carries the new generation and is `accepted`.
- Withdrawal on another device: the first `stale` response makes the client adopt the new value.
- An offline withdrawal followed by a grant delivers the withdrawal first.
- Account switch with a non-empty queue sends nothing from the previous account.
- App restart keeps each queued event's original generation.
- Decode fixtures 01-03 and show the photo credit.
- Store the ETag from 04 and 06, send `If-None-Match`, reuse the cached body on the 304 (05, 06b).
- A signed-in user sees their own private-footprint photo; signed out, its URL returns 404.

## Fixtures

`backend/tests/fixtures/android_contract_0_14_0/` holds synthetic responses from real backend serialization.
Ids, timestamps, cursors and derived ETags are replaced, so timestamps are not consistent across fields.
`manifest.json` lists them:

- `01_quiet_nearby_with_primary_photo`, `02_quiet_nearby_without_photo`, `03_quiet_nearby_empty`
- `04_destination_detail`, `05_destination_detail_304`, `06_destination_boundary`, `06b_destination_boundary_304`
- `07_presence_accepted`, `08_presence_stale_generation`, `08b_presence_stale_missing_generation`
- `09a_location_grant`, `09b_location_withdrawal`, `09c_location_regrant`, `09d_location_status`
- `10a_wishlist_page1/2`, `10b_footprints_page1/2`, `10c_notifications_page1/2`, `10d_referrals_page1/2`
- `11a_error_unauthorized`, `11b_error_not_found`, `11c_error_presence_not_authorized`, `11d_error_validation`,
  `11e_error_invalid_cursor`

All 27 decode with the DTOs of 63bcb0e and 68cbe70 in a plain JVM run. That is not a device test.

## Media serving and deployment notes

- Anyone but the owner gets a user photo only while it is approved, a public post shows it, and the author grants
  `community_sharing`. Otherwise 404. Revoking sharing hides photos without deleting them.
- User media is now `Cache-Control: private, no-store`. Responses served earlier carried `public, max-age=86400`,
  so cached copies can persist for up to 24 hours. Purge any CDN in front of `/api/v1/media/` at deployment.
  Downloaded copies cannot be recalled.
- Rolling the database back below migration 0014 discards consent generations. After re-upgrading, a re-granted
  account could accept a pre-withdrawal event that is still inside the queue expiry.
