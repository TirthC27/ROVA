# Location disclosure: DRAFT for owner approval

> **Status: DRAFT, NOT APPROVED.** The demo uses version `DEMO-LOCATION-DISCLOSURE-v1`. In live,
> `ROVA_LOCATION_DISCLOSURE_VERSION` stays empty until the owner (with legal review) approves a text. While it
> is empty, no location authorization can be granted and no crowd observations are accepted.

This text belongs on the approved permission screen (`ROVA_UI/Setup Screen/ROVA beach permissions onboarding
screen.png`, "Location · Nearby places and navigation" plus "With your consent, location data helps estimate
crowds"). It is shown **before** the Android system permission dialog. It is the single location interaction;
there is no separate crowd-contribution screen or toggle.

## Draft text (version id to be chosen at approval, e.g. `2027-01-location-v1`)

**Location**
ROVA uses your location to show nearby places and navigation. When you search for nearby places, ROVA sends your
position with that search so it can return places near you. Crowd estimates come from venue visits that your phone
confirms, as described below. Those visit records send no coordinates. Crowd levels are published only when enough
people contribute.

You can turn location off at any time in Android settings. ROVA then stops using your location on your phone at once.
A visit record already on ROVA's server expires within 45 minutes. To remove it sooner, withdraw consent in ROVA.
You can also use ROVA without location by choosing a place manually.

## Rules the app and server enforce

* The text names both purposes (nearby discovery and crowd intelligence). Any material change to it needs a new
  version id. Existing grants then become `reauthorization_required` and the screen must be shown again.
* The app reports the result with `PUT /api/v1/me/location-authorization {granted, disclosure_version}` after the
  screen. A later permission change in Android settings is not reported to the server: the app stops monitoring on the
  phone, and a visit record expires within 45 minutes. Withdrawing consent in ROVA is reported to the server.
* Foreground use only. Background location collection is not part of this flow; it would need a separate
  Google Play prominent disclosure and an owner decision.

## Sprint 3 visit-based draft (NOT APPROVED, for owner and legal review)

This draft covers background venue detection, which Sprint 3 specifies (contract 0.9.0 §7, §10, §19). It replaces the
foreground-only wording above only after the owner approves it, gives it a new version id, and the Play background
location declaration is made (ADR-A410). Until then, the foreground-only text stays in force.

**Venue visits in the background**
ROVA can notice when you enter a mapped place, such as a beach, park or market, while background location is allowed.
Your phone checks the place's outline on the phone itself. Your exact position is not sent for this. When your phone
confirms you are inside a place, ROVA sends one short message with the place, the time rounded to five minutes and a
rough accuracy band. While you stay, it confirms again about every half hour. Your visit stops counting 45 minutes after
the last confirmation. Nothing is sent when you leave.

**Area downloads**
To know which places are nearby, ROVA downloads place outlines for the rough area around you (about 11 km square). It
asks for an area, not for your position. The request shows the area, so the server can see which area your phone asks for.

**You stay in control**
You can turn off background location in Android settings, or withdraw consent in ROVA at any time. Withdrawing stops
everything on your phone at once, including visit confirmations and downloads. If your phone is offline when you
withdraw, ROVA keeps that withdrawal on your phone and removes your visit record from its server when your phone next
connects. Until then, the app shows that the server removal is pending. You can use ROVA fully without background location.

**Age**
ROVA is for people aged 13 and over. Visit detection is only for adults, and you confirm that you are 18 or over in the
settings to turn it on. ROVA does not check your age. Your confirmation is your own statement. (Owner and legal to approve
the wording and the approach. See B-37.)

### Rules for this draft

* Its version id is not chosen. `ROVA_LOCATION_DISCLOSURE_VERSION` stays empty in live until an approved version exists.
* A change from the foreground-only text needs a new version. Existing grants become `reauthorization_required`.
* The Google Play background-location declaration and prominent disclosure review are required before release. The draft
  declaration and Data safety answers are in `docs/backend/geofencing/PLAY_DECLARATIONS_DRAFT.md`. They are listed in
  DEVELOPMENT_STATUS.md, "External blockers and approvals".

## Owner / legal review points

* **Bundled purposes.** India's DPDP Act 2023 and the GDPR expect consent that is specific to its purposes.
  Combining crowd contribution with location for discovery is defensible only if the notice itemises both
  purposes and the app stays usable without location (manual place choice, which the API supports). Please
  confirm with counsel before approving.
* **Age range.** The intended general range is 13 and over (ADR-B033). Under India's DPDP Act a child is a person under 18.
  Counsel must review the handling of users aged 13 to 17 before launch.
* **Google Play.** The Data safety answers are drafted in `PLAY_DECLARATIONS_DRAFT.md` (approximate location for the area
  requests and visit confirmations; precise location processed on the phone only; not shared; deletion on request). Purposes
  and collection categories need founder and counsel confirmation before submission.
* Approximate-only permission (Android "approximate") yields fixes worse than 100 m. These are discarded by the
  server, so crowd contribution effectively needs precise location; nearby discovery still works.
