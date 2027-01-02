# Privacy, location and data-handling audit (Agent I, Phase 3)

Snapshot: `main` at `21b66d148f5c474e3d59be78e90ea65ceed542bf`.

**Method.** Source and configuration review of Android (`core/location`, `core/data/presence`, `feature/settings`, `feature/footprints`, `feature/localawareness`, manifests, backup rules) and the backend (`domains/users`, `domains/media`, `domains/engagement`, `domains/discovery/local_awareness.py`, `core/middleware.py`, `core/errors.py`, `core/audit.py`). Backend runtime probes used synthetic identities (TEST-4504, TEST-4505, TEST-4506, TEST-4509). Android behaviour is static only (TEST-4516 BLOCKED). This is a technical review, not legal advice. The disclosure texts are owner and legal decisions.

## 1. Summary

The data flows are deliberately minimal:

- Discovery queries send coordinates rounded to 3 decimals (about 110 m).
- Verification fixes for footprints and tips are used once and never stored.
- Tip locations are snapped to about 110 m.
- Photos are re-encoded without metadata.
- Community footprints are anonymous.
- Crowd contribution records are pseudonymous and short-lived. Revoking location deletes them.
- Account deletion is a hard delete.
- Server access logs never include query strings.

The new privacy and location issues are about consent integrity, release compliance, logs and edge-case UX:

| Finding | Severity | Verification | Issue |
|---|---|---|---|
| FINDING-4501 | **P1** | Static | `ACCESS_BACKGROUND_LOCATION` is declared in every build while the Google Play background-location declaration (B-36) and the founder approval (B-38) are open |
| FINDING-4500 | P2 | Static | Venue-visit consent is recorded under a server-chosen disclosure version while the app shows a text bundled in the APK |
| FINDING-4506 | P2 | Runtime (TEST-4509) | Unhandled 500s write SQL parameters to the log: user id, tip title/body/label, snapped coordinate |
| FINDING-4510 | P3 | Static | The personal data export JSON stays in the app cache after logout and account deletion |
| FINDING-4515 | P3 | Static | Settings calls crowd contribution "anonymous", but records are keyed to the account (pseudonymous) |
| FINDING-4508 | P3 | Static | Discovery treats permission denied, location services off and a fix timeout alike ("Choose area") |
| FINDING-4509 | P3 | Static, MEDIUM CONFIDENCE | With approximate location only, footprint and tip verification say "try again in a moment", which cannot succeed |

These are the **7 new privacy and location issues**. Related findings from other agents (not duplicated):

- FINDING-1008 / FINDING-1501: approved photos stay public after unsharing or deletion.
- FINDING-1009: the export omits reward orders and photos.
- FINDING-1509: support messages and cached responses survive account deletion.
- FINDING-503: consents are recorded against the placeholder `pending-b13`.
- FINDING-502 / FINDING-2005: Terms and Privacy cannot be opened.
- FINDING-539 / FINDING-2006: community footprints cannot be reported from the app.
- FINDING-519: OS permission changes are not reported to the server.
- FINDING-500 / FINDING-2004: a manual area can never be cleared.
- FINDING-501 / FINDING-2012: no in-context permission request.
- FINDING-2501: setup's crowd grant sends the placeholder version.

## 2. Location

### 2.1 Permissions and their use

| Permission | Declared in | Requested where | Purpose |
|---|---|---|---|
| `ACCESS_COARSE_LOCATION`, `ACCESS_FINE_LOCATION` | `android/core/location/src/main/AndroidManifest.xml:9-10` | Setup permissions step; footprint and tip flows check the grant | Nearby discovery, footprint and tip verification |
| `ACCESS_BACKGROUND_LOCATION` | same file, line 11 (all builds) | `PrivacyScreen.kt:195-210`. Requested only after the server authorizes venue detection and after precise location is granted | Opt-in venue presence (FEAT-2007, ADR-A410). **FINDING-4501** |
| `RECEIVE_BOOT_COMPLETED` | `android/core/data/src/main/AndroidManifest.xml:5` | n/a | Re-register presence geofences |
| `POST_NOTIFICATIONS` | `feature/setup` manifest | Setup | Push is not implemented (FINDING-505) |

Runtime gating of background location is sound. In live, the server has no disclosure version (FINDING-1018), so `PUT /me/location-authorization {granted:true}` is refused with 503 `location_disclosure_not_configured`. Venue detection therefore cannot be authorized, and the runtime prompt is never shown. The manifest declaration is still in every bundle (FINDING-4501).

### 2.2 What leaves the device

