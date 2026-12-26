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
ROVA uses your location to show nearby places and navigation, **and to estimate how crowded places are**.
When you allow location, ROVA sends your position from time to time while you use the app. It is matched to
the nearest place and counted anonymously with other travellers. ROVA does not store your coordinates, never
shows your location to anyone, and only publishes crowd levels when enough people contribute. Raw contributions
are deleted within 48 hours.

You can turn location off at any time in Android settings. ROVA then stops using your location and deletes
contributions it still holds. You can also use ROVA without location by choosing a place manually.

[Allow] [Not now]

## Rules the app and server enforce

* The text names both purposes (nearby discovery and crowd intelligence). Any material change to it needs a new
  version id. Existing grants then become `reauthorization_required` and the screen must be shown again.
* The app reports the result with `PUT /api/v1/me/location-authorization {granted, disclosure_version}` after the
  screen, and again whenever the OS permission changes (checked at app start and resume).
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
asks for an area, not for your position.

**You stay in control**
You can turn off background location in Android settings, or withdraw consent in ROVA at any time. Withdrawing removes
ROVA's record of your current visit and stops downloads. You can use ROVA fully without background location.

**Age**
Visit detection is for people aged 18 or over. Confirm your age in the settings to turn it on. (Owner and legal to
approve the wording and the approach. See B-29.)

### Rules for this draft

* Its version id is not chosen. `ROVA_LOCATION_DISCLOSURE_VERSION` stays empty in live until an approved version exists.
* A change from the foreground-only text needs a new version. Existing grants become `reauthorization_required`.
* The Google Play background-location declaration and prominent disclosure review are required before release. They are
  listed in DEVELOPMENT_STATUS.md, "External blockers and approvals".

## Owner / legal review points

* **Bundled purposes.** India's DPDP Act 2023 and the GDPR expect consent that is specific to its purposes.
  Combining crowd contribution with location for discovery is defensible only if the notice itemises both
  purposes and the app stays usable without location (manual place choice, which the API supports). Please
  confirm with counsel before approving.
* **Google Play.** The Data safety form must declare approximate/precise location collected for app
  functionality and analytics (crowd estimates), not shared, with deletion on request.
* Approximate-only permission (Android "approximate") yields fixes worse than 100 m. These are discarded by the
  server, so crowd contribution effectively needs precise location; nearby discovery still works.
