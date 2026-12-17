package com.rova.core.common.config

/**
 * Runtime configuration resolved at build time from config.local.properties, Gradle
 * properties or environment variables (see android/config.template.properties).
 *
 * Every external integration is optional: a null value means "not configured", and the UI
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
) {
    val isApiConfigured: Boolean get() = !apiBaseUrl.isNullOrBlank()
    val isGoogleSignInConfigured: Boolean get() = !googleWebClientId.isNullOrBlank()
    val isMapConfigured: Boolean get() = !mapStyleUrl.isNullOrBlank()
}

enum class BuildEnvironment {
    /** Local development. May use debug-only fixtures from :core:testing. */
    DEBUG,

    /** Pre-production backend. Never uses fixtures. */
    STAGING,

    /** Release build. Never uses fixtures; production endpoints need owner approval. */
    RELEASE,
}

enum class BillingChannelKind { NONE, PLAY }

enum class PushProviderKind { NONE, FCM }
