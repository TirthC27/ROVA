"""Builds AUD/09-reliability/RELIABILITY_FINDINGS.json (Agent I). Run: python3 gen_findings.py"""

from __future__ import annotations

import json
from pathlib import Path

WT = Path("/projects/sandbox/ROVA/.worktrees/full-stack-audit")
OUT = WT / "docs/audit/full-stack-integration/09-reliability/RELIABILITY_FINDINGS.json"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"

N = "NONE"


def L(path: str, start: int, end: int | None = None) -> dict:
    return {"path": path, "start": start, "end": end or start}


def F(**kw) -> dict:
    base = {
        "affectedJourney": [],
        "dataIntegrityImpact": N,
        "performanceImpact": N,
        "infraCostImpact": N,
        "alternativeResolution": N,
        "dependencies": [],
        "tags": {"crowd": False, "hiddenGems": False, "launchScope": "LAUNCH"},
        "revisionHistory": [{"round": 0, "by": "I", "change": "created", "reason": "Phase 3 auth/privacy/reliability audit"}],
    }
    base.update(kw)
    paths = sorted({x["path"] for x in base["lineNumbers"]} | set(base.get("paths", [])))
    base["paths"] = paths
    order = ["id", "title", "affectedFeature", "affectedJourney", "layer", "severity", "confidence",
             "verificationStatus", "paths", "lineNumbers", "symbol", "expectedBehaviour", "observedBehaviour",
             "rootCause", "userImpact", "technicalImpact", "dataIntegrityImpact", "performanceImpact",
             "infraCostImpact", "dependencies", "recommendedResolution", "alternativeResolution", "recommendedOwner",
             "regressionTests", "acceptanceCriteria", "complexity", "blocksSeeding", "blocksIntegration",
             "blocksLaunch", "tags", "revisionHistory"]
    missing = [k for k in order if k not in base]
    assert not missing, (base["id"], missing)
    return {k: base[k] for k in order}


AND = "android"
FP_VM = "android/feature/footprints/src/main/kotlin/com/rova/feature/footprints/FootprintViewModels.kt"
TIP_VM = "android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/PostTipViewModel.kt"
SAFE = "android/core/network/src/main/kotlin/com/rova/core/network/call/SafeApiCall.kt"
AUTHN = "android/core/network/src/main/kotlin/com/rova/core/network/auth/TokenRefreshAuthenticator.kt"
SESS = "android/core/session/src/main/kotlin/com/rova/core/session/DefaultSessionRepository.kt"
CACHE = "android/core/data/src/main/kotlin/com/rova/core/data/cache/CachedReads.kt"
UISC = "android/core/ui/src/main/kotlin/com/rova/core/ui/UiStateContent.kt"
CLIENTS = "android/core/network/src/main/kotlin/com/rova/core/network/http/RovaHttpClients.kt"
PRIV_VM = "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyViewModel.kt"
PRIV_SCR = "android/feature/settings/src/main/kotlin/com/rova/feature/settings/PrivacyScreen.kt"
SET_STR = "android/feature/settings/src/main/res/values/strings.xml"
IDEM = "backend/app/core/idempotency.py"

