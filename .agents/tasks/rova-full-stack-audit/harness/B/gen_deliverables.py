"""Agent B: build API_INVENTORY.{json,md}, ACTUAL_DATA_CONTRACTS.json, BACKEND_FINDINGS.json, NEW_IDS.json and
tests/B.json from the route dump, OpenAPI dump, captured responses and hand annotations below."""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from pathlib import Path

WT = Path(__file__).resolve().parents[5]
TMP = WT / ".agents/tasks/rova-full-stack-audit"
AUD = WT / "docs/audit/full-stack-integration/02-backend"
SHA = "21b66d148f5c474e3d59be78e90ea65ceed542bf"
AUD.mkdir(parents=True, exist_ok=True)

routes = [r for r in json.loads((TMP / "B/routes.json").read_text()) if "source" in r]
plain = [r for r in json.loads((TMP / "B/routes.json").read_text()) if "source" not in r]
oas = json.loads((TMP / "B/openapi.json").read_text())
captured = json.loads((TMP / "B/captured.json").read_text())

# --- hand annotations ---------------------------------------------------------------------------------------------
# feature, classification, authz, db, providers, cache, pagination, ratelimit, sideEffects, extraErrors, notes
A: dict[str, tuple] = {}


def a(key, feat, cls, db, side="none", errs=(), cache="none", page="none", rl="none", prov=(), authz=None, notes=""):
    A[key] = (feat, cls, db, side, list(errs), cache, page, rl, list(prov), authz, notes)


L = "implemented+registered"
ADM = "admin"
CUR = "cursor (base64 JSON); "
BROKEN = "page 2 returns 500 (FINDING-1000)"

a("GET /environment", "FEAT-001", L, [], notes="Reports mode, contract version and demo accounts.")
a("POST /auth/demo", "FEAT-003", "dev-only", ["auth_identities", "auth_sessions", "refresh_tokens"],
  "creates session", ["404 demo_mode_disabled", "404 not_found", "429 rate_limited"], rl="30/60s per IP",
  notes="Demo mode only; 404 in live.")
a("POST /auth/google", "FEAT-003", L, ["used_id_tokens", "users", "auth_identities", "user_preferences", "auth_sessions"],
  "consumes ID token; creates user on first sign-in; creates session",
  ["401 invalid_id_token/id_token_expired/id_token_replayed", "429 rate_limited", "503 google_sign_in_not_configured",
   "503 identity_provider_unavailable", "503 session_signing_not_configured"],
  rl="20/60s per IP", prov=["Google JWKS"])
a("POST /auth/refresh", "FEAT-003", L, ["refresh_tokens", "auth_sessions", "users", "audit_events"],
  "rotates refresh token; reuse revokes the session",
  ["401 invalid_refresh_token/session_revoked/refresh_token_reused/account_suspended", "429 rate_limited"],
  rl="60/60s per IP", notes="FINDING-1019.")
a("POST /auth/logout", "FEAT-017", L, ["auth_sessions", "push_tokens"], "revokes session; invalidates push token",
  ["401"])
a("GET /me", "FEAT-014", L, ["users", "auth_identities", "user_roles", "user_preferences", "user_consents", "creators"],
  "creates preferences row if missing", ["401", "403 account_suspended"])
a("PATCH /me", "FEAT-014", L, ["users"], "updates display_name / onboarding_completed_at only", ["401"],
  notes="No avatar, bio or username fields (FINDING-1015).")
a("GET /me/preferences", "FEAT-017", L, ["user_preferences"], "creates row if missing", ["401"])
a("PATCH /me/preferences", "FEAT-017", L, ["user_preferences"], "updates theme/appearance/locale/unit", ["401"],
  notes="locale and distance_unit are stored only; the server always returns metres.")
a("PUT /me/consents/{purpose}", "FEAT-017", L,
  ["user_consents", "footprints", "local_awareness_reports", "crowd_alert_subscriptions", "notification_preferences",
   "audit_events"], "revocation: footprints private, tips removed, alerts deleted, push disabled", ["401"],
  notes="Uploaded photos stay publicly served (FINDING-1008).")
a("GET /me/export", "FEAT-017", L, ["all user tables"], "none", ["401"],
  notes="Omits reward orders and uploads (FINDING-1009).")
a("POST /me/delete", "FEAT-017", L, ["users (cascade)", "venue_presence", "presence_events", "crowd_observations",
   "media_uploads", "local files"], "hard delete; removes photo files", ["401"])
a("GET /me/location-authorization", "FEAT-004", L, ["user_consents"], errs=["401"])
a("PUT /me/location-authorization", "FEAT-004", L,
  ["user_consents", "audit_events", "crowd_observations", "venue_presence", "presence_events"],
  "grant/revoke; revocation purges observations and presence",
  ["401", "422 disclosure_version_outdated", "503 location_disclosure_not_configured"])
a("GET /explore", "FEAT-005", L,
  ["destinations", "places", "wishlist_items", "footprints", "destination_photos", "data_sources",
   "crowd_conditions", "besttime_venue_mappings", "besttime_venues", "user_preferences", "entitlements"],
  "creates preferences row for signed-in callers", ["404 place not found", "422 location_required"],
  cache="freshness.max_age_seconds=300 (client-side)", notes="Sections capped at `limit`; no pagination; nearest 200 rows considered.")
