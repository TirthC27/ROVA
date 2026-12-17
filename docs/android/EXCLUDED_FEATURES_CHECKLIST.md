# Excluded features checklist

Owner: Kiro Local. The source is `ROVA_UI/KIRO_LOCAL.md`, "Explicit exclusions". These features must not exist as code, feature flags, stubs, routes, modules, endpoints, schema or strings:

- Local Experiences, an experience marketplace, or a booking platform. Local Awareness is a separate, approved feature.
- Trekking, GPX import, trail management, elevation profiles, off-route alerts, GPS breadcrumbs. Advanced 3D terrain is a standalone Plus map feature, not a trekking feature.
- Group travel, group location sharing, group messaging or tracking.
- AI itinerary planning or generation.
- Travel agency registration portals. Agencies contact ROVA only through the configured email address.
- Public tracking of individual travellers.

## Automated targeted check

`./scripts/gw.ps1 verifyExcludedFeatures` also runs as part of `check`. The implementation is `build-logic/.../VerifyExcludedFeaturesTask.kt`.

On purpose, it is **not** a generic grep. Words such as "group" appear legitimately in Gradle and Kotlin code. The task inspects only the places where an excluded feature would show up as product functionality:

| Surface | Rule |
|---|---|
| Gradle module paths | Path segments that name an excluded feature (trek, trail, gpx, itinerary, experience, marketplace, booking, group travel or chat, agency, tracking, breadcrumb) |
| Route declarations in `core/navigation` | Route class names containing Trek, Trail, Gpx, Itinerary, Experience, Booking, Marketplace, Group, Agency, Breadcrumb, Elevation, OffRoute or Tracking |
| OpenAPI path keys (canonical and Android draft) | Path segments `/experiences`, `/treks`, `/trails`, `/gpx`, `/itineraries`, `/groups`, `/agencies`, `/breadcrumbs`, `/elevation*`, `/tracking`, `/bookings` |
| User-facing strings and manifest labels | Excluded feature copy, plus brand spelling: no "Rove", "ROVE", "Rova", "ROVA PLUS+", "ROVA+", "Rova Travel", "rova." or "ROVA Beach/Mountain" used as a product name |

Last run: 2026-12-17. Result: `OK: no excluded features or brand misspellings found.`

## Manual review checklist

Review this list for each feature merge.

- [ ] No screen, card, route or string offers local experiences, bookings or a marketplace. This includes the Explore reference card that showed "Local Experiences", which is replaced by Local Awareness (BLK-COPY-01).
- [ ] No trail, trek, GPX, elevation-profile, breadcrumb or off-route UI, including in the terrain mode.
- [ ] No group, companion, live-sharing or messaging UI or API.
- [ ] No itinerary generation or AI trip planning.
- [ ] No agency sign-up or portal. Agencies get the configured contact email only.
- [ ] The map shows only anonymous aggregate crowd layers, never individual positions.
- [ ] Brand spelling is exactly "ROVA" and "ROVA Plus".
