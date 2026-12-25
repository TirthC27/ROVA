"""Runtime configuration. All secrets come from the environment; nothing secret is committed.

Every external dependency is optional at boot so unaffected modules keep working. Endpoints that
need a missing dependency return 503 with a specific `*_not_configured` error code instead of
pretending to succeed.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Annotated, Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

Csv = Annotated[list[str], NoDecode]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ROVA_", env_file=".env", extra="ignore")

    environment: Literal["development", "test", "staging", "production"] = "development"
    # demo = simulated data, demo sign-in and simulated payments (separate database). live = real providers only.
    # Defaults to live so a misconfigured deployment can never silently serve demo behaviour.
    mode: Literal["demo", "live"] = "live"
    api_base_url: str = "http://localhost:8000"
    log_level: str = "INFO"

    # --- Database / cache -------------------------------------------------------------------
    database_url: str = "postgresql+asyncpg://rova:rova@localhost:5432/rova"
    db_pool_size: int = 10
    db_max_overflow: int = 10
    redis_url: str | None = None  # Optional: shared rate limiting across instances.

    # --- CORS (Android does not need CORS; keep closed by default) ------------------------------
    cors_allow_origins: Csv = Field(default_factory=list)

    # --- Sessions ---------------------------------------------------------------------------
    jwt_signing_key: SecretStr = SecretStr("")  # HS256 secret for access tokens, >= 32 bytes.
    access_token_ttl_seconds: int = 900
    refresh_token_ttl_days: int = 60

    # --- Google Sign-In ----------------------------------------------------------------------
    # OAuth client IDs whose ID tokens are accepted (the Android app's *server/web* client ID).
    google_oauth_client_ids: Csv = Field(default_factory=list)
    google_jwks_url: str = "https://www.googleapis.com/oauth2/v3/certs"
    google_issuers: Csv = Field(default_factory=lambda: ["https://accounts.google.com", "accounts.google.com"])

    # --- Offline entitlement proof (Ed25519, PEM) ---------------------------------------------
    entitlement_signing_key_pem: SecretStr = SecretStr("")
    entitlement_offline_grace_days: int = 7

    # --- Google Play billing -------------------------------------------------------------------
    google_play_package_name: str | None = None
    google_play_service_account_json: SecretStr = SecretStr("")  # JSON content, not a path.
    # Pub/Sub push subscription OIDC verification for RTDN webhooks.
    google_pubsub_push_audience: str | None = None
    google_pubsub_push_service_account: str | None = None

    # --- Firebase Cloud Messaging --------------------------------------------------------------
    fcm_project_id: str | None = None
    fcm_service_account_json: SecretStr = SecretStr("")

    # --- Unified location authorization (nearby discovery + anonymised crowd intelligence) -----------
    # Version id of the owner-approved location disclosure text shown on the permission screen. Grants are
    # valid only for this version; changing it requires users to see the new disclosure again. Unset in live
    # means no location authorization can be granted (and so no crowd observations are accepted).
    location_disclosure_version: str | None = None

    # --- Crowd engine ----------------------------------------------------------------------
    crowd_min_cohort: int = 5  # k-anonymity threshold for any published aggregate.
    crowd_window_minutes: int = 15
    crowd_observation_retention_hours: int = 48
    crowd_condition_validity_minutes: int = 60
    crowd_min_baseline_windows: int = 12
    contributor_hash_secret: SecretStr = SecretStr("")

    # --- Community --------------------------------------------------------------------------
    community_min_cohort: int = 3
    footprint_verification_max_age_minutes: int = 30

    # --- Creator programme -------------------------------------------------------------------
    creator_capacity: int = 100
    referral_window_days: int = 14
    creator_trip_threshold: int = 2500

    # --- Destination ingestion (owner must approve the source first; BLOCKERS.md B-08) ---------------
    wikidata_ingestion_enabled: bool = False

    # --- OSM venue importer: write phase (docs/backend/venues/README.md, "Load on the API during imports") ------
    # Rows per destinations / destination_osm_refs write transaction (staging id range), pause between those
    # transactions, and asynchronous commit for the importer's write transactions only (re-runs are idempotent).
    venue_write_batch: int = Field(default=5000, ge=100, le=100_000)
    venue_write_pause_ms: int = Field(default=50, ge=0, le=60_000)
    venue_write_async_commit: bool = True

    # --- Open data (ODbL share-alike offer; docs/backend/venues/OSM_LICENSING.md) -----------------------
    # Public https URL where ROVA offers its OpenStreetMap-derived venue database under the ODbL (the
    # ROVA-OpenData repository). Unset until the founder approves and publishes it; returned as
    # `attributions[].database_url`. Must be set before public launch (BLOCKERS B-31).
    open_data_url: str | None = None

    # --- Storage / map delivery ----------------------------------------------------------------
    storage_backend: Literal["local", "s3"] = "local"
    local_storage_dir: str = "./var/storage"
    s3_bucket: str | None = None
    s3_endpoint_url: str | None = None  # Cloudflare R2: https://<account_id>.r2.cloudflarestorage.com (required)
    s3_region: str | None = None  # "auto" for R2 (then s3_endpoint_url must be set)
    # Read through Settings like every other value, so backend/.env works too (R2 evaluation F1).
    s3_access_key_id: SecretStr = SecretStr("")
    s3_secret_access_key: SecretStr = SecretStr("")
    # SigV4 presigned URLs (AWS S3 and R2) are valid for at most 7 days (604,800 s).
    download_url_ttl_seconds: int = Field(default=3600, ge=1, le=604_800)
    download_signing_key: SecretStr = SecretStr("")

    # --- User photo uploads ------------------------------------------------------------------------
    media_max_bytes: int = 10 * 1024 * 1024
    media_max_dimension: int = 2048
    media_daily_limit: int = 20
    # Uploads stay private to the uploader until a moderator approves them. Demo sets this to true.
    media_auto_approve: bool = False

    # --- Owner-supplied contact addresses --------------------------------------------------------
    support_email: str | None = None
    travel_agency_contact_email: str | None = None

    # --- Rate limiting ------------------------------------------------------------------------
    rate_limit_enabled: bool = True

    @field_validator("google_oauth_client_ids", "cors_allow_origins", "google_issuers", mode="before")
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @field_validator("open_data_url", mode="before")
    @classmethod
    def _https_url(cls, v: object) -> object:
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        if not isinstance(v, str) or not v.strip().startswith("https://"):
            raise ValueError("ROVA_OPEN_DATA_URL must be an https:// URL")
        return v.strip()

    @model_validator(mode="after")
    def _mode_guards(self) -> Settings:
        if self.mode == "demo" and self.environment == "production":
            raise ValueError("ROVA_MODE=demo is not allowed when ROVA_ENVIRONMENT=production")
        if self.mode == "live" and (self.location_disclosure_version or "").upper().startswith("DEMO"):
            raise ValueError("A DEMO location disclosure version cannot be used in live mode")
        if (self.s3_region or "").strip().lower() == "auto" and not (self.s3_endpoint_url or "").strip():
            # Region "auto" is Cloudflare R2; without an endpoint the AWS fallback host would be bogus.
            raise ValueError(
                "ROVA_S3_REGION=auto (Cloudflare R2) requires ROVA_S3_ENDPOINT_URL "
                "(https://<account_id>.r2.cloudflarestorage.com)"
            )
        return self

    @property
    def is_demo(self) -> bool:
        return self.mode == "demo"

    @property
    def required_location_disclosure(self) -> str | None:
        if self.location_disclosure_version:
            return self.location_disclosure_version
        return "DEMO-LOCATION-DISCLOSURE-v1" if self.is_demo else None

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    def missing_dependencies(self) -> dict[str, list[str]]:
        """Named external dependencies that are not configured (reported by /internal/admin/diagnostics)."""
        missing: dict[str, list[str]] = {}

        def need(group: str, cond: bool, name: str) -> None:
            if not cond:
                missing.setdefault(group, []).append(name)

        need("auth", bool(self.google_oauth_client_ids), "ROVA_GOOGLE_OAUTH_CLIENT_IDS")
        need("auth", len(self.jwt_signing_key.get_secret_value()) >= 32, "ROVA_JWT_SIGNING_KEY")
        need(
            "entitlements",
            bool(self.entitlement_signing_key_pem.get_secret_value()),
            "ROVA_ENTITLEMENT_SIGNING_KEY_PEM",
        )
        need("billing", bool(self.google_play_package_name), "ROVA_GOOGLE_PLAY_PACKAGE_NAME")
        need(
            "billing",
            bool(self.google_play_service_account_json.get_secret_value()),
            "ROVA_GOOGLE_PLAY_SERVICE_ACCOUNT_JSON",
        )
        need("billing", bool(self.google_pubsub_push_audience), "ROVA_GOOGLE_PUBSUB_PUSH_AUDIENCE")
        need("billing", bool(self.google_pubsub_push_service_account), "ROVA_GOOGLE_PUBSUB_PUSH_SERVICE_ACCOUNT")
        need("push", bool(self.fcm_project_id), "ROVA_FCM_PROJECT_ID")
        need("push", bool(self.fcm_service_account_json.get_secret_value()), "ROVA_FCM_SERVICE_ACCOUNT_JSON")
        need("crowds", bool(self.contributor_hash_secret.get_secret_value()), "ROVA_CONTRIBUTOR_HASH_SECRET")
        need("location", bool(self.required_location_disclosure), "ROVA_LOCATION_DISCLOSURE_VERSION")
        need("maps", bool(self.download_signing_key.get_secret_value()), "ROVA_DOWNLOAD_SIGNING_KEY")
        if self.storage_backend == "s3":
            need("maps", bool(self.s3_bucket), "ROVA_S3_BUCKET")
            # The endpoint may be omitted only for AWS S3, where it is derived from bucket + region (R2 needs it;
            # region "auto" without an endpoint is already rejected by _mode_guards).
            need("maps", bool(self.s3_endpoint_url or (self.s3_bucket and self.s3_region)), "ROVA_S3_ENDPOINT_URL")
            need("maps", bool(self.s3_region), "ROVA_S3_REGION")
            need("maps", bool(self.s3_access_key_id.get_secret_value()), "ROVA_S3_ACCESS_KEY_ID")
            need("maps", bool(self.s3_secret_access_key.get_secret_value()), "ROVA_S3_SECRET_ACCESS_KEY")
        need("support", bool(self.support_email), "ROVA_SUPPORT_EMAIL")
        need("support", bool(self.travel_agency_contact_email), "ROVA_TRAVEL_AGENCY_CONTACT_EMAIL")
        need("licensing", bool(self.open_data_url), "ROVA_OPEN_DATA_URL")
        return missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