a("GET /explore/hidden-gems", "FEAT-011", L, ["destinations", "destination_photos", "crowd_conditions"],
  errs=["403 plus_required", "422 location_required", "500 on malformed cursor"], cache="max_age 300",
  page=CUR + "distance+id", authz="Plus entitlement", notes="Hidden Gems: under development (deferred).")
a("GET /destinations", "FEAT-012", L, ["destinations", "destination_categories", "destination_photos",
   "places", "crowd_conditions", "besttime_*"], errs=["400 invalid_cursor", "422 location_required/validation_failed",
   "500 on non-numeric cursor"], cache="max_age 300", page=CUR + "distance+id",
  notes="Point or bbox (<=4 deg2) mode; category filter; no other sort.")
a("GET /geofences", "FEAT-006", L, ["destinations", "data_sources"], errs=["422", "429 rate_limited"],
  cache="ETag + Cache-Control public max-age=86400; in-process 32 MB cell cache", rl="600/h per IP",
  notes="Returns 304 on If-None-Match; gzip.")
a("GET /destinations/{destination_id}/boundary", "FEAT-012", L, ["destinations", "data_sources"], errs=["404"],
  notes="detail=full returns unbounded geometry.")
a("GET /destinations/{destination_id}", "FEAT-012", L,
  ["destinations", "destination_photos", "destination_osm_refs", "destination_categories", "wishlist_items",
   "crowd_conditions", "besttime_*", "data_sources"], errs=["404"],
  notes="distance_m always null; related[].distance_m is from this destination (FINDING-1029).")
a("GET /search", "FEAT-008", L, ["places", "destinations (pg_trgm)"], errs=["400 invalid_cursor (>200)",
   "422 validation_failed", "500 on cursor without 'o'"], page=CUR + "offset (max 200)",
  notes="Pages can repeat/skip results (FINDING-1012).")
a("GET /local-awareness", "FEAT-009", L, ["local_awareness_reports", "local_awareness_categories", "places",
   "media_uploads", "entitlements"], errs=["404 place", "422 unknown_category/location_required/invalid_cursor"],
  cache="max_age 120", page=CUR + "created_at+id", notes="Free callers: 5 newest in area, before category filter.")
a("POST /local-awareness", "FEAT-009", L, ["local_awareness_reports", "user_consents", "media_uploads", "places",
   "idempotency_keys"], "creates tip (30-day validity)",
  ["403 consent_required", "404 place/photo", "422 location_not_verified/unknown_category/photo_*",
   "409 idempotency_in_progress", "429 rate_limited", "500 unknown destination_id (FINDING-1014)"],
  rl="10/day per user", notes="Idempotency-Key supported.")
for m, p in (("PUT", "/local-awareness/{report_id}/vote"), ("DELETE", "/local-awareness/{report_id}/vote")):
    a(f"{m} {p}", "FEAT-009", L, ["local_awareness_votes", "local_awareness_reports"], "updates vote counts",
      ["403 cannot_vote_own", "404"])
a("POST /local-awareness/{report_id}/flags", "FEAT-009", L, ["local_awareness_flags", "local_awareness_reports",
   "media_uploads"], "3 flags hide; photo flag hides photo", ["404"])
a("DELETE /local-awareness/{report_id}", "FEAT-009", L, ["local_awareness_reports"], "deletes own tip",
  ["404"], notes="Attached photo row and public URL remain (FINDING-1008).")
a("POST /crowds/observations", "FEAT-006", "deprecated", ["crowd_observations"], "stores hashed window records",
  ["403 location_authorization_required", "429", "503 coordinate_observations_not_configured"],
  rl="60/h per user", notes="Disabled by default.")
a("POST /crowds/presence", "FEAT-006", L, ["venue_presence", "presence_events", "destinations", "user_consents"],
  "upserts one presence record", ["403 location_authorization_required/age_confirmation_required", "404",
   "409 boundary_version_mismatch", "422 venue_not_eligible/observation_time_invalid", "429",
   "503 crowd_contributions_not_configured"], rl="30/h per user", notes="Never feeds crowd_conditions.")
a("GET /crowds/presence", "FEAT-006", "static-response-by-default", ["venue_presence"], errs=["429"],
  rl="120/h per IP", notes="Returns display_disabled unless ROVA_PRESENCE_PUBLIC_ENABLED (default false).")
a("GET /crowds/conditions", "FEAT-006", L, ["crowd_conditions", "besttime_*"],
  "fetch=demand may make a paid BestTime call and write ledger/cache rows",
  ["404 (demand only)", "422 demand_requires_single_destination/validation_failed", "429"],
  cache="max_age 120; BestTime shared DB cache until end of local hour", prov=["BestTime (fetch=demand)"],
  rl="paid triggers: 30/day per user, 30/h per IP", notes="Anonymous demand allowed (FINDING-1010). Unknown ids return 'unavailable'; bbox truncated at 500 silently.")
