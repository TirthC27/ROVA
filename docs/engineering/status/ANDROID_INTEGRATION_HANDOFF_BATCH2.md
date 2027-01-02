# Android integration handoff: backend batch 2

> Superseded as the working document by `ANDROID_INTEGRATION_HANDOFF_0_16_0.md` (contract 0.16.0, covering 0.14.0
> through 0.16.0). The flows below are still correct.

Final branch `backend/account-lifecycle-batch2` (code verified at `c00e48b`; draft PR against
`integration/backend-0.14.0`). Contract **0.15.0**, `contracts/openapi.sha256` =
`43860176a2752dec9adc40bea80171c770dc3cbb0891d091424620eb996beb4b`. Android main pins 0.11.0. Nothing here has been
run against an Android build or a device. Batch 1's handoff still applies (`consent_generation`, authenticated image
requests).

Fixtures (synthetic; tokens and e-mails are placeholders): `backend/tests/fixtures/android_contract_0_15_0/`.
Files 01-11 equal the 0.14.0 set except the referral statistics.

## Breaking changes from 0.14.0

1. Creating an account without `registration` fails (422 `registration_required`). The shipped sign-in cannot
   create new accounts until it sends it.
2. `POST /me/delete` deactivates and schedules deletion; data is removed only after 30 days. `deleted: true` and
   `subscription_notice` are still sent.
3. Creator handles: links from the other platform, X names with "." or over 15 characters, and Instagram names with a
   leading, trailing or doubled period are now 422.

Additive but required in responses: `DeleteAccountResult.status/requested_at/recovery_deadline`,
`ReferralStats.referral_link`.

## Changed endpoints

| Endpoint | Change |
|---|---|
| `GET /auth/policies` (new, public) | Terms and Privacy `{version,url,effective_date}`, `notice`, `minimum_age`, `age_reference_time_zone` |
| `POST /auth/google` | `registration` request field; `registration_required`, `referral` response fields |
| `GET` / `POST /auth/registration` (new) | Status / completion for accounts older than the age check |
| `PATCH /me` | `onboarding_completed: true` is 403 `eligibility_required` until registration is complete |
| `POST /me/delete` | Recovery period (below) |
| `POST /auth/account/restore` (new) | `{id_token, confirm:"RESTORE", device_label?}` -> sign-in response + `restored` |
| `PATCH /creators/applications/{id}` (new) | Add, replace or remove handles of a pending application |
| `POST /creators/referrals` | Optional `source`: `manual` (default) or `install` |
| `GET /creators/referrals` | `referral_link` |

## Registration, date of birth, Terms and Privacy

