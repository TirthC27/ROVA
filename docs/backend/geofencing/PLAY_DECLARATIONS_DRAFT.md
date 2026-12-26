# Google Play declarations and Data safety: DRAFT for review

> **Status: DRAFT. NOT SUBMITTED. NOT APPROVED.** No Google Play review or approval exists for background location in ROVA.
> The declaration, the prominent disclosure and the Data safety answers need founder and counsel approval (B-36, B-29, B-37,
> B-38) and a physical-device run that matches the demo video (B-35). Check the current Google Play Console policy pages at
> the time of submission. This draft does not quote Google policy text.

This draft describes the implementation at the Sprint 3 base commit, plus the offline withdrawal change required by
directive §2 (marked as such). Where the implementation and an answer differ, the implementation is right and the answer
changes.

## 1. What the feature does (implementation)

| Part | What happens | Source |
|---|---|---|
| Permissions | Fine location, then background location (`ACCESS_BACKGROUND_LOCATION`) requested separately, after the disclosure. Background is requested only when the server authorization is `granted` and the account has confirmed it is an adult (`age_18_or_over`) | ADR-A410, ADR-B033, `ANDROID.md` §1 |
| Device geofences | Native circular geofences from Google Play services (`GeofencingClient`): one region of 5,000 m around the phone, plus up to 80 venue polygon areas from cached map data. At most 81 registrations | `PresenceModels.kt`, `ANDROID.md` §2 |
| Wake-up checks | A geofence event starts one bounded location fix (age at most 60 s, accuracy at most 100 m for region purposes, at most 50 m for confirmation). The phone checks the fix against the venue outline on the phone | `ANDROID.md` §2–3 |
| Continuous tracking | None. No continuous GPS, no foreground service, no exact alarms, no periodic location updates, no push-triggered location checks | `ANDROID.md` §5 |
| Coarse region downloads | The phone asks for the map cell it is in: `GET /api/v1/geofences?cell=g1:{lat×10}:{lon×10}`, a 0.1-degree grid cell (about 11 km square) computed on the phone. The request carries no position. A cooldown of 15 minutes and a daily cap of 100 requests apply | `PRESENCE_HEARTBEAT.md`, `ANDROID.md` §2, `discovery/router.py` |
| Venue presence contribution | When the phone confirms presence in a mapped, eligible venue, it sends one message: venue ID, time (floored to 5 minutes by the server), accuracy band (`high` or `medium`), and a keyed event ID. The account is identified by its keyed hash on the server. No coordinates, no altitude, no speed, no device identifier | `PRESENCE_HEARTBEAT.md` §3, `PRIVACY.md` §1 |
| Heartbeat | One message about every 30 minutes while the phone stays in the venue. Best effort: Doze and battery rules can delay or skip it. The server record expires 45 minutes after the last confirmation | `PRESENCE_HEARTBEAT.md` §1, §8 |
| Exit | Nothing is sent when the phone leaves a venue | `PRIVACY.md` §1 |
| Associated boundaries | Off for automatic contributions (`ROVA_PRESENCE_ASSOCIATED_ENABLED=false`) | ADR-B033 |
| Point-only venues | No contribution. They stay discoverable | ADR-B033 |
| Public display | Off by default (`ROVA_PRESENCE_PUBLIC_ENABLED=false`). Counts below 10 contributors show "insufficient data" | `PRESENCE_HEARTBEAT.md` §6 |
| Withdrawal, online | In the app: monitoring stops, the account's presence row and event hashes are deleted in the same server transaction | `PRIVACY.md` §4 |
| Withdrawal, offline (directive §2, required change) | Monitoring and submissions stop on the phone at once. The withdrawal stays pending on the phone and is sent when the network returns. The server deletes the rows when it processes the request. The app must not say the server data is deleted while the request is pending | `ANDROID.md` §1, `PRIVACY.md` §4 |
| OS revocation | Monitoring stops at the next start, resume or job. The server is not told. Its record expires within 45 minutes | `PRIVACY.md` §4 |
| Not used | Presence never feeds BestTime-backed values | `PRIVACY.md` §3 |

Location is optional. The app works without location, because the user can choose a place manually (the API supports this).

## 2. Background location declaration (draft text for the Play Console form)

**Feature.** ROVA shows people which places are nearby and lets them confirm a visit to a mapped place, such as a beach,
park or market, so that anonymous venue presence can contribute to crowd estimates.

**Why background access is needed.** A visit can begin while the app is closed. The phone needs to notice that it has
entered a mapped place without the user opening the app. Foreground-only access cannot detect entry into a place while the
app is not on screen.