a("GET /crowds/typical-week", "FEAT-006", "depends-on-unavailable-service", ["besttime_*", "destinations"],
  "fetch=demand may make paid calls", ["404"], cache="BestTime week cached 7-14 days", prov=["BestTime"],
  notes="status=unavailable unless BestTime is enabled and the venue is mapped.")
a("GET /crowds/heatmap", "FEAT-012", L, ["crowd_conditions", "besttime_*", "destinations"], errs=["422 bbox"],
  cache="max_age 120", notes="Cache only; 1000-row cap without truncation flag.")
a("GET /crowds/predictions", "FEAT-006", "depends-on-unavailable-service", ["prediction_models", "crowd_predictions"],
  errs=["403 plus_required", "404"], authz="Plus entitlement",
  notes="Always unavailable in default live config (FINDING-1003).")
a("GET /quiet-nearby", "FEAT-006", L, ["destinations", "crowd_conditions", "besttime_*", "destination_photos",
   "user_preferences"], "fetch=demand may make paid calls (<=12 credits/origin/hour)",
  ["404", "422 location_required"], cache="max_age 120", prov=["BestTime (fetch=demand)"],
  notes="No pagination (limit<=30).")
a("GET /crowd-alerts", "FEAT-016", L, ["crowd_alert_subscriptions", "destinations"], errs=["401"])
a("POST /crowd-alerts", "FEAT-016", L, ["crowd_alert_subscriptions", "notification_preferences", "user_consents"],
  "upserts subscription; turns crowd_alerts preference on",
  ["403 consent_required", "404", "409 alert_limit_reached"], notes="Alerts never fire from BestTime data (FINDING-1005).")
a("DELETE /crowd-alerts/{alert_id}", "FEAT-016", L, ["crowd_alert_subscriptions"], "deletes", ["404"])
a("POST /ingest/crowd-readings", "FEAT-006", "internal", ["crowd_source_readings", "service_api_keys"],
  "stores readings", ["401 service_key_required/invalid_service_key", "403 scope_required/source_not_bound"],
  authz="service key scope ingest:crowd", notes="No way to create a service key except SQL (FINDING-1017).")
a("GET /maps/regions", "FEAT-007", L, ["map_regions", "map_packages", "map_package_assets"],
  errs=["400", "422"], page=CUR + "name+id")
a("GET /maps/regions/{region_id}", "FEAT-007", L, ["map_regions", "map_packages", "data_sources"], errs=["404"])
a("GET /maps/regions/{region_id}/manifest", "FEAT-007", L, ["map_packages", "map_package_assets"],
  errs=["404 not_found/package_not_available", "403 plus_required", "503 *_not_configured"],
  prov=["local storage or S3/R2 presign"], notes="Signed URLs expire (default 3600 s).")
a("GET /maps/terrain/manifest", "FEAT-013", L, ["map_packages"], errs=["403 plus_required", "404"],
  authz="Plus entitlement")
a("GET /maps/files/{token}", "FEAT-007", L, [], errs=["403 invalid_download_token/download_link_expired", "404"],
  cache="private max-age=3600; HTTP Range", authz="HMAC token in path", notes="local storage backend only.")
a("GET /wishlist", "FEAT-015", L, ["wishlist_items", "destinations", "destination_photos", "crowd_conditions"],
  errs=["400 invalid_cursor", "500 on page 2 (FINDING-1000)"], page=CUR + "updated_at+id; " + BROKEN,
  notes="`since` delta sync with tombstones; inactive destination -> destination null (FINDING-1028).")
a("PUT /wishlist/{destination_id}", "FEAT-015", L, ["wishlist_items"], "idempotent save", ["404"])
a("DELETE /wishlist/{destination_id}", "FEAT-015", L, ["wishlist_items"], "soft delete (tombstone)", ["401"])
a("POST /footprints", "FEAT-010", L, ["footprints", "destinations", "media_uploads", "points_ledger", "creators",
   "idempotency_keys"], "creates footprint; awards creator point",
  ["403 consent_required", "404", "409 idempotency_in_progress", "422 location_not_verified/photo_*/idempotency_key_reused"],
  notes="Verification ignores venue polygon (FINDING-1007).")
a("GET /footprints", "FEAT-010", L, ["footprints", "destinations", "points_ledger", "media_uploads"],
  errs=["500 if any visited destination is inactive (FINDING-1001)", "500 on page 2 (FINDING-1000)"],
  page=CUR + "created_at+id; " + BROKEN)
a("PATCH /footprints/{footprint_id}", "FEAT-010", L, ["footprints", "media_uploads"], "updates",
  ["403 consent_required", "404", "422 location_not_verified"])
a("DELETE /footprints/{footprint_id}", "FEAT-010", L, ["footprints", "points_ledger"], "deletes; reverses point",
  ["404"], notes="Photo remains publicly served (FINDING-1008).")
a("GET /footprints/community", "FEAT-010", L, ["footprints", "destinations", "footprint_reactions", "media_uploads"],
  errs=["404 place", "422 location_required", "500 on non-integer cursor"], cache="max_age 120",
  page=CUR + "offset", notes="Anonymous (no author).")
a("GET /footprints/community/summary", "FEAT-010", L, ["footprints"], errs=[],
  notes="Suppressed below 3 distinct users.")
