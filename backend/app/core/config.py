"""Runtime configuration. All secrets come from the environment; nothing secret is committed.

Every external dependency is optional at boot so unaffected modules keep working. Endpoints that
need a missing dependency return 503 with a specific `*_not_configured` error code instead of
pretending to succeed.
"""

from __future__ import annotations

import uuid
from datetime import date
from functools import lru_cache
from typing import Annotated, Literal
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import Field, SecretStr, ValidationInfo, field_validator, model_validator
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
    # Bounds on a stalled database (Sprint 4.5 E-04). Above the longest legitimate statement, below the Android timeout.
    db_statement_timeout_ms: int = Field(default=20_000, ge=1_000, le=60_000)
    db_command_timeout_seconds: float = Field(default=25.0, ge=2.0, le=60.0)
    db_max_overflow: int = 10
    # P0-4. A request that cannot get a pooled connection within this time answers 503 `service_busy` instead of
    # queueing until the client gives up (SQLAlchemy's default is 30 s, the Android read timeout).
    db_pool_timeout_seconds: float = Field(default=10.0, ge=1.0, le=30.0)
    # Server-side safety net: PostgreSQL ends a session that stays idle inside a transaction this long, so a leaked
    # transaction cannot pin a connection, its locks and old row versions forever. 0 disables. Longer than any
    # legitimate pause inside a transaction (the slowest external call made inside one is bounded by its 60 s timeout).
    db_idle_in_transaction_timeout_ms: int = Field(default=90_000, ge=0, le=3_600_000)
    # Process-local snapshot of destination categories and data sources (app/core/refcache.py). 0 disables it.
    reference_cache_seconds: float = Field(default=60.0, ge=0.0, le=3600.0)
    # Process-local cache of search rankings (ids and similarity, location-independent). 0 disables it.
    search_cache_seconds: float = Field(default=600.0, ge=0.0, le=3600.0)
    # Observability (docs/backend/OBSERVABILITY.md): one `metrics` log line per process per interval (0 disables), and
    # statements at or above slow_query_ms are counted and logged (text only, at most 10 lines a minute; 0 disables).
    metrics_interval_seconds: float = Field(default=60.0, ge=0.0, le=3600.0)
    slow_query_ms: float = Field(default=250.0, ge=0.0)
    redis_url: str | None = None  # Optional: shared rate limiting across instances.

    # --- Process sizing (single-VM deployment bundle; docs in deploy/) -------------------------------
    # API processes (uvicorn --workers) and job worker processes (app.workers.run; each runs one job at a time, so
    # worker_processes is the background job concurrency). Every process opens up to db_pool_size + db_max_overflow
    # connections; the total must fit db_max_connections (PostgreSQL max_connections) minus db_reserved_connections.
    api_workers: int = Field(default=1, ge=1, le=32)
    worker_processes: int = Field(default=1, ge=1, le=8)
    db_max_connections: int | None = Field(default=None, ge=10)  # None = not stated (checked with --connect or warned)
    db_reserved_connections: int = Field(default=10, ge=0, le=1000)  # migrations, backups, psql, monitoring

    # --- Backups and disaster recovery ------------------------------------------------------------
    # Local staging directory for backups (None = backups not configured) and a mounted, independently protected
    # off-VM target. Retention prunes database/media backups only; deletion ledger copies are never pruned.
    backup_dir: str | None = None
    backup_offsite_dir: str | None = None
    backup_retention_days: int = Field(default=14, ge=1, le=3650)
    backup_min_free_disk_percent: int = Field(default=15, ge=5, le=90)  # a backup refuses to start below this
    # shlex-split prefix for pg_dump / pg_restore / psql, e.g. "docker compose -f <file> exec -T db". Empty = PATH.
    backup_pg_command_prefix: str = ""
    backup_pg_host: str | None = None  # host override used with the prefix, e.g. localhost inside the db container
    # Second durable copy of the account deletion ledger, written synchronously when set.
    deletion_ledger_mirror_dir: str | None = None
    # Identity of the independent storage (review NB-2): the content of `.rova-storage-id` in the ledger mirror and
    # off-site backup directories. Required in production; unset = not identity-checked. Not a secret.
    independent_storage_id: str | None = None
    # Refuse an independent location on the same filesystem as the local storage directory.
    independent_storage_require_separate_device: bool = True
    # Operator force-switch into restricted recovery mode.
    recovery_restricted: bool = False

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

    # --- Terms and Privacy shown next to account creation (app/domains/users/policies.py) ---------
    # Owner-approved published documents and their version ids. URL and version of both are required before a live
    # server can create accounts; demo mode has DEMO version ids. Effective dates are YYYY-MM-DD.
    terms_url: str | None = None
    terms_version: str | None = Field(default=None, max_length=32)
    terms_effective_date: date | None = None
    privacy_url: str | None = None
    privacy_version: str | None = Field(default=None, max_length=32)
    privacy_effective_date: date | None = None

    @field_validator(
        "terms_url",
        "terms_version",
        "terms_effective_date",
        "privacy_url",
        "privacy_version",
        "privacy_effective_date",
        mode="before",
    )
    @classmethod
    def _policy_value(cls, v: object, info: ValidationInfo) -> object:
        if isinstance(v, str):
            v = v.strip()
            if not v:
                return None
            name = f"ROVA_{(info.field_name or '').upper()}"
            if v.lower().startswith("pending"):
                raise ValueError(f"{name} is a placeholder, not an approved policy value")
            if name.endswith("_URL") and not v.startswith("https://"):
                raise ValueError(f"{name} must be an https:// URL")
        return v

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
    crowd_min_cohort: int = 10  # k-anonymity threshold for any published aggregate.
    crowd_window_minutes: int = 15
    crowd_observation_retention_hours: int = 48
    crowd_condition_validity_minutes: int = 60
    crowd_min_baseline_windows: int = 12
    contributor_hash_secret: SecretStr = SecretStr("")
    # POST /crowds/observations takes raw coordinates; superseded by POST /crowds/presence and off by default.
    legacy_coordinate_observations_enabled: bool = False

    # --- Venue presence (Sprint 3): geofence cells and on-device confirmations -----------------------
    # Associated outlines are not screened by the import exclusions, so they stay off until they are.
    presence_associated_enabled: bool = False
    # Administrative disable, kept in configuration because re-imports rewrite crowd_contribution_eligible.
    presence_disabled_categories: Csv = Field(default_factory=list)
    presence_disabled_venue_ids: Annotated[list[uuid.UUID], NoDecode] = Field(default_factory=list)
    presence_max_monitor_radius_m: int = Field(default=2500, ge=100)
    presence_geometry_tolerance_m: float = Field(default=5.0, gt=0, le=50)
    presence_cell_max_venues: int = Field(default=1000, ge=1, le=5000)
    presence_min_dwell_seconds: int = Field(default=240, ge=180, le=300)
    presence_heartbeat_seconds: int = Field(default=1800, ge=900)
    presence_fresh_seconds: int = Field(default=1800, ge=60)
    presence_grace_seconds: int = Field(default=900, ge=0)  # a record expires fresh + grace after confirmation
    presence_queue_expiry_seconds: int = Field(default=1800, ge=0)
    presence_bucket_seconds: int = Field(default=300, ge=60, le=3600)
    presence_max_future_seconds: int = Field(default=120, ge=0)
    presence_min_interval_seconds: int = Field(default=600, ge=0)
    presence_max_accuracy_m: int = Field(default=50, ge=1)
    presence_rate_per_hour: int = Field(default=30, ge=1)
    geofence_cell_rate_per_hour: int = Field(default=600, ge=1)  # per IP
    presence_read_rate_per_hour: int = Field(default=120, ge=1)  # per IP
    presence_public_enabled: bool = False

    # --- BestTime crowd-data provider (Sprint 2; docs/backend/besttime/README.md) --------------------
    # Off unless explicitly enabled AND both keys are set. Keys are server-side only: never sent to clients, logged
    # or put in error responses. Every billable call reserves credits in the PostgreSQL ledger first.
    besttime_enabled: bool = False
    besttime_api_key_private: SecretStr = SecretStr("")
    besttime_api_key_public: SecretStr = SecretStr("")
    besttime_base_url: str = "https://besttime.app/api/v1"
    besttime_timeout_seconds: float = Field(default=40.0, ge=2.0, le=60.0)  # new forecasts measured up to 19 s
    besttime_max_concurrency: int = Field(default=4, ge=1, le=16)  # upstream calls in flight per process
    # Upstream calls in flight across all API and worker processes, enforced under the ledger lock (batch 2). The
    # per-process limit above still applies; with N processes the effective cap is min(this, N x per-process).
    besttime_global_max_in_flight: int = Field(default=8, ge=1, le=64)
    # Hourly hold report: ERROR (alert) instead of WARNING at this many unreconciled holds or this oldest age.
    besttime_hold_alert_count: int = Field(default=3, ge=1)
    besttime_hold_alert_age_hours: int = Field(default=24, ge=1)
    besttime_live_enabled: bool = True  # live entitlement verified on the current account 2026-12-25
    # Typical week: refresh only when requested and older than this (hot venues: the shorter interval).
    besttime_typical_refresh_days: int = Field(default=14, ge=1, le=60)
    besttime_typical_refresh_days_hot: int = Field(default=7, ge=1, le=60)
    besttime_hot_venue_requests_7d: int = Field(default=50, ge=1)
    besttime_typical_stale_days: int = Field(default=35, ge=7, le=120)  # after this the cached week is "stale"
    # Live: cached until the end of the venue's current local clock hour, never longer than this.
    besttime_live_max_age_minutes: int = Field(default=60, ge=15, le=60)
    # Cooldowns that stop repeated spending on venues that cannot be served.
    besttime_unsupported_cooldown_days: int = Field(default=30, ge=1, le=365)
    besttime_ambiguous_cooldown_days: int = Field(default=30, ge=1, le=365)
    besttime_temporary_cooldown_minutes: int = Field(default=30, ge=1, le=1440)
    # After N consecutive open-hour live checks without live data, stop live checks for this long (typical week only).
    besttime_live_unavailable_streak: int = Field(default=3, ge=1, le=24)
    besttime_live_unavailable_cooldown_hours: int = Field(default=24, ge=1, le=336)
    # Credit budget (credits, per bucket). No default allowance: None = not configured, and that pool's paid
    # operations are disabled until the launch budget is set. 0 blocks the pool explicitly.
    besttime_forecast_daily_limit: int | None = Field(default=None, ge=0)
    besttime_forecast_monthly_limit: int | None = Field(default=None, ge=0)
    besttime_query_daily_limit: int | None = Field(default=None, ge=0)
    # Share of the daily forecast cap kept for Quiet Nearby (0 = shared budget, the default). Other triggers
    # use only the rest. Global daily, monthly and per-operation limits are unchanged. Off in production (Sprint 4.5).
    besttime_quiet_nearby_protected_share: float = Field(default=0.0, ge=0.0, le=0.9)
    besttime_query_monthly_limit: int | None = Field(default=None, ge=0)
    besttime_total_monthly_limit: int | None = Field(default=None, ge=0)
    # Day/month rollover of the budget (an IANA zone). UTC keeps the original behaviour.
    besttime_budget_timezone: str = "UTC"
    # Emergency stop for every paid reservation; cached reads continue.
    besttime_paid_calls_suspended: bool = False
    # Budget usage percentages that raise an alert (comma-separated, each 1..100).
    besttime_budget_warning_thresholds: Annotated[list[int], NoDecode] = Field(
        default_factory=lambda: [50, 75, 90, 100]
    )
    # Credits reserved per operation (forecast_new is the venue identification call) and the charge for a forecast
    # BestTime could not produce (at most the smaller forecast reservation).
    besttime_cost_forecast_new: int = Field(default=2, ge=1, le=10)
    besttime_cost_forecast_refresh: int = Field(default=2, ge=1, le=10)
    besttime_cost_live: int = Field(default=1, ge=1, le=10)
    besttime_cost_query_week: int = Field(default=1, ge=1, le=10)
    besttime_cost_forecast_unsuccessful: int = Field(default=1, ge=0, le=10)
    # Informational only (reports); never used in credit accounting.
    besttime_subscription_price_minor: int | None = Field(default=None, ge=0)
    besttime_subscription_currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    # Abuse protection for requests that may trigger a billable call (cache hits are not limited by these).
    besttime_user_daily_triggers: int = Field(default=12, ge=1)
    besttime_ip_hourly_triggers: int = Field(default=30, ge=1)
    # Founder cap 2026-12-26: <= 12 credits per uncached Quiet Nearby request = origin (3) + 3 alternatives x 3.
    besttime_quiet_nearby_max_enrichments: int = Field(default=3, ge=0, le=3)
    besttime_circuit_failure_threshold: int = Field(default=5, ge=1)
    besttime_circuit_open_seconds: int = Field(default=300, ge=10, le=3600)
    besttime_singleflight_wait_seconds: float = Field(default=25.0, ge=1.0, le=60.0)
    # End-to-end budget for a Quiet Nearby request that may fetch provider data. After it the request answers from
    # the cache and no further provider call starts. Android gives up reading after 30 s.
    quiet_nearby_deadline_seconds: float = Field(default=18.0, ge=0.5, le=25.0)
    # Proactive refresh is OFF (Sprint 2 decision). The optional plan polls only the N most relevant open hours.
    besttime_proactive_live_enabled: bool = False
    besttime_proactive_hours_per_day: int = Field(default=8, ge=1, le=24)

    # --- Curated launch catalogue (T03) ------------------------------------------------------
    # Off (default): every active destination is public, as before. On: public reads serve only destinations whose
    # destination_publication.status is 'published' (app/domains/discovery/publication.py). Not for production until
    # the curated launch catalogue is ready.
    publication_filter_enabled: bool = False

    # --- Community --------------------------------------------------------------------------
    community_min_cohort: int = 3
    footprint_verification_max_age_minutes: int = 30

    # --- Creator programme -------------------------------------------------------------------
    creator_capacity: int = 100
    referral_window_days: int = 14
    creator_trip_threshold: int = 2500
    # Origin of shareable referral links (<origin>/r/<code>). The website and Android App Links must serve this path.
    referral_link_base_url: str = Field(default="https://its-rova.app", pattern=r"^https://[^\s?#]+$")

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
    api_max_body_bytes: int = Field(default=1024 * 1024, ge=4096, le=64 * 1024 * 1024)  # JSON routes (E-03)
    media_max_dimension: int = 2048
    media_daily_limit: int = 20
    # Uploads stay private to the uploader until a moderator approves them. Demo sets this to true.
    media_auto_approve: bool = False

    # --- Owner-supplied contact addresses --------------------------------------------------------
    support_email: str | None = None
    travel_agency_contact_email: str | None = None

    # --- Rate limiting ------------------------------------------------------------------------
    rate_limit_enabled: bool = True

    @field_validator(
        "google_oauth_client_ids",
        "cors_allow_origins",
        "google_issuers",
        "presence_disabled_categories",
        "presence_disabled_venue_ids",
        "besttime_budget_warning_thresholds",
        mode="before",
    )
    @classmethod
    def _split_csv(cls, v: object) -> object:
        if isinstance(v, str):
            return [s.strip() for s in v.split(",") if s.strip()]
        return v

    @field_validator("besttime_budget_warning_thresholds", mode="after")
    @classmethod
    def _thresholds(cls, v: list[int]) -> list[int]:
        if not v:
            raise ValueError("ROVA_BESTTIME_BUDGET_WARNING_THRESHOLDS needs at least one value")
        if any(t < 1 or t > 100 for t in v):
            raise ValueError("ROVA_BESTTIME_BUDGET_WARNING_THRESHOLDS values must be between 1 and 100")
        return sorted(set(v))

    @field_validator("besttime_budget_timezone")
    @classmethod
    def _timezone(cls, v: str) -> str:
        try:
            ZoneInfo(v)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("ROVA_BESTTIME_BUDGET_TIMEZONE must be an IANA time zone, e.g. UTC") from exc
        return v

    @field_validator(
        "backup_dir",
        "backup_offsite_dir",
        "backup_pg_host",
        "deletion_ledger_mirror_dir",
        "independent_storage_id",
        "db_max_connections",
        "besttime_forecast_daily_limit",
        "besttime_forecast_monthly_limit",
        "besttime_query_daily_limit",
        "besttime_query_monthly_limit",
        "besttime_total_monthly_limit",
        "besttime_subscription_price_minor",
        "besttime_subscription_currency",
        mode="before",
    )
    @classmethod
    def _blank_is_none(cls, v: object) -> object:
        if isinstance(v, str) and not v.strip():
            return None
        return v.strip() if isinstance(v, str) else v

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
        if self.mode == "live" and any(
            (v or "").upper().startswith("DEMO") for v in (self.terms_version, self.privacy_version)
        ):
            raise ValueError("A DEMO Terms or Privacy version cannot be used in live mode")
        if (self.s3_region or "").strip().lower() == "auto" and not (self.s3_endpoint_url or "").strip():
            # Region "auto" is Cloudflare R2; without an endpoint the AWS fallback host would be bogus.
            raise ValueError(
                "ROVA_S3_REGION=auto (Cloudflare R2) requires ROVA_S3_ENDPOINT_URL "
                "(https://<account_id>.r2.cloudflarestorage.com)"
            )
        if self.besttime_cost_forecast_unsuccessful > min(
            self.besttime_cost_forecast_new, self.besttime_cost_forecast_refresh
        ):
            raise ValueError(
                "ROVA_BESTTIME_COST_FORECAST_UNSUCCESSFUL cannot exceed the forecast reservation "
                "(ROVA_BESTTIME_COST_FORECAST_NEW / ROVA_BESTTIME_COST_FORECAST_REFRESH)"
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
        for document in ("terms", "privacy"):
            for field in ("url", "version", "effective_date"):
                if not (self.is_demo and field != "effective_date"):
                    need("auth", bool(getattr(self, f"{document}_{field}")), f"ROVA_{document}_{field}".upper())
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
        if self.besttime_enabled:
            need("besttime", bool(self.besttime_api_key_private.get_secret_value()), "ROVA_BESTTIME_API_KEY_PRIVATE")
            need("besttime", bool(self.besttime_api_key_public.get_secret_value()), "ROVA_BESTTIME_API_KEY_PUBLIC")
            for limit in (
                "besttime_forecast_daily_limit",
                "besttime_forecast_monthly_limit",
                "besttime_query_daily_limit",
                "besttime_query_monthly_limit",
                "besttime_total_monthly_limit",
            ):
                need("besttime", getattr(self, limit) is not None, f"ROVA_{limit.upper()}")
        return missing


@lru_cache
def get_settings() -> Settings:
    return Settings()