| Flow | Data sent | Precision | Stored server-side | Source |
|---|---|---|---|---|
| Explore, Quiet Nearby, Hidden Gems, destinations, Local Awareness list | `lat`, `lon` or `place_id` | 3 decimals (about 110 m) | No (query only; access log has path only) | `core/network/.../mapper/CommonMappers.kt:189-215`; `backend/app/core/middleware.py:91-100` |
| Map bounding box | `bbox` | 5 decimals | No | `CommonMappers.kt:228-229` |
| Footprint create | `current_lat/lon`, accuracy, fix time | Full device precision | **Not stored**: used for the geofence check only. The footprint stores destination, date, tags and review | `backend/app/domains/engagement/router.py:226-279`; schema "never stored" |
| Local Awareness tip | Subject `lat/lon` and current fix | Full precision sent | Subject snapped to 3 decimals; the current fix is not stored | `local_awareness.py:229-276`; `core/geo.py:63` |
| Venue presence events | `venue_id`, `event_id`, `observation_window` (rounded time), `accuracy_band`; **no coordinates** | n/a | `venue_presence` keyed by HMAC(user, secret); expires 30 min fresh + 15 min grace = 45 min | `PresenceDtos.kt:123-131`; `backend/app/core/config.py:92-93` |
| Geofence cell downloads | Coarse cell id (about 11 km) | Cell | Rate-limited by IP | `discovery/router.py:296` |
| Legacy crowd observations | Coordinates | Full | Raw rows retained 48 h, keyed by HMAC(user, day) | `config.py:74`; route disabled by default (`ROVA_LEGACY_COORDINATE_OBSERVATIONS_ENABLED`) |

On-device: raw fixes are redacted in `toString` (`RawFix`, `Coordinates`). No coordinate logging was found in release code (search for `Log.`, `Timber`, `println` in `android/`). The debug HTTP logger redacts `lat`, `lon`, `bbox` and `q`.

### 2.3 Consent and retention for location

- **Unified authorization.** One disclosed permission covers nearby discovery and crowd intelligence, recorded in `user_consents` (purpose `location`, `policy_version`). Every change is in `audit_events` (`backend/app/domains/users/location.py:1-19`). A grant made under an older version becomes `reauthorization_required`. Presence also requires the 18+ declaration.
- **Revocation.** `granted:false` purges the user's retained observations and presence records under a per-account advisory lock, so a concurrent upload cannot recreate them (`location.py:216-278`). If the contributor secret changed, purge deletes every transient record. Covered by the existing `test_location_authorization.py` and `test_presence_privacy.py` (TEST-1000, Agent B).
- **Android withdrawals.** A withdrawal made offline is queued per account and survives sign-out and other accounts (`ConsentWithdrawals.kt`). Local monitoring stops at once.
- **OS-level revocation** is not reported to the server (FINDING-519, and documented as intended in `docs/LOCATION_DISCLOSURE_DRAFT.md`). Local monitoring stops through `PresenceEngine.guard()`, and the server record expires within 45 min.
- **Disclosure text.** Both texts in `docs/LOCATION_DISCLOSURE_DRAFT.md` are "DRAFT, NOT APPROVED". The app shows its own bundled venue text (`feature/settings/src/main/res/values/strings.xml:95`) and grants whatever version the server names (**FINDING-4500**). The Settings hint calls the samples "anonymous" (strings.xml:44, **FINDING-4515**).

### 2.4 Behaviour by location mode (static)

| Mode | Discovery (Explore, Quiet Nearby, Local Awareness) | Footprints / tips | Venue presence | Verdict |
|---|---|---|---|---|
| Precise granted | Device fix (fused, then platform GPS within 10 s) → rounded query | Fix ≤ 200 m (footprint) / ≤ 500 m (tip) | Possible after authorization + background grant | OK |
| **Approximate only** | Works. The fix is coarse and the query rounded. "Near you" distances are approximate, and the server's distance fields are not distances from the user (FINDING-1029) | Accuracy check fails; the message says "Try again in a moment" (**FINDING-4509**) | `canMonitor()` requires FINE, so the Privacy row shows "needs permission" | Partly misleading |
| **Denied** (or never asked) | `deviceArea()` returns null → "Choose area" prompt. Hidden Gems explains "Allow location or choose an area". No in-context permission request (FINDING-501, FINDING-2012). A chosen area can never be cleared (FINDING-500) | `fp_fix_permission` / `la_location_permission` with a settings hint | Not possible | Works, with known gaps |
| **GPS / location services off** | Same "Choose area" prompt as denied. The services-off reason is dropped (**FINDING-4508**) | Specific "Location services are off" message | `guard()` withdraws if permissions disappear; services off → no fixes | Discovery wording is misleading |
| Fix timeout (indoors) | `Unavailable` → "Choose area"; picking one pins the user (FINDING-4508 + FINDING-500) | "Could not be found. Try again" | n/a | Sticky manual area risk |
| Revoked in Settings | Permission controller → `Revoked`; the prompt can be shown again | Permission message | Monitoring withdrawn locally | OK |