findings = [
    F(
        id="FINDING-4500",
        title="Venue-visit consent is recorded under a server-chosen disclosure version while the app shows a text bundled in the APK",
        affectedFeature=["FEAT-2007", "FEAT-017", "FEAT-2000"],
        affectedJourney=["S17-01"],
        layer=["android-ui", "contract", "backend-service"],
        severity="P2",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(PRIV_VM, 115, 130), L(SET_STR, 95), L("backend/app/domains/users/location.py", 216, 233),
                     L("backend/app/domains/users/schemas.py", 46, 60), L("docs/LOCATION_DISCLOSURE_DRAFT.md", 1, 5)],
        symbol=["PrivacyViewModel.acceptVenueDisclosure", "privacy_venue_disclosure", "location.set_authorization",
                "LocationAuthorization.required_disclosure_version"],
        expectedBehaviour="A recorded consent proves which disclosure text the user saw. The version id sent to "
        "PUT /me/location-authorization identifies the text that was on screen, and a new server version cannot be "
        "granted from an app that does not contain that text.",
        observedBehaviour="PrivacyViewModel.acceptVenueDisclosure (lines 115-130) sends whatever "
        "`required_disclosure_version` the server returned in VenuePresenceSetup, while the dialog body is the fixed "
        "string resource privacy_venue_disclosure (strings.xml:95). LocationAuthorization carries only version ids, "
        "no text or text hash (schemas.py:46-60). The bundled wording also differs from both texts in "
        "docs/LOCATION_DISCLOSURE_DRAFT.md, which is marked 'DRAFT, NOT APPROVED'. When the operator sets "
        "ROVA_LOCATION_DISCLOSURE_VERSION to a new approved id, every installed app will grant it after showing its "
        "old bundled text. Static analysis only; Android not run.",
        rootCause="The disclosure version is server configuration and the disclosure text is an Android resource; "
        "nothing binds the two.",
        userImpact="A user can be recorded as having accepted background location terms they were never shown.",
        technicalImpact="Consent audit trail (user_consents.policy_version, audit_events) cannot be relied on for "
        "DPDP/GDPR or Google Play prominent-disclosure evidence.",
        dataIntegrityImpact="Consent records may name a disclosure version that does not match the displayed text.",
        dependencies=["FINDING-503", "FINDING-1018", "FINDING-4501"],
        recommendedResolution="Bind text and version: either ship the approved text with a version constant in the app "
        "and have the app send its own constant (server rejects mismatches, as it already does with 422 "
        "disclosure_version_outdated), or serve the text (or its hash) with the version and render that.",
        alternativeResolution="Keep server-chosen versions but make the app refuse to grant any version it does not "
        "list in a bundled allow-list mapped to the strings it contains.",
        recommendedOwner="product-owner",
        regressionTests=["Android unit test: acceptVenueDisclosure sends the version bound to the displayed text",
                         "Backend test: grant with a version the app does not know is refused"],
        acceptanceCriteria=["Every granted location consent row can be mapped to the exact text shown",
                            "Changing the server version without an app update leads to reauthorization, not a silent grant"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4501",
        title="Every build declares ACCESS_BACKGROUND_LOCATION while the Google Play declaration and the disclosure approval are open",
        affectedFeature=["FEAT-2007", "FEAT-2000"],
        affectedJourney=["S17-01"],
        layer=["android-logic", "docs"],
        severity="P1",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L("android/core/location/src/main/AndroidManifest.xml", 2, 11), L(PRIV_SCR, 195, 210),
                     L("android/core/location/src/main/kotlin/com/rova/core/location/Location.kt", 7),
                     L("docs/BLOCKERS.md", 143, 145), L("docs/DEVELOPMENT_STATUS.md", 180, 204)],
        symbol=["ACCESS_BACKGROUND_LOCATION", "PrivacyScreen.requestBackground", "LocationPermissionState"],
        expectedBehaviour="A launch build declares only the permissions whose Play Console declarations and in-app "
        "disclosures are approved. BLOCKERS.md B-36 states 'nothing requests the permission until approved'.",
        observedBehaviour="android/core/location/src/main/AndroidManifest.xml:11 declares "
        "ACCESS_BACKGROUND_LOCATION for every flavour and build type; PrivacyScreen.kt:197 requests it after the server "
        "authorizes venue detection. BLOCKERS.md:143 (B-36) and :145 (B-38) and DEVELOPMENT_STATUS.md:180 record the "
        "Play background-location declaration, prominent-disclosure review and founder sign-off as OPEN. "
        "Location.kt:7 still says 'ROVA never requests background location'. Runtime gating exists: in live the "
        "server has no disclosure version (FINDING-1018), so venue authorization and the runtime request cannot happen, "
        "but the manifest declaration is in the uploaded bundle regardless. Play Console behaviour is from Google "
        "policy documentation, not tested.",
        rootCause="Background venue monitoring (ADR-A410, FEAT-2007) was merged into the shared location module "
        "before its release approvals; there is no build-time switch for the launch bundle.",
        userImpact="If Play review rejects or delays the bundle, nobody can install the app at launch.",
        technicalImpact="Release is coupled to an external review the owner has not started; the manifest contradicts "
        "the documented foreground-only decision still quoted in code.",
        dependencies=["FINDING-1018", "FINDING-4500"],
        recommendedResolution="Product owner decides whether venue presence is in the launch release. If not, keep "
        "the permission out of the launch manifest (for example a flavour or build flag that removes it with "
        "tools:node=\"remove\") until B-36/B-38 close; if yes, complete the Play declaration, approve the disclosure "
        "text and Data safety answers before the first upload.",
        alternativeResolution="Ship the code path but remove the permission via manifest merger only in the launch "
        "variant, re-adding it in a later release.",
        recommendedOwner="product-owner",
        regressionTests=["Manifest merge check (merged manifest of the release variant lists the expected permissions)",
                         "verifyExcludedFeatures-style Gradle check for background location in launch builds"],
        acceptanceCriteria=["The release AAB's merged manifest matches the approved permission list",
                            "B-36 is closed or the permission is absent from the launch build"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=True,
    ),
    F(
        id="FINDING-4502",
        title="When only the token refresh fails (429, 5xx or network), every screen shows 'session expired', including public screens with cached data",
        affectedFeature=["FEAT-2003", "FEAT-005", "FEAT-006", "FEAT-012", "FEAT-2008"],
        affectedJourney=["S17-22", "S17-21", "S17-18"],
        layer=["android-network", "android-data", "android-ui", "backend-api"],
        severity="P2",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(AUTHN, 44, 73), L(SESS, 209, 219), L(SESS, 270, 292), L(SAFE, 107, 124), L(CACHE, 193, 197),
                     L(UISC, 67, 90), L("backend/app/core/deps.py", 84, 90)],
        symbol=["TokenRefreshCoordinator.tokenForRetry", "DefaultSessionRepository.onSessionRevoked",
                "DefaultSessionRepository.rotate", "errorFrom", "isServableFromCache", "optional_user"],
        expectedBehaviour="A temporary refresh failure keeps the session (it does), and screens keep showing cached or "
        "anonymous content with an offline/stale banner; 'session expired' appears only when the server rejects the "
        "session.",
        observedBehaviour="TEST-4501: a public operation (GET /destinations/{id}, GET /media/{id}) called with an expired "
        "access token returns 401 token_expired instead of serving anonymously (optional_user, deps.py:84-90). On "
        "Android, rotate() maps 429, 5xx and IOException from /auth/refresh to Rotation.Transient "
        "(DefaultSessionRepository.kt:270-292) and onSessionRevoked keeps the session (line 214). The coordinator then "
        "returns null (TokenRefreshAuthenticator.kt:66-68), so the original 401 reaches errorFrom, which maps every "
        "non-sign-in 401 to RovaError.SessionExpired (SafeApiCall.kt:120-124). SessionExpired is not servable from "
        "cache (CachedReads.kt:193-197) and renders the SESSION_EXPIRED state with a sign-in button "
        "(UiStateContent.kt:67-72). TEST-4510 shows one realistic trigger: 60 failed refreshes from one IP make a valid "
        "user's refresh return 429. Android path static only.",
        rootCause="The client cannot tell 'refresh temporarily failed' from 'session gone' once the 401 is returned to "
        "the caller, and the server rejects stale tokens on public operations.",
        userImpact="During a refresh outage or rate limit, Explore, destination details and other public screens "
        "replace content (including valid cached copies) with 'session expired - sign in', although the user is still "
        "signed in.",
        technicalImpact="Couples public browsing availability to /auth/refresh availability; users who tap sign-in "
        "create extra Google sign-ins, which share the 20/min per-IP limit (FINDING-4503).",
        dependencies=["TEST-4501", "TEST-4510", "FINDING-4503", "FINDING-1019", "FINDING-2507"],
        recommendedResolution="Android: when the refresh outcome is Transient, retry the original request without a "
        "bearer for public operations or surface it as Offline/Server so CachedReads serves the cached copy; map 401 to "
        "SessionExpired only after a rejected refresh. Backend option: let optional-auth operations ignore an "
        "expired token and answer anonymously.",
        alternativeResolution="Add a distinct RovaError for 'refresh unavailable' and treat it like Offline in "
        "isServableFromCache and the UI.",
        recommendedOwner="android",
        regressionTests=["TokenRefreshAuthenticator test: refresh 429/503/IOException does not produce SessionExpired",
                         "CachedReads test: cached copy served when refresh is transiently unavailable",
                         "Backend test: optional-auth route with expired token behaves as documented"],
        acceptanceCriteria=["With /auth/refresh returning 503, Explore shows cached content with a stale banner",
                            "SessionExpired UI appears only after refresh_token_reused, session_revoked or invalid_refresh_token"],
        complexity="M",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4503",
        title="Per-IP limits on sign-in and refresh are shared by everyone behind one address, so other clients can block a user's token refresh",
        affectedFeature=["FEAT-003", "FEAT-2003"],
        affectedJourney=["S17-22", "S17-01"],
        layer=["backend-api", "infrastructure"],
        severity="P2",
        confidence="CONFIRMED",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L("backend/app/domains/auth/router.py", 17, 48), L("backend/app/core/ratelimit.py", 80, 102),
                     L("backend/Dockerfile", 20)],
        symbol=["by_ip", "client_ip", "Limit('auth_refresh', 60, 60)", "Limit('auth_google', 20, 60)"],
        expectedBehaviour="Abuse limits on /auth/refresh and /auth/google do not lock out legitimate users who share a "
        "public IP (mobile carrier NAT, hotel and airport Wi-Fi), and one client cannot consume another user's budget.",
        observedBehaviour="TEST-4510: 60 POST /auth/refresh with invalid tokens from one client address returned 401; "
        "the 61st and 62nd returned 429 rate_limited with Retry-After: 60, and a different, valid user's refresh from "
        "the same address then also returned 429. Limits are keyed only by client_ip (ratelimit.py:80-102; "
        "router.py:23 and :43). With the shipped `--forwarded-allow-ips=*` (Dockerfile:20, FINDING-1011) the key "
        "can be chosen by the caller, so a remote client can also exhaust a victim address's bucket. The in-process "
        "store is per API process (ADR-006).",
        rootCause="Unauthenticated endpoints are throttled by source IP alone, with small fixed windows.",
        userImpact="Travellers on shared networks can intermittently fail to sign in or refresh; with FINDING-4502 "
        "this shows as 'session expired' on every screen.",
        technicalImpact="Targeted denial of refresh for any known address; limits behave differently per API "
        "instance without Redis.",
        dependencies=["TEST-4510", "FINDING-1011", "FINDING-4502"],
        recommendedResolution="Key the refresh limit on the refresh-token hash (or session id) plus a much larger "
        "per-IP ceiling; key sign-in on the Google subject after verification plus a generous per-IP ceiling; fix "
        "trusted proxy configuration (FINDING-1011).",
        alternativeResolution="Raise the per-IP refresh limit substantially and exempt requests presenting a valid, "
        "unused refresh token.",
        recommendedOwner="backend",
        regressionTests=["Backend test: failures by client A do not throttle a valid refresh by client B on the same IP",
                         "Backend test: spoofed X-Forwarded-For cannot select another bucket"],
        acceptanceCriteria=["A valid refresh succeeds while the same IP has produced 60 invalid refreshes in the window"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4504",
        title="Account deletion retried after a lost response is reported as failed, drops the Play subscription notice and runs logout cleanup instead of deletion cleanup",
        affectedFeature=["FEAT-2004", "FEAT-017", "FEAT-020"],
        affectedJourney=["S17-21"],
        layer=["android-logic", "android-data", "backend-api"],
        severity="P2",
        confidence="HIGH CONFIDENCE",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L(PRIV_VM, 197, 215), L("android/core/data/src/main/kotlin/com/rova/core/data/account/AccountRepositories.kt", 157, 167),
                     L(AUTHN, 44, 48), L("android/app/src/main/kotlin/com/rova/app/di/SessionDataModule.kt", 26, 33),
                     L("backend/app/domains/users/service.py", 209, 256), L("backend/app/core/deps.py", 51, 67)],
        symbol=["PrivacyViewModel.confirmDelete", "deleteAccount", "SessionDataModule.clearAccountCache",
                "service.delete_account", "_principal_from_token"],
        expectedBehaviour="If the deletion reached the server, a retry tells the user the account is deleted, shows "
        "the 'cancel your Google Play subscription' notice when a subscription is still renewing, and wipes local "
        "preferences and offline map packages (DataCleanup.onAccountDeleted).",
        observedBehaviour="TEST-4506: POST /me/delete returned 200 {deleted:true}; the same request repeated with the "
        "same access token (what the app sends after a timeout) returned 401 session_revoked because the session row "
        "was deleted with the user; the refresh token then returned 401 invalid_refresh_token. Static Android path: "
        "the authenticator revokes the session for any 401 code other than token_expired "
        "(TokenRefreshAuthenticator.kt:44-48), the session ends as Expired with reason SESSION_EXPIRED, "
        "SessionDataModule runs onSignedOut (line 30) rather than onAccountDeleted, and confirmDelete shows "
        "DELETE_FAILED 'Your account could not be deleted. Try again.' (PrivacyViewModel.kt:211). The "
        "subscription_notice from the lost 200 is never shown. Signing in again with Google creates a new empty account "
        "(the identity row was deleted).",
        rootCause="Account deletion is not idempotent from the client's point of view: the only proof of success is "
        "the first response body, and later calls fail authentication.",
        userImpact="The user is told deletion failed when it succeeded; a renewing Google Play subscription keeps "
        "charging without the in-app warning; on-device preferences and offline maps of the deleted account remain.",
        technicalImpact="Local cleanup policy for deleted accounts is skipped on this path.",
        dataIntegrityImpact="Deleted account's local data (preferences, manual area, offline packages) survives on the "
        "device.",
        dependencies=["TEST-4506", "FINDING-4514"],
        recommendedResolution="Make deletion confirmable: accept an Idempotency-Key on POST /me/delete and keep the "
        "stored result for replays (outside the user's rows), or let Android treat 401 session_revoked/invalid_token "
        "after an unanswered delete as 'deleted' and show the Play subscription guidance unconditionally.",
        alternativeResolution="Return a dedicated 410 account_deleted for tokens of deleted accounts (requires keeping a "
        "minimal tombstone keyed by session id).",
        recommendedOwner="backend",
        regressionTests=["Backend test: replayed delete with the same Idempotency-Key returns the original result",
                         "Android test: delete with lost response then 401 ends in ACCOUNT_DELETED cleanup and shows the subscription notice"],
        acceptanceCriteria=["Retry after a lost deletion response shows 'Account deleted'",
                            "DataCleanup.onAccountDeleted runs on that path"],
        complexity="M",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4505",
        title="Footprint and tip retries reuse the Idempotency-Key with a new location fix, so a retry after a lost response fails with 422 and editing then creates a duplicate",
        affectedFeature=["FEAT-010", "FEAT-009"],
        affectedJourney=["S17-14", "S17-21"],
        layer=["android-logic", "backend-api"],
        severity="P2",
        confidence="CONFIRMED",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L(FP_VM, 470, 506), L(TIP_VM, 137, 197), L(IDEM, 43, 71), L(FP_VM, 75, 82)],
        symbol=["LeaveFootprintViewModel.submit", "PostTipViewModel.submit", "run_idempotent", "RovaError.toNotice"],
        expectedBehaviour="A retry of the same logical submission is recognised as a duplicate and returns the stored "
        "result; the user sees one saved footprint/tip.",
        observedBehaviour="TEST-4507: POST /footprints with key K succeeded (201). The same key with a body that "
        "differs only by a new fix (current_lat +0.0001, newer observed_at) returned 422 idempotency_key_reused "
        "'This Idempotency-Key was already used with a different request.'; the identical body replayed 201 with "
        "Idempotent-Replayed: true; a new key with the second body created a second footprint (2 rows). On Android "
        "both submit() functions keep the key across retries (FootprintViewModels.kt:493, PostTipViewModel.kt:179) "
        "but take a fresh fix on every attempt (lines 476-486; 152-175), so the body hash differs "
        "(idempotency.py:45-46). The 422 becomes FpNotice(SAVE_FAILED, serverMessage()) (FootprintViewModels.kt:81), "
        "showing the technical message. Any edit resets the key (edit(), lines 466/111), and the next submit creates "
        "a duplicate.",
        rootCause="The client reuses the key but not the request body; the server's hash covers volatile verification "
        "fields.",
        userImpact="After a timeout the user is told the save failed with a technical message although it was saved; "
        "trying again after any change posts the footprint or tip twice.",
        technicalImpact="Idempotency protection is defeated for the two location-verified writes.",
        dataIntegrityImpact="Duplicate footprints/tips; duplicate footprints can affect community counts and points "
        "(points are capped per destination).",
        dependencies=["TEST-4507", "FINDING-1511"],
        recommendedResolution="Android: store the first request body with the key and resend it unchanged until "
        "success or explicit discard; on 422 idempotency_key_reused re-fetch 'my footprints' to detect the saved item.",
        alternativeResolution="Backend: exclude current_lat/current_lon/accuracy/observed_at from the idempotency hash "
        "for these two operations (verification inputs, not content).",
        recommendedOwner="android",
        regressionTests=["Android test: retry after IOException resends the identical body with the same key",
                         "Backend test: retry with the same key and identical body replays 201"],
        acceptanceCriteria=["Retry after a lost 201 shows the saved footprint and no 422", "No duplicate rows after retry + edit"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4506",
        title="Unhandled server errors write SQL parameters (user id, tip text, approximate location) to the application log",
        affectedFeature=["FEAT-009", "FEAT-010", "FEAT-015", "FEAT-016"],
        affectedJourney=[],
        layer=["backend-service", "infrastructure"],
        severity="P2",
        confidence="CONFIRMED",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L("backend/app/core/errors.py", 109, 112), L("backend/app/core/middleware.py", 18, 44)],
        symbol=["install_error_handlers._unhandled", "JsonFormatter.REDACT_KEYS", "JsonFormatter.format"],
        expectedBehaviour="Logs keep request ids and error types but not personal content or coordinates "
        "(middleware.py already logs paths without query strings because 'queries may carry coordinates').",
        observedBehaviour="TEST-4509: POST /local-awareness with an unknown destination_id produced 500 internal_error "
        "(FINDING-1014). The single rova.errors record, formatted with the app's JsonFormatter, was 13,756 bytes and "
        "contained SQLAlchemy's '[parameters: ...]' block with the author's user id, the tip title, body and location "
        "label, and the snapped (~110 m) subject coordinate; the raw device fix was not in it. JsonFormatter defines "
        "REDACT_KEYS (lines 19-30) but never applies them, and the `exc` field is the full traceback "
        "(lines 42-43). Other reproducible 500s (FINDING-1000 cursor errors, FINDING-1014) take the same path. "
        "TEST-4512 shows DB outages log the DB host and port (no credentials in that run).",
        rootCause="log.exception records the full DBAPI exception text, which SQLAlchemy builds with bound parameters.",
        userImpact="Personal content and approximate location of users end up in log storage with unknown retention "
        "and access.",
        technicalImpact="Log pipeline becomes a personal-data store subject to deletion and export obligations that the "
        "account deletion path does not cover.",
        dependencies=["TEST-4509", "FINDING-1014", "FINDING-1000"],
        recommendedResolution="Create the engine with hide_parameters=True and log exception type, SQLSTATE and "
        "constraint name instead of the full message; apply REDACT_KEYS or remove the unused set.",
        alternativeResolution="Keep full tracebacks only in a restricted, short-retention error store.",
        recommendedOwner="backend",
        regressionTests=["Backend test: a forced IntegrityError log record contains no bound parameter values"],
        acceptanceCriteria=["No user free text, user id or coordinate appears in error logs for the TEST-4509 request"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4507",
        title="A suspended account can still sign in and receive a session; every call then fails with a generic 'no access'",
        affectedFeature=["FEAT-003", "FEAT-2003"],
        affectedJourney=["S17-22"],
        layer=["backend-service", "android-ui"],
        severity="P3",
        confidence="CONFIRMED",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L("backend/app/domains/auth/router.py", 25, 34), L("backend/app/domains/auth/service.py", 34, 63),
                     L("backend/app/core/deps.py", 64, 67), L("backend/app/domains/auth/service.py", 111, 113), L(SESS, 282, 287)],
        symbol=["sign_in_with_google", "upsert_google_user", "_principal_from_token", "rotate_refresh"],
        expectedBehaviour="Suspension is applied consistently: sign-in is refused with account_suspended and the app "
        "explains the state once.",
        observedBehaviour="TEST-4502: after setting users.status='suspended', GET /me returned 403 account_suspended, "
        "POST /auth/refresh returned 401 account_suspended, and a new POST /auth/google returned 200 with fresh tokens. "
        "Android maps the refresh 401 to Expired(REFRESH_FAILED) (DefaultSessionRepository.kt:282-287) and API 403s "
        "to Forbidden with the generic 'forbidden' text (FINDING-2504), so the user can loop between 'session expired' "
        "and sign-in. No admin endpoint sets users.status today (only SQL, FINDING-1017).",
        rootCause="upsert_google_user/create_session do not check User.status.",
        userImpact="A suspended person sees a broken app instead of a clear suspension message.",
        technicalImpact="Sessions and refresh tokens are minted for suspended accounts.",
        dependencies=["TEST-4502", "FINDING-2504", "FINDING-1017"],
        recommendedResolution="Refuse sign-in for non-active users with 403 account_suspended and have Android show a "
        "dedicated message for that code.",
        recommendedOwner="backend",
        regressionTests=["Backend test: suspended user POST /auth/google returns 403 account_suspended"],
        acceptanceCriteria=["No session row is created for a suspended account"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4508",
        title="Discovery screens treat 'permission denied', 'location services off' and a fix timeout the same way: they ask to choose an area",
        affectedFeature=["FEAT-2000", "FEAT-2001", "FEAT-005", "FEAT-006", "FEAT-009"],
        affectedJourney=["S17-02", "S17-06", "S17-12"],
        layer=["android-logic", "android-ui"],
        severity="P3",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L("android/feature/explore/src/main/kotlin/com/rova/feature/explore/ExploreViewModel.kt", 104, 147),
                     L("android/feature/quietnearby/src/main/kotlin/com/rova/feature/quietnearby/QuietNearbyViewModel.kt", 252, 254),
                     L("android/feature/localawareness/src/main/kotlin/com/rova/feature/localawareness/LocalAwarenessViewModel.kt", 124, 126),
                     L("android/core/location/src/main/kotlin/com/rova/core/location/DeviceLocationProvider.kt", 37, 54)],
        symbol=["ExploreViewModel.deviceArea", "QuietNearbyViewModel.deviceArea", "LocalAwarenessViewModel.deviceArea",
                "DeviceLocationProvider.currentLocation"],
        expectedBehaviour="With GPS/location services off the user is asked to turn them on; with a slow fix the app "
        "retries or offers retry; only with denied permission or by choice is a manual area the main path.",
        observedBehaviour="DeviceLocationProvider distinguishes PermissionMissing, ServicesDisabled and Unavailable "
        "(DeviceLocationProvider.kt:37-54), but ExploreViewModel.deviceArea (lines 143-147), "
        "QuietNearbyViewModel.deviceArea (252-254) and LocalAwarenessViewModel.deviceArea (124-126) turn every "
        "non-Available result into null, which becomes areaRequired ('Choose area'). Footprint and tip flows do "
        "show specific messages (fp_fix_services_off, la_location_services_off). Combined with FINDING-500 (a manual "
        "area can never be cleared), one GPS timeout followed by choosing an area pins the user to that area. "
        "Static only; Android not run.",
        rootCause="deviceArea() discards the LocationFix failure reason.",
        userImpact="Users with location switched off are not told why nearby results are missing; a transient timeout "
        "can push them into a manual area they cannot leave.",
        technicalImpact="Location failure reasons are unavailable to discovery UI state.",
        dependencies=["FINDING-500", "FINDING-501", "FINDING-2012"],
        recommendedResolution="Carry the LocationFix reason into the discovery UI state: 'turn on location' action for "
        "ServicesDisabled, retry for Unavailable, permission rationale for PermissionMissing, manual area as an option.",
        recommendedOwner="android",
        regressionTests=["ViewModel tests for ServicesDisabled and Unavailable on Explore/Quiet Nearby/Local Awareness"],
        acceptanceCriteria=["With location services off Explore offers 'Turn on location' and does not require choosing an area"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4509",
        title="With approximate location only, footprint and tip verification tell the user to 'try again in a moment', which cannot succeed",
        affectedFeature=["FEAT-010", "FEAT-009", "FEAT-2000"],
        affectedJourney=["S17-14"],
        layer=["android-ui", "android-logic"],
        severity="P3",
        confidence="MEDIUM CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(FP_VM, 476, 480), L(FP_VM, 516), L(TIP_VM, 152, 160), L(TIP_VM, 220),
                     L("android/feature/footprints/src/main/res/values/strings.xml", 52),
                     L("android/feature/localawareness/src/main/res/values/strings.xml", 68)],
        symbol=["MAX_ACCURACY_M", "FixProblem.LOW_ACCURACY", "LocationProblem.LOW_ACCURACY"],
        expectedBehaviour="When the user granted only approximate location, the app says precise location is needed "
        "for verification and offers the system prompt to upgrade, or explains why verification is unavailable.",
        observedBehaviour="Footprints require accuracy <= 200 m and tips <= 500 m (FootprintViewModels.kt:516, "
        "PostTipViewModel.kt:220). Fixes from an approximate-only grant are coarsened by Android to roughly "
        "kilometre accuracy (platform behaviour, not measured here), so they fail the check and show "
        "fp_fix_low_accuracy / la_location_low_accuracy 'Try again in a moment'. The grant type is known "
        "(LocationGrant.APPROXIMATE) but not used in these messages.",
        rootCause="Accuracy failure is reported without checking whether the grant is approximate.",
        userImpact="Users who chose 'approximate' cannot leave footprints or tips and are given advice that cannot work.",
        technicalImpact="None beyond repeated location requests.",
        dependencies=[],
        recommendedResolution="If the grant is APPROXIMATE, show a 'precise location needed to verify your visit' "
        "message with a prompt to upgrade the permission.",
        recommendedOwner="android",
        regressionTests=["ViewModel test: APPROXIMATE grant yields a precise-location-required notice"],
        acceptanceCriteria=["Device test on Android 12+ with approximate grant shows the precise-location explanation"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4510",
        title="The personal data export file stays in the app cache after logout and after account deletion",
        affectedFeature=["FEAT-2004", "FEAT-017"],
        affectedJourney=[],
        layer=["android-data"],
        severity="P3",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(PRIV_SCR, 264, 280), L("android/core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt", 42, 64),
                     L("android/feature/settings/src/main/res/xml/rova_data_export_paths.xml", 1, 4)],
        symbol=["shareExport", "DataCleanup.onSignedOut", "DataCleanup.onAccountDeleted"],
        expectedBehaviour="Account deletion and logout remove locally stored personal data, including exported copies "
        "the app wrote itself.",
        observedBehaviour="shareExport writes the full JSON export (profile with email, footprints with reviews, "
        "creator handles, support subjects) to cacheDir/exports/rova-data-export.json (PrivacyScreen.kt:264-268) and "
        "never deletes it. DataCleanup clears the Room cache, wishlist, notifications, indexes, preferences and offline "
        "maps but not cacheDir/exports. The file is app-private and only exposed through the share intent's temporary "
        "grant; Android may evict cache files under storage pressure.",
        rootCause="Export file lifecycle is not part of the session cleanup set.",
        userImpact="A deleted account's personal data remains on the device until the OS evicts the cache.",
        technicalImpact="Account deletion promise is incomplete on the device.",
        dataIntegrityImpact="NONE",
        dependencies=[],
        recommendedResolution="Delete cacheDir/exports in DataCleanup for every session end, and overwrite/delete the "
        "file after the share sheet returns.",
        recommendedOwner="android",
        regressionTests=["DataCleanup test: exports directory is empty after logout and account deletion"],
        acceptanceCriteria=["No rova-data-export.json after logout or deletion"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4511",
        title="When the database is unavailable the API answers 500 internal_error with no Retry-After, indistinguishable from a bug",
        affectedFeature=["FEAT-2008", "FEAT-005", "FEAT-2003"],
        affectedJourney=["S17-21"],
        layer=["backend-api", "infrastructure"],
        severity="P3",
        confidence="CONFIRMED",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L("backend/app/core/db.py", 71, 78), L("backend/app/core/errors.py", 109, 112),
                     L("backend/app/main.py", 103, 110)],
        symbol=["get_session", "_unhandled", "readyz"],
        expectedBehaviour="A dependency outage returns 503 with a stable code (for example database_unavailable) and "
        "Retry-After, so clients and monitoring can tell outages from defects.",
        observedBehaviour="TEST-4512 (database pointed at a closed port): GET /me with a valid token, anonymous GET "
        "/destinations/{id} and GET /explore all returned 500 internal_error without X-Request-ID, X-ROVA-Mode or "
        "Retry-After; /readyz returned 503 not_ready; /healthz and /environment returned 200. Android maps 500 to "
        "Server and serves cached copies (CachedReads.kt:193-197), so users see stale content with a retry button, "
        "which is acceptable.",
        rootCause="Connection errors propagate to the generic exception handler.",
        userImpact="Minor: same generic error as for bugs; no wait hint.",
        technicalImpact="Outage alerts and error-rate alerts cannot be separated; /healthz stays 200 during a DB outage "
        "(liveness vs readiness is correct, but the load balancer must use /readyz).",
        dependencies=["TEST-4512", "FINDING-1013"],
        recommendedResolution="Map SQLAlchemy OperationalError/connection errors (and pool timeouts) to 503 "
        "database_unavailable with Retry-After; make sure the deployment health check uses /readyz.",
        recommendedOwner="backend",
        regressionTests=["Backend test: DB connection refused returns 503 database_unavailable with Retry-After"],
        acceptanceCriteria=["DB outage responses are 503 and carry X-Request-ID"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4512",
        title="Malformed bodies and captive-portal redirects hide valid cached content behind a generic error",
        affectedFeature=["FEAT-2008", "FEAT-005", "FEAT-012", "FEAT-006"],
        affectedJourney=["S17-21"],
        layer=["android-network", "android-data"],
        severity="P3",
        confidence="MEDIUM CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(SAFE, 66, 78), L(CACHE, 193, 197), L(CLIENTS, 44, 46)],
        symbol=["guarded", "isServableFromCache", "RovaHttpClients.base"],
        expectedBehaviour="On hotel or airport Wi-Fi that intercepts HTTPS with a login page, or when a proxy returns a "
        "non-JSON 200, screens keep showing cached content with an offline/stale banner.",
        observedBehaviour="Undecodable success bodies end as RovaError.Unknown (SafeApiCall.kt guarded, catch "
        "Exception) and redirects are not followed (followRedirects(false), RovaHttpClients.kt:45), so a 3xx becomes "
        "Server(3xx). isServableFromCache accepts only Offline, RateLimited and Server with status >= 500 "
        "(CachedReads.kt:193-197), so both cases show the generic error state instead of the cached copy. Captive "
        "portals that break TLS fail as IOException and are served from cache correctly. Static only.",
        rootCause="Cache fallback is keyed on a narrow set of error types.",
        userImpact="Travellers on intercepting networks see errors even where ROVA has valid saved data.",
        technicalImpact="NONE",
        dependencies=[],
        recommendedResolution="Treat Unknown (decode failure of a non-JSON body) and 3xx from the API host as "
        "servable from cache, with the offline banner.",
        recommendedOwner="android",
        regressionTests=["CachedReads test: HTML 200 and 302 fall back to the cached copy"],
        acceptanceCriteria=["Cached Explore is shown when the network returns an HTML login page"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4513",
        title="An Idempotency-Key whose first request was interrupted keeps answering 409 for up to 48 hours",
        affectedFeature=["FEAT-010", "FEAT-009", "FEAT-018", "FEAT-019"],
        affectedJourney=["S17-21"],
        layer=["backend-api", "android-logic"],
        severity="P3",
        confidence="HIGH CONFIDENCE",
        verificationStatus="RUNTIME VERIFIED",
        lineNumbers=[L(IDEM, 48, 71), L(IDEM, 94, 98), L("backend/app/workers/tasks.py", 112), L(FP_VM, 493)],
        symbol=["run_idempotent", "cleanup idempotency_keys"],
        expectedBehaviour="A key whose first attempt never finished becomes usable again after a short timeout.",
        observedBehaviour="TEST-4508: an idempotency_keys row with status_code NULL (what a process killed mid-request "
        "leaves; the in-process except blocks at idempotency.py:94-98 cannot run) made two retries return 409 "
        "idempotency_in_progress with no Retry-After. Rows are removed only by the 48-hour cleanup "
        "(tasks.py:112). Android keeps the key until success or an edit (FootprintViewModels.kt:493, "
        "HelpSupportViewModel uses SavedState), so the user sees 'The original request is still being processed.' "
        "until they change something, after which a new key is used.",
        rootCause="No expiry for in-progress keys.",
        userImpact="Rare: a submission may be blocked until the user edits it (then FINDING-4505 duplicate risk).",
        technicalImpact="NONE",
        dependencies=["TEST-4508", "FINDING-4505"],
        recommendedResolution="Treat in-progress rows older than a few minutes as abandoned (delete and re-run) and "
        "send Retry-After on 409.",
        recommendedOwner="backend",
        regressionTests=["Backend test: stale in-progress key older than the timeout is re-executed"],
        acceptanceCriteria=["Retry with an abandoned key succeeds after the timeout"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4514",
        title="OkHttp connection-failure retry can resend non-idempotent POSTs such as token refresh and account deletion",
        affectedFeature=["FEAT-2003", "FEAT-2004"],
        affectedJourney=["S17-22", "S17-21"],
        layer=["android-network"],
        severity="P3",
        confidence="MEDIUM CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(CLIENTS, 44), L(CLIENTS, 78, 80), L("backend/app/domains/auth/service.py", 95, 108)],
        symbol=["RovaHttpClients.base", "retryOnConnectionFailure", "rotate_refresh"],
        expectedBehaviour="Requests that are not safe to repeat (single-use refresh, account deletion, consent "
        "changes, reactions) are sent once per user action unless protected by an Idempotency-Key.",
        observedBehaviour="The base client enables retryOnConnectionFailure(true) (RovaHttpClients.kt:44) and the auth "
        "client inherits it. By OkHttp's documented behaviour (library source not inspected here) a request whose "
        "connection fails after it was written can be retried transparently when the body is replayable, as Retrofit "
        "bodies are. A replayed /auth/refresh is treated as token theft: the session is revoked "
        "(auth/service.py:95-108, FINDING-1019, TEST-1021). A replayed /me/delete hits FINDING-4504.",
        rootCause="Transport-level retry is enabled globally without exempting single-use operations.",
        userImpact="Occasional unexpected sign-outs on unstable mobile networks.",
        technicalImpact="Adds a second, invisible source of refresh-token reuse.",
        dependencies=["FINDING-1019", "FINDING-4504"],
        recommendedResolution="Disable retryOnConnectionFailure on the auth client (or for POSTs without an "
        "Idempotency-Key), and give the backend a short reuse grace window for the immediately previous refresh token "
        "(FINDING-1019).",
        recommendedOwner="android",
        regressionTests=["MockWebServer test: connection reset after request body causes no second /auth/refresh"],
        acceptanceCriteria=["At most one /auth/refresh per rotation under induced connection resets"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4515",
        title="Settings calls crowd contribution 'anonymous' although contribution records are keyed to the account",
        affectedFeature=["FEAT-017", "FEAT-2007"],
        affectedJourney=[],
        layer=["android-ui", "docs"],
        severity="P3",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(SET_STR, 44), L(SET_STR, 95), L("backend/app/domains/users/location.py", 144, 176)],
        symbol=["privacy_consent_location_hint", "purge_presence", "purge_retained_observations"],
        expectedBehaviour="Consent wording matches the processing: records keyed by an HMAC of the user id are "
        "pseudonymous, not anonymous.",
        observedBehaviour="privacy_consent_location_hint says 'Share anonymous location samples to help estimate "
        "crowds' (strings.xml:44). Presence and observation records are keyed with keyed_hash(secret, user_id, ...) "
        "so the server can find and delete one account's records (location.py:144-176); the venue dialog itself says "
        "'linked to your account through a coded identifier' (strings.xml:95).",
        rootCause="Wording not aligned with the implemented pseudonymisation.",
        userImpact="Users are told data is anonymous when it is pseudonymous for 45 min to 48 h.",
        technicalImpact="Legal-review risk for consent wording.",
        dependencies=["FINDING-4500"],
        recommendedResolution="Replace 'anonymous' with accurate wording approved with the disclosure text "
        "(for example 'linked to a coded identifier, deleted within 48 hours').",
        recommendedOwner="product-owner",
        regressionTests=["String review checklist for consent texts"],
        acceptanceCriteria=["All consent texts are approved by the owner/legal and match the data flow"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
    F(
        id="FINDING-4516",
        title="Queued offline wishlist changes are deleted, unsent, when the user logs out or the session expires",
        affectedFeature=["FEAT-015", "FEAT-2003", "FEAT-2008"],
        affectedJourney=["S17-13", "S17-21", "S17-22"],
        layer=["android-data"],
        severity="P3",
        confidence="HIGH CONFIDENCE",
        verificationStatus="STATICALLY VERIFIED",
        lineNumbers=[L(SESS, 160, 175), L("android/core/data/src/main/kotlin/com/rova/core/data/cleanup/DataCleanup.kt", 42, 49),
                     L("android/core/database/src/main/kotlin/com/rova/core/database/CacheDatabaseCleaner.kt", 19, 27)],
        symbol=["DefaultSessionRepository.logout", "DataCleanup.onSignedOut", "RoomCacheDatabaseCleaner.clearAll"],
        expectedBehaviour="Saves made offline are sent before logout, or the user is told that unsynced changes will be "
        "lost.",
        observedBehaviour="logout() calls POST /auth/logout with a bounded wait and then always clears the session "
        "(DefaultSessionRepository.kt:160-175); the cleanup deletes pendingMutationDao rows "
        "(CacheDatabaseCleaner.kt:23) without a sync attempt. The same cleanup runs on SESSION_EXPIRED, including "
        "the FINDING-1019/FINDING-4514 sign-outs. No warning is shown.",
        rootCause="Session-end cleanup does not flush or warn about pending mutations.",
        userImpact="Destinations saved while offline disappear after logout or an unexpected sign-out.",
        technicalImpact="NONE",
        dataIntegrityImpact="Loss of user-intended wishlist changes.",
        dependencies=["FINDING-1019", "FINDING-4514"],
        recommendedResolution="On logout, attempt a bounded sync first and warn when pending mutations remain; on "
        "expiry, keep pending rows keyed to the account and replay after the same account signs in again.",
        recommendedOwner="android",
        regressionTests=["Android test: logout with pending wishlist mutation triggers sync or warning"],
        acceptanceCriteria=["No silent loss of queued wishlist changes on logout"],
        complexity="S",
        blocksSeeding=False,
        blocksIntegration=False,
        blocksLaunch=False,
    ),
]

OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps({"agent": "I", "snapshotSha": SHA, "findings": findings}, indent=2) + "\n")
print(len(findings), "findings ->", OUT)
from collections import Counter

print(Counter(x["severity"] for x in findings))