for m in ("PUT", "DELETE"):
    a(f"{m} /footprints/{{footprint_id}}/reactions/{{kind}}", "FEAT-010", L, ["footprint_reactions", "footprints"],
      "updates counts", ["403 cannot_react_own", "404"])
a("POST /footprints/{footprint_id}/flags", "FEAT-010", L, ["footprint_flags", "footprints", "media_uploads"],
  "3 flags hide", ["404"])
a("POST /media", "FEAT-010", L, ["media_uploads", "local disk"], "re-encodes and stores photo (pending review)",
  ["413 file_too_large", "415 unsupported_media_type", "422 invalid_dimensions", "429 rate_limited"],
  rl="20/day per user", notes="Stored on local disk regardless of storage backend (FINDING-1016).")
a("GET /media/{media_id}", "FEAT-010", L, ["media_uploads"], errs=["404"], cache="public max-age=86400 once approved",
  notes="Pending: owner only.")
a("GET /notifications", "FEAT-016", L, ["notifications"], errs=["500 on page 2 (FINDING-1000)"],
  page=CUR + "created_at+id; " + BROKEN)
a("POST /notifications/{notification_id}/read", "FEAT-016", L, ["notifications"], "marks read", ["404"])
a("POST /notifications/read-all", "FEAT-016", L, ["notifications"], "marks all read")
a("GET /notifications/preferences", "FEAT-016", L, ["notification_preferences"], "creates row if missing")
a("PATCH /notifications/preferences", "FEAT-016", L, ["notification_preferences"], "updates",
  notes="community_activity and subscription_updates have no producers (FINDING-1027).")
a("PUT /devices/push-token", "FEAT-016", L, ["push_tokens"], "binds token to session", prov=["FCM (worker)"])
a("DELETE /devices/push-token", "FEAT-016", L, ["push_tokens"], "invalidates token", notes="DELETE with JSON body.")
a("GET /support/contact", "FEAT-018", L, [], notes="Values from configuration; null until set.")
a("POST /support", "FEAT-018", L, ["support_requests", "idempotency_keys"], "stores request (no email sent)",
  ["422", "429"], rl="10/h per IP; 5/h per user", notes="No admin endpoint reads support requests (FINDING-1017).")
a("GET /plans", "FEAT-019", L, ["plans", "plan_provider_products", "users"],
  notes="Without `market` signed-in users get INTL (users.market is never written).")
a("GET /entitlements", "FEAT-020", L, ["entitlements", "purchases", "plans"], errs=["503 *_not_configured"])
a("GET /entitlements/keys", "FEAT-020", L, [], notes="Empty key list until a signing key is configured.")
a("POST /billing/verify", "FEAT-019", "depends-on-unavailable-service",
  ["purchases", "entitlements", "billing_events", "plan_provider_products", "referral_attributions",
   "points_ledger", "idempotency_keys"], "grants entitlement; acknowledges/consumes purchase",
  ["403 demo_provider_disabled/purchase_account_mismatch", "409 purchase_belongs_to_another_account",
   "422 purchase_not_found/unknown_product/product_mismatch/trip_pass_duration_invalid", "429",
   "503 billing_provider_not_configured/billing_products_not_configured/billing_provider_unavailable"],
  rl="30/h per user", prov=["Google Play Developer API"], notes="Play not configured (B-02).")
a("POST /billing/webhooks/{provider}", "FEAT-020", "internal", ["billing_events", "purchases", "entitlements"],
  "applies provider state", ["400 invalid_payload/unknown_package", "401 invalid_webhook_signature", "404",
   "503 billing_webhook_not_configured"], authz="Pub/Sub OIDC token", prov=["Google Play", "Google Pub/Sub"])
a("GET /creators/rewards/catalogue", "FEAT-010", L, ["reward_catalogue", "reward_orders", "entitlements",
   "points_ledger"], notes="bag/book/hotel disabled by migration data.")
a("POST /creators/rewards/orders", "FEAT-010", L, ["reward_orders", "reward_events", "points_ledger",
   "entitlements", "reward_catalogue"], "debits points; may grant Plus",
  ["404", "409 key_reused/reward_changed/insufficient_points/duplicate_reservation", "413 book_too_large",
   "422 invalid_shipping/invalid_layout/invalid_photo"], notes="Idempotency-Key (UUID) required.")
a("GET /creators/me", "FEAT-021", L, ["creators", "creator_applications", "creator_programme", "entitlements"])
a("POST /creators/applications", "FEAT-021", L, ["creator_applications", "creator_programme", "idempotency_keys"],
  "creates application", ["409 application_exists", "422 terms_version_mismatch",
   "503 creator_terms_not_published"], notes="503 in live until terms published (B-17).")
a("GET /creators/applications", "FEAT-021", L, ["creator_applications"])
a("POST /creators/applications/{application_id}/withdraw", "FEAT-021", L, ["creator_applications"], "withdraws",
  ["404", "409 application_not_pending"])
a("POST /creators/referrals", "FEAT-021", L, ["referral_attributions", "creators", "purchases"],
  "attributes account to creator", ["404 invalid_referral_code", "409 referral_already_applied",
   "422 self_referral/creators_cannot_be_referred/referral_window_closed/already_subscribed", "429"],
  rl="5/day per user")