## 3. Images

| Check | Result | Evidence |
|---|---|---|
| EXIF/GPS removal | Uploads are decoded and re-encoded to JPEG q85 with no `exif=` or ICC. A JPEG carrying a GPS IFD and a Make tag came back with 0 EXIF tags and no Make text | TEST-4505; `backend/app/domains/media/service.py:119-143` |
| Format safety | Content is sniffed, only JPEG/PNG/WebP decoders run, 40 MP cap, 10 MB cap; GIF bytes → 415 | TEST-4511; `service.py:115-143` |
| Visibility | Pending photos: owner only (`private, no-store`); others get 404. Approved photos: public, `public, max-age=86400` | TEST-4504, TEST-4505; `media/router.py:81-89` |
| After unshare or delete | Approved photos stay publicly downloadable | FINDING-1008 / FINDING-1501 (TEST-1027, TEST-1508) |
| After account deletion | Rows and local files deleted | TEST-4506 (`photo_file_after: false`) |
| Storage | Always the API host's local disk, even with S3 configured | FINDING-1016 |

## 4. Community content visibility and deletion

- **Footprints.** `CommunityFootprint` has no author identity, and only the visit date (not the time) is exposed (`engagement/schemas.py:72-85`). Sharing requires a location-verified visit and `community_sharing` consent. The Android consent text says footprints are shown anonymously. The free-text review (max 100) can still contain personal data. Reporting exists server-side (`/footprints/{id}/flags`, 3 flags hide the footprint) but not in the app (FINDING-539).
- **Tips.** Tips show the author's display name and a location coarsened to about 110 m, with `created_at`. The consent text says "with your display name" (`la_consent_message`).
- **Revoking `community_sharing`** makes footprints private and marks tips removed immediately (`users/service.py:82-133`). Photos of those items stay public (FINDING-1008).
- **Deleting your own content.** DELETE footprint (points reversed) and DELETE tip work and refuse other users (TEST-4504).
- **Moderation** has no operator path except SQL (FINDING-1017).

## 5. Logs, audit trail and backups

| Store | What is in it | Verdict |
|---|---|---|
| Access log (`rova.access`) | request id, method, **path only**, status, duration | OK (`middleware.py:91-100`) |
| Error log (`rova.errors`) | Full traceback, including SQLAlchemy bound parameters | **FINDING-4506**. `JsonFormatter.REDACT_KEYS` is defined but unused (`middleware.py:19-30`). DB-outage records contain the DB host and port (TEST-4512; no credentials in that run) |
| `audit_events` | Actions with details redacted for lat/lon/email/token keys (`core/audit.py`) | OK |
| `idempotency_keys` | Request hash and the response body for 48 h | Response bodies outlive account deletion (FINDING-1509) |
| Android logcat | Two `Log.w` calls with route class names and theme warnings; debug-only HTTP logger | OK |
| Android backup (`allowBackup=true`) | Rules exclude databases, the token keyset, the secure DataStore and offline maps. `rova_preferences` (theme, onboarding flags, manual area name/centre, consent flags, pending-withdrawal markers) and `rova_location_permission` (prompt flags) are backed up | Acceptable. The manual area is a chosen place, not a device fix. Noted, no finding |
| Data export | Server export misses some data (FINDING-1009). The Android copy stays in `cacheDir/exports` (**FINDING-4510**) | Issues filed |

## 6. Data minimisation check

- The server never receives a background coordinate. Presence events carry no coordinates.
- Verification fixes are not persisted (footprints, tips).
- Emails come from Google, are stored in `auth_identities` and returned only to the owner (`/me`, export). Community surfaces never show them.
- Crowd contribution is pseudonymous and deleted on revocation, deletion or expiry. The wording should say pseudonymous (FINDING-4515).
- The demo/live split refuses to start live with demo artefacts, including demo location disclosures (`core/mode.py:20-50`).

## 7. Not verified

- Android behaviour in each location mode, the permission prompts and the background-location flow on a device (TEST-4516 BLOCKED). The Nothing Phone (3a) checks belong in the Android local test handoff (Agent T): approximate-only grant, location services off, revocation in Settings, a GPS timeout indoors, and the background prompt order on Android 13+.
- How Google Play treats the manifest declaration (FINDING-4501) comes from Play policy documentation, not from a Play Console upload.
- Log retention and access control in production: no deployment exists (FINDING-1018).
- Legal adequacy of any consent text: an owner and legal decision.
