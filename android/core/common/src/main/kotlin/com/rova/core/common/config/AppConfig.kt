package com.rova.core.common.config

/**
 * Runtime configuration resolved at build time from config.local.properties, Gradle
 * properties or environment variables (see android/config.template.properties).
 *
 * Every external integration is optional: a null value means "not configured", and LIVE mode
 * must show an honest not-configured state instead of fabricated data.
 */
data class AppConfig(
    val environment: BuildEnvironment,
    val apiBaseUrl: String?,
    val googleWebClientId: String?,
    val mapStyleUrl: String?,
    val terrainSourceUrl: String?,
    val billingChannel: BillingChannelKind,
    val pushProvider: PushProviderKind,
    val supportEmail: String?,
    val agencyContactEmail: String?,
    val versionName: String,
    /** DEMO or LIVE (ADR-A013). Defaults to LIVE so nothing silently becomes a demo. */
    val mode: AppMode = AppMode.LIVE,
) {
    val isApiConfigured: Boolean get() = !apiBaseUrl.isNullOrBlank()
    val isGoogleSignInConfigured: Boolean get() = !googleWebClientId.isNullOrBlank()
    val isMapConfigured: Boolean get() = !mapStyleUrl.isNullOrBlank()
    val isDemo: Boolean get() = mode == AppMode.DEMO
}

enum class BuildEnvironment {
    /** Local development build. */
    DEBUG,

    /** Pre-production backend. LIVE mode only. */
    STAGING,

    /** Release build. LIVE mode only; production endpoints need owner approval. */
    RELEASE,
}

/**
 * Application environment (ADR-A013).
 *
 * - [DEMO]: in-app demo backend with clearly labelled simulated Goa data, test accounts and
 *   simulated purchases. Only the `demoDebug` variant exists; it can never be a release build.
 * - [LIVE]: real backend, authentication, payments and notifications only. No demo fallbacks.
 */
enum class AppMode { DEMO, LIVE }

/** [SIMULATED] exists only in DEMO mode and never charges money. */
enum class BillingChannelKind { NONE, PLAY, SIMULATED }

/** [DEMO_LOCAL] posts local notifications for demo inbox events (DEMO mode only). */
enum class PushProviderKind { NONE, FCM, DEMO_LOCAL }

/**
 * Reserved demo host. `.invalid` can never resolve (RFC 2606), so demo traffic can never reach
 * a real server even if the demo interceptor were missing.
 */
object DemoEnvironment {
    const val BASE_URL: String = "https://demo.rova.invalid/"
    const val MAP_STYLE_URL: String = "https://demo.rova.invalid/demo-assets/maps/style.json"
}