a("GET /creators/referrals", "FEAT-021", L, ["referral_attributions", "entitlements"],
  errs=["403 not_a_creator", "500 on page 2 (FINDING-1000)"], page=CUR + "attributed_at+id; " + BROKEN,
  authz="approved creator")
a("GET /creators/rewards", "FEAT-010", L, ["points_ledger", "creators", "creator_reward_eligibility"],
  page=CUR + "ledger id")
a("GET /healthz", "FEAT-001", "internal", [], notes="Not in OpenAPI.")
a("GET /readyz", "FEAT-001", "internal", ["alembic_version"], errs=["503 not_ready"], notes="Not in OpenAPI.")

ADMIN = {
    "GET /internal/admin/rewards/orders/{order_id}/production": ("FEAT-010", ["reward_orders", "reward_events"], "logs access"),
    "PATCH /internal/admin/rewards/orders/{order_id}": ("FEAT-010", ["reward_orders", "points_ledger"], "advances fulfilment; reverses points"),
    "GET /internal/admin/creators/applications": ("FEAT-021", ["creator_applications"], "none"),
    "POST /internal/admin/creators/applications/{application_id}/approve": ("FEAT-021", ["creators", "entitlements", "notifications", "audit_events"], "creates creator + Plus grant"),
    "POST /internal/admin/creators/applications/{application_id}/reject": ("FEAT-021", ["creator_applications", "audit_events"], "rejects (no notification)"),
    "POST /internal/admin/creators/{creator_id}/end": ("FEAT-021", ["creators", "entitlements", "audit_events"], "suspends/revokes"),
    "PATCH /internal/admin/creators/programme": ("FEAT-021", ["creator_programme", "audit_events"], "sets terms/capacity"),
    "GET /internal/admin/creators/rewards": ("FEAT-021", ["creator_reward_eligibility"], "none"),
    "POST /internal/admin/creators/rewards/{eligibility_id}/review": ("FEAT-021", ["creator_reward_eligibility"], "records decision"),
    "GET /internal/admin/abuse/referrals": ("FEAT-021", ["referral_attributions"], "none"),
    "GET /internal/admin/abuse/local-awareness": ("FEAT-009", ["local_awareness_reports"], "none"),
    "POST /internal/admin/abuse/local-awareness/{report_id}": ("FEAT-009", ["local_awareness_reports", "audit_events"], "restore/remove"),
    "PATCH /internal/admin/destinations/{destination_id}": ("FEAT-012", ["destinations", "audit_events"], "curate Hidden Gem / deactivate"),
    "GET /internal/admin/destinations/integrity": ("FEAT-012", ["destinations", "destination_photos"], "none"),
    "GET /internal/admin/providers": ("FEAT-012", ["data_sources"], "none"),
    "POST /internal/admin/billing/plan-products": ("FEAT-019", ["plan_provider_products"], "maps SKU"),
    "GET /internal/admin/billing/reconciliation": ("FEAT-020", ["purchases", "billing_events", "entitlements"], "none"),
    "POST /internal/admin/billing/reconcile": ("FEAT-020", ["jobs"], "enqueues job"),
    "POST /internal/admin/entitlements/grant": ("FEAT-020", ["entitlements", "audit_events"], "grants Plus"),
    "POST /internal/admin/data-sources": ("FEAT-012", ["data_sources"], "upserts source"),
    "POST /internal/admin/maps/regions": ("FEAT-007", ["map_regions"], "creates region"),
    "POST /internal/admin/maps/packages": ("FEAT-007", ["map_packages", "map_package_assets"], "registers package"),
    "POST /internal/admin/maps/packages/{package_id}/publish": ("FEAT-007", ["map_packages"], "publishes"),
    "POST /internal/admin/ingestion/wikidata": ("FEAT-012", ["jobs"], "enqueues Wikidata import (network, disabled by default)"),
    "GET /internal/admin/media": ("FEAT-010", ["media_uploads"], "none"),
    "GET /internal/admin/media/{media_id}/file": ("FEAT-010", ["media_uploads"], "none"),
    "POST /internal/admin/media/{media_id}": ("FEAT-010", ["media_uploads", "audit_events"], "approve/reject/remove"),
    "GET /internal/admin/abuse/footprints": ("FEAT-010", ["footprints"], "none"),
    "POST /internal/admin/abuse/footprints/{footprint_id}": ("FEAT-010", ["footprints", "audit_events"], "restore/remove"),
    "GET /internal/admin/diagnostics": ("FEAT-001", ["jobs", "alembic_version"], "none"),
    "GET /internal/admin/besttime/usage": ("FEAT-006", ["besttime_*"], "none"),
    "POST /internal/admin/besttime/reconcile": ("FEAT-006", ["besttime_balance_snapshots"], "calls BestTime key status (free)"),
}
for k, (feat, db, side) in ADMIN.items():
    errs = ["401", "403", "404/409/422 as applicable"]
    extra = ""
    if "destinations/{destination_id}" in k or "entitlements/grant" in k:
        extra = "500 on null flag / unknown user (FINDING-1014)."
    a(k, feat, ADM, db, side, errs, notes=extra,
      prov=["BestTime"] if "besttime/reconcile" in k else (["Wikidata", "Wikimedia Commons"] if "wikidata" in k else []))