**How it works.** The phone uses system geofences and one bounded location check per trigger. There is no continuous
tracking. Only a venue ID, a rounded time, an accuracy band and an event identifier leave the phone for a visit. Coordinates never
leave the phone for this feature.

**User control.** Background access is requested only after an in-app disclosure, only for users who have confirmed they are
adults, and only with the location permission granted. The user can withdraw in the app at any time, or revoke the permission
in system settings.

**Core functionality.** Background access supports presence contributions. Nearby discovery works with foreground access
alone. The owner must decide whether to describe presence as core or optional before submission (B-38).

**Video demonstration (script, not recorded).** Record a real phone, not an emulator. The video shows: (1) the in-app
disclosure before the system prompt; (2) the system permission prompts; (3) entering a mapped venue with the app in the
background; (4) the settings page with the withdrawal control; (5) withdrawal and its effect. No map view showing the user's
real route. Record only after the S07 and S11 device runs pass (`PHYSICAL_DEVICE_CHECKLIST.md`), so the video matches the
behaviour.

## 3. Prominent disclosure (in-app, draft)

The in-app disclosure must appear before the system background-location prompt. It must not be only in the privacy policy.
The wording is the Sprint 3 visit-based draft in `docs/LOCATION_DISCLOSURE_DRAFT.md`, not approved, and it covers:

* background venue visits and that the check happens on the phone;
* the rounded time and accuracy band sent for each confirmation, and that the exact position is not sent;
* the approximate area requests (about 11 km square);
* how to withdraw, and that an offline withdrawal is pending on the server until the phone reconnects;
* the 45-minute expiry of a visit, and that no message is sent when the user leaves;
* the 13+ general range and the adult-only background contribution, with the self-declaration described as the user's own statement.

Buttons: accept or decline. Declining keeps every other feature. Any change to the text needs a new disclosure version
(`ROVA_LOCATION_DISCLOSURE_VERSION`), and existing grants move to `reauthorization_required`.

## 4. Data safety (draft answers)

These answers are for the founder and counsel to confirm. They describe the design above and assume the server stores what
`PRIVACY.md` §1 lists.

| Data type | Collected | Shared with third parties | Purpose | Required or optional | Notes |
|---|---|---|---|---|---|
| Approximate location | Yes | No | App functionality | Optional | Region-area requests (about 11 km square) and the venue of each visit confirmation. Confirm the classification of a venue visit as approximate location |
| Precise location | No (processed on the phone only) | No | App functionality | Optional | Fixes stay on the phone. Confirm this against the final classification. If any precise value leaves the phone, the answer changes to Yes |
| User IDs | Yes | No | App functionality | Required for an account | The account's keyed hash in presence records, and the account itself |
| Device or other identifiers | No (presence sends none) | No | — | — | Confirm for every SDK in the build |
| Other data types | None declared for presence | — | — | — | Confirm that no analytics or crash event carries venue IDs or times |

Other Data safety answers:

* **Encryption in transit.** Yes, if the production API is served over HTTPS. Not confirmed until the host is chosen (B-07).
* **Deletion.** Yes. In-app withdrawal and account deletion remove the presence data. A withdrawal made offline is removed
  when the phone reconnects and the server processes it. State this as a pending case, not as an immediate deletion.
* **Data retention.** A visit record lasts until its 45-minute expiry. Event hashes last 48 hours. Both are purged by the
  hourly job (`PRIVACY.md` §5).
* **Sold to third parties.** No.

## 5. Target audience and content

* The intended general range is 13 and over (ADR-B033). Do not select a child-directed audience.
* Counsel confirms the age handling for 13 to 17 year olds under India's DPDP Act before the audience is declared (B-37).
* The declaration must not say that the age check is verified. The adult check is a self-declaration.

## 6. Open items before submission

| Item | Owner | Status |
|---|---|---|
| Founder approval of background contribution and of associated boundaries staying off | Founder | Open (B-38) |
| Disclosure wording, version identifier and counsel review (DPDP and GDPR) | Founder, counsel | Open (B-29) |
| Adult threshold, wording of the self-declaration, 13 to 17 handling | Founder, counsel | Open (B-37) |
| Device runs S07 and S11 pass, and the video matches them | Owner, Kiro Local | Not performed (B-35) |
| Production HTTPS and the host (for the encryption answer) | Founder | Open (B-07) |
| Play Console form submission and any Google review | Founder | Not submitted. No review or approval exists |

Nothing in this draft is a Google Play approval, a legal opinion or a physical-device result.