1. Call `GET /auth/policies`. Show `notice` ("By creating an account, you agree to ROVA's Terms & Conditions and
   acknowledge our Privacy Policy.") with both links next to the create-account action. No checkbox, no separate
   Privacy screen. 503 `registration_policy_not_configured` means accounts cannot be created.
2. Call `POST /auth/google` as today. On 422 `registration_required`, collect the date of birth and resend the
   **same** ID token with `registration {date_of_birth: "YYYY-MM-DD", terms_version, privacy_version, referral?}`,
   using the versions actually shown.
3. The server decides: completed years on today's date in Asia/Kolkata; the 18th birthday is eligible; 29 February
   birthdays complete a year on 1 March in other years. Send no age or adult flag. Do not store the date.
4. `terms_version_outdated` / `privacy_version_outdated`: reload policies and show them again.
5. `age_requirement_not_met`: show the refusal and keep no date or account state. Nothing was created.
6. If `registration_required` is true after sign-in or restore, show the same step and `POST /auth/registration`.
   Other features are not blocked by the server for these older accounts.
7. No re-acceptance at later sign-ins. Registration grants no consent or location permission; those flows are
   unchanged. The backend still has no versioned text behind the `pending-b13` consent version (FINDING-503).

## Account deletion and recovery

- `POST /me/delete {"confirm":"DELETE"}` returns `status`, `requested_at`, `recovery_deadline` (30 days). All
  sessions and push tokens end at once. Clear local account data; show the deadline and the subscription notice; do
  not say the data is already erased.
- Signing in during the period answers 403 `account_pending_deletion` (no deadline in the body). Offer an explicit
  "Restore account" action and call `/auth/account/restore`; the ID token from the refused sign-in is still usable.
  Never restore automatically.
- After restore: store the new tokens and re-register the push token. Location authorization is `revoked`; run the
  disclosure flow only if the user chooses. Content returns with its previous visibility.
- 403 `account_recovery_expired`: the period ended; deletion is final. 404 `account_not_found`: already deleted.
- After permanent deletion a sign-in is a new registration.

## Creator handles (FINDING-7003)

The defect is in Android: `CreatorApplicationForm.errors()` reports `SOCIAL_REQUIRED` when either field is empty
(`ig.isEmpty() || xh.isEmpty()`); it must be `&&`, and each field must be format-checked only when non-blank. Send
null, omit or "" for an unused handle. Missing both: 422 `validation_failed`, `field_errors[].field = "request"`.
Malformed: the field name. PATCH (optional to adopt) also returns 404, 409 `application_not_pending`.

## Referrals

- Manual entry is optional and is the fallback. Registration always succeeds; show `referral.status` separately:
  `attributed`, `invalid_code`, `self_referral`, `conflict`, `not_eligible`, `already_attributed`, `unavailable`
  (null when no code was sent).
- Send `referral {manual_code?, install_code?, selected?}`. Two different well-formed codes without `selected` give
  `conflict` and attribute nothing: ask the user, then `POST /creators/referrals {code, source}`.
- For a lost registration response or an existing account use `POST /creators/referrals` (14-day window, before any
  purchase, 5 a day). Treat 409 `referral_already_applied` as done.
- **App Link (not built):** `autoVerify` intent filter for `https://its-rova.app/r/{code}`, package `com.rova.app`.
- **Play Install Referrer (not built):** the landing page puts `referral_code=<CODE>` in the Play `referrer`
  parameter. Read it once at first start, ignore organic values, keep the pending code across process death until a
  referral status arrives, and send it as `install_code`.
- Creators share `ReferralStats.referral_link`.

## Sign-out and the manual discovery area (FINDING-500)

Call `POST /auth/logout` (refresh first if the access token expired), drop the tokens and send no `Authorization`
header afterwards: optional-auth routes answer 401 `session_revoked` to a stale token. Keep `lastManualArea` and
device appearance preferences (a chosen place is not location history; keep it device-level, not per account). Clear
all account data and the image/HTTP cache so the previous user's private photos cannot be shown. The "use current
location" action that clears the area is still missing (FINDING-500 open).

## Error codes

| HTTP | code |
|---|---|
| 422 | `registration_required`, `date_of_birth_required`, `date_of_birth_invalid`, `date_of_birth_in_future`, `terms_version_required`, `terms_version_outdated`, `privacy_version_required`, `privacy_version_outdated` (a non-string date is `validation_failed`) |
| 403 | `age_requirement_not_met`, `eligibility_required`, `account_pending_deletion` (401 on refresh), `account_recovery_expired` |
| 404 | `account_not_found`, `invalid_referral_code` |
| 409 | `referral_already_applied`, `application_not_pending` |
| 422 | `self_referral`, `creators_cannot_be_referred`, `referral_window_closed`, `already_subscribed` |
| 503 | `registration_policy_not_configured` |

## DTO changes

New: `RegistrationDto`, `ReferralCodesDto`, `ReferralOutcomeDto`, `SignUpPoliciesDto`, `RegistrationStatusDto`,
restore request/response. Extend: sign-in request (`registration`) and response (`registration_required`,
`referral`), `DeleteAccountResultDto` (three fields), referral apply (`source`), referral stats (`referral_link`).

## Acceptance tests

1. New adult registers; links open; versions sent are those shown.
2. Underage is refused; no session; no data kept. Exact 18th birthday succeeds, one day short fails.
3. Outdated Terms version reloads policies. Existing user sees no prompt.
4. Delete, sign in, see the restore offer, restore; location shows revoked. After expiry, final message.
5. Creator form: Instagram only and X only submit; neither is blocked; server field errors show correctly.
6. Referral: manual, App Link, install referrer, conflict choice, invalid code still registers.
7. Sign out keeps the manual area and shows none of the previous user's data.
8. Re-pin 0.15.0 and run the contract conformance test. Expect `everyRequestSchemaRoundTripsThroughItsDto` to fail
   until `SchemaSamples.kt` handles the root-level `anyOf` on `ApplicationCreate` (the at-least-one-handle rule): it
   currently sends the string `"any"` instead of an object. Each `anyOf` variant only requires one handle field (as a string) of the
   same object, so the sample should be that object with `instagram_handle` set. The other expected failures are the 0.15.0 DTO fields and Retrofit methods listed above.