def authn(route):
    names = [d["name"] for d in route["dependencies"]]
    if "plus_user" in names:
        return "bearer required", "active ROVA Plus entitlement"
    if "admin_user" in names:
        return "bearer required", "role admin"
    if "reviewer_user" in names:
        return "bearer required", "role admin or reviewer"
    if "service_scope.<locals>.dep" in names:
        return "X-Service-Key", "service key scope"
    if "current_user" in names:
        return "bearer required", "any active user (ownership checked per resource)"
    if "optional_user" in names:
        return "bearer optional", "public (token personalises)"
    return "none", "public"


def ref_name(s):
    if not isinstance(s, dict):
        return None
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1]
    if s.get("type") == "array":
        inner = ref_name(s.get("items", {}))
        return f"{inner}[]" if inner else "array"
    for key in ("anyOf", "oneOf", "allOf"):
        for x in s.get(key, []):
            n = ref_name(x)
            if n:
                return n
    return None


schemas = oas["components"]["schemas"]
dto_names = sorted(schemas)
DTO = {n: f"DTO-{1000 + i}" for i, n in enumerate(dto_names)}


def type_of(s):
    if "$ref" in s:
        return s["$ref"].rsplit("/", 1)[-1], False
    if "anyOf" in s:
        opts = [x for x in s["anyOf"] if x.get("type") != "null"]
        nullable = len(opts) != len(s["anyOf"])
        t = " | ".join(type_of(x)[0] for x in opts)
        return t, nullable
    t = s.get("type", "any")
    if t == "array":
        return f"array<{type_of(s.get('items', {}))[0]}>", False
    if t == "object" and "additionalProperties" in s and isinstance(s["additionalProperties"], dict):
        return f"map<string,{type_of(s['additionalProperties'])[0]}>", False
    if "format" in s:
        return f"{t}({s['format']})", False
    return t, False


def enum_of(s):
    if "enum" in s:
        return s["enum"]
    if "const" in s:
        return [s["const"]]
    for x in s.get("anyOf", []) + ([s["items"]] if "items" in s else []):
        e = enum_of(x)
        if e:
            return e
    return None


def flatten(name):
    s = schemas[name]
    req = set(s.get("required", []))
    fields = []
    for fname, fs in s.get("properties", {}).items():
        t, nullable = type_of(fs)
        f = {"name": fname, "type": t, "nullable": nullable, "required": fname in req}
        e = enum_of(fs)
        if e:
            f["enum"] = e
        if "default" in fs:
            f["default"] = fs["default"]
        for c in ("minimum", "maximum", "exclusiveMinimum", "minLength", "maxLength", "pattern", "maxItems", "minItems"):
            for src in [fs] + fs.get("anyOf", []):
                if c in src:
                    f[c] = src[c]
        if fs.get("description"):
            f["description"] = fs["description"]
        fields.append(f)
    out = {"dtoId": DTO[name], "fields": fields}
    if s.get("additionalProperties") is False:
        out["rejectsUnknownFields"] = True
    if "enum" in s:
        out["enum"] = s["enum"]
    return out


def lines(r):
    return {"path": r["source"]["path"], "start": r["source"]["start"], "end": r["source"]["end"]}


order_key = lambda r: (r["source"]["path"], r["source"]["start"])
endpoints = []
contracts = []
idx = 0
for r in routes:
    method = r["methods"][0]
    path = r["path"].replace("/api/v1", "")
    key = f"{method} {path}"
    feat, cls, db, side, errs, cache, page, rl, prov, authz_o, notes = A[key]
    api_id = f"API-{1000 + idx}"
    idx += 1
    op = oas["paths"].get(r["path"], {}).get(method.lower(), {})
    an, az = authn(r)
    az = authz_o or az
    success = [c for c in op.get("responses", {}) if c.startswith("2")] or [str(r["status_code"] or 200)]
    success_schema = None
    for c in success:
        content = op.get("responses", {}).get(c, {}).get("content", {})
        if "application/json" in content:
            success_schema = ref_name(content["application/json"].get("schema", {})) or "untyped object"
        elif content:
            success_schema = ",".join(content)
    if path == "/geofences":
        success_schema = "GeofenceCellResponse (pre-serialized bytes)"
    if r["path"] in ("/healthz", "/readyz"):
        success_schema = "untyped object"
    body_ref = None
    rb = op.get("requestBody", {}).get("content", {})
    for ct, c in rb.items():
        body_ref = {"contentType": ct, "schema": ref_name(c.get("schema", {}))}
    params = [
        {"name": p["name"], "in": p["in"], "required": p.get("required", False),
         "type": type_of(p.get("schema", {}))[0], "enum": enum_of(p.get("schema", {})),
         "default": p.get("schema", {}).get("default"),
         "constraints": {k: v for src in [p.get("schema", {})] + p.get("schema", {}).get("anyOf", [])
                         for k, v in src.items() if k in ("minimum", "maximum", "minLength", "maxLength", "pattern", "maxItems")}}
        for p in op.get("parameters", [])
    ]
    documented = sorted(c for c in op.get("responses", {}) if not c.startswith("2"))
    obs = [e for e in captured if e["method"] == method and (e["route"] == path or e["route"] == r["path"])]
    version = "/api/v1 (contract 0.11.0)" if r["path"].startswith("/api/v1") else "unversioned"
    ep = {
        "id": api_id, "method": method, "path": r["path"], "operationId": op.get("operationId"),
        "featureId": feat, "classification": cls, "registered": True, "inOpenApi": bool(op),
        "deprecated": bool(r.get("deprecated")), "source": lines(r), "version": version,
        "authentication": an, "authorization": az,
        "headers": sorted({p["name"] for p in params if p["in"] == "header"} | ({"Authorization"} if "bearer" in an else set())),
        "params": [p for p in params if p["in"] != "header"],
        "requestBody": body_ref, "successStatus": success, "successSchema": success_schema,
        "documentedErrorStatuses": documented, "errorSchema": "ErrorResponse {code,message,request_id,field_errors}",
        "implementedErrors": errs, "dbDependencies": db, "externalProviders": prov, "cache": cache,
        "pagination": page, "rateLimit": rl, "sideEffects": side, "notes": notes,
        "observedStatuses": sorted({e["status"] for e in obs}),
        "runtimeExercised": bool(obs),
    }
    endpoints.append(ep)
    contracts.append({
        "apiId": api_id, "method": method, "path": r["path"],
        "requestParams": ep["params"], "requestBody": body_ref, "responseSchema": success_schema,
        "observed": [{"note": e["note"], "request": e["request"], "status": e["status"], "headers": e["headers"],
                      "response": e["response"]} for e in obs[:4]],
    })

framework = [{"id": f"API-{1000 + idx + i}", "method": "GET/HEAD", "path": p["path"], "classification": "dev-only" if p["path"].startswith("/docs") else "documentation-only",
              "registered": True, "inOpenApi": False, "notes": "FastAPI built-in" + ("; disabled when environment=production" if p["path"].startswith("/docs") else "")}
             for i, p in enumerate(plain)]

by_cls = Counter(e["classification"] for e in endpoints)
summary = {
    "applicationRoutes": len(endpoints), "openApiOperations": sum(e["inOpenApi"] for e in endpoints),
    "frameworkRoutes": len(framework), "byClassification": dict(by_cls),
    "byAuthentication": dict(Counter(e["authentication"] for e in endpoints)),
    "adminOrReviewer": sum(e["classification"] == "admin" for e in endpoints),
    "implementedButUnregistered": 0, "contractVersion": "0.11.0",
    "runtimeExercised": sum(e["runtimeExercised"] for e in endpoints),
}
(AUD / "API_INVENTORY.json").write_text(json.dumps(
    {"agent": "B", "snapshotSha": SHA, "summary": summary, "endpoints": endpoints, "frameworkRoutes": framework}, indent=1))

(AUD / "ACTUAL_DATA_CONTRACTS.json").write_text(json.dumps({
    "agent": "B", "snapshotSha": SHA,
    "method": "Response schemas from the OpenAPI document generated from the audited app (equal to contracts/openapi.yaml, TEST-1004). "
              "'observed' holds real serialized responses from the audited app against a disposable PostGIS database with "
              "synthetic fixtures (TEST-1007). Arrays are cut to 3 items and strings to 200 characters; tokens, e-mails, "
              "signed URL tokens and keys are redacted.",
    "serialization": {
        "library": "Pydantic v2 via FastAPI response_model; idempotent routes use fastapi.encoders.jsonable_encoder (same output)",
        "naming": "snake_case wire names; no aliases except PubSubMessage messageId/publishTime (webhook input)",
        "nulls": "Optional fields are always present and serialized as null (no exclude_none)",
        "timestamps": "UTC ISO 8601 with 'Z' and up to 6 fractional digits; CommunityFootprint.visited_on is a date (YYYY-MM-DD); "
                      "admin reward listing uses isoformat '+00:00'; TypicalOpening/WeeklyHours use local 'HH:MM'",
        "ids": "UUID strings, except points-ledger ids (LedgerEntry.id), which are integers",
        "money": "integer minor units + ISO 4217",
        "units": "distances in metres (distance_m, radius_m, tolerance_m, area_m2); WGS84 {lat,lon} objects; bbox and admin bounds are [min_lon,min_lat,max_lon,max_lat]",
        "errors": "{code,message,request_id,field_errors[{field,code,message}]|null}; 500 responses lack X-ROVA-Mode/X-Request-Id headers (FINDING-1013)",
    },
    "apis": contracts,
    "dtos": {n: flatten(n) for n in dto_names},
}, indent=1))

# --- API_INVENTORY.md -----------------------------------------------------------------------------------------
md = [
    "# Backend API inventory (Agent B)", "",
    f"Snapshot `{SHA}`. Contract 0.11.0. Full per-endpoint attributes: `API_INVENTORY.json`; field-level schemas and "
    "observed payloads: `ACTUAL_DATA_CONTRACTS.json`.", "",
    "## Counts", "", "| Measure | Count |", "|---|---|",
    f"| Application routes registered | {summary['applicationRoutes']} |",
    f"| Of which in OpenAPI (`/api/v1`) | {summary['openApiOperations']} |",
    "| Unversioned operational probes (`/healthz`, `/readyz`) | 2 |",
    f"| FastAPI built-in routes (openapi.json, docs) | {summary['frameworkRoutes']} |",
    "| Routers implemented but not registered | 0 |",
]
for k, v in sorted(by_cls.items()):
    md.append(f"| Classification: {k} | {v} |")
for k, v in sorted(summary["byAuthentication"].items()):
    md.append(f"| Authentication: {k} | {v} |")
md += ["", f"All {summary['runtimeExercised']} application routes answered a real request in TEST-1007.", "",
       "Method: routes read from the running app object (`fastapi.routing.iter_route_contexts`), OpenAPI generated from "
       "the same app, implementation read in `app/domains/*`.", "",
       "## Classification meanings", "",
       "- **implemented+registered**: working code path, reachable.",
       "- **admin**: role `admin` or `reviewer`; there is no admin UI.",
       "- **internal**: operational or machine-to-machine (health, webhook, service-key ingestion).",
       "- **dev-only**: demo sign-in (404 in live).",
       "- **deprecated**: `POST /crowds/observations` (503 by default).",
       "- **static-response-by-default**: `GET /crowds/presence` returns `display_disabled` with default settings.",
       "- **depends-on-unavailable-service**: needs BestTime, Google Play or contributor history that the default "
       "configuration does not provide.",
       "- Placeholder or documentation-only routes: none found.", "",
       "## Cross-cutting behaviour", "",
       "- **Middleware**: `RequestContextMiddleware` (request id, `X-ROVA-Mode`, security headers, access log without query "
       "strings). CORS only if `ROVA_CORS_ALLOW_ORIGINS` is set.",
       "- **Errors**: one envelope for `ApiError`, validation (422), Starlette HTTP errors and unhandled exceptions (500).",
       "- **Auth**: HS256 access token (15 min) checked against the session row on every request; rotating refresh token (60 days).",
       "- **Idempotency**: `Idempotency-Key` on POST /footprints, /local-awareness, /billing/verify, /creators/applications, "
       "/support; required (UUID) on /creators/rewards/orders.",
       "- **Rate limits**: in-process fixed window (Redis if `ROVA_REDIS_URL`); per-IP limits rely on proxy headers (FINDING-1011).",
       "- **DB sessions**: one async session per request, pool 10 + 10 overflow, `pool_pre_ping`.",
       "- **Lifespan**: `ensure_mode` refuses to start on demo/live mismatch.",
       "- **Workers** (`app.workers.run`): crowd_aggregate 5 min, crowd_alerts 5 min, crowd_purge 1 h, crowd_train 24 h, "
       "billing_reconcile 6 h, entitlement_expire 30 min, creator_rewards 6 h, housekeeping 1 h, besttime_housekeeping 1 h, "
       "besttime_proactive_live 30 min (no-op by default), push_send, ingest_wikidata, demo_crowd_tick (demo).", ""]
groups = defaultdict(list)
for e in endpoints:
    p = e["path"].replace("/api/v1/", "")
    head = "internal/admin" if p.startswith("internal/admin") else p.strip("/").split("/")[0]
    groups[head].append(e)
md.append("## Endpoints")
for g in groups:
    md += ["", f"### {g}", "", "| ID | Method and path | Class | Auth | Success | Pagination / cache | Notes |",
           "|---|---|---|---|---|---|---|"]
    for e in groups[g]:
        auth = {"none": "public", "bearer optional": "optional", "bearer required": "bearer", "X-Service-Key": "service key"}[e["authentication"]]
        if "Plus" in e["authorization"]:
            auth = "Plus"
        elif "role" in e["authorization"]:
            auth = e["authorization"].replace("role ", "")
        pc = "; ".join(x for x in (e["pagination"], e["cache"]) if x != "none") or "-"
        md.append(f"| {e['id']} | `{e['method']} {e['path']}` | {e['classification']} | {auth} | "
                  f"{'/'.join(e['successStatus'])} {e['successSchema'] or ''} | {pc} | {e['notes'] or '-'} |")
md += ["", "### Framework routes", "", "| ID | Path | Notes |", "|---|---|---|"]
for e in framework:
    md.append(f"| {e['id']} | `{e['path']}` | {e['notes']} |")
(AUD / "API_INVENTORY.md").write_text("\n".join(md) + "\n")

# --- NEW_IDS --------------------------------------------------------------------------------------------------
issued = [{"id": e["id"], "type": "API", "name": f"{e['method']} {e['path']}",
           "sourcePath": f"{e['source']['path']}:{e['source']['start']}"} for e in endpoints]
issued += [{"id": e["id"], "type": "API", "name": f"{e['method']} {e['path']}", "sourcePath": "backend/app/main.py:60"} for e in framework]
issued += [{"id": v, "type": "DTO", "name": k, "sourcePath": "contracts/openapi.yaml"} for k, v in DTO.items()]
(TMP / "B/dto_count.txt").write_text(str(len(DTO)))
(TMP / "B/ids_api_dto.json").write_text(json.dumps(issued))
print(json.dumps(summary), "dtos", len(DTO))
