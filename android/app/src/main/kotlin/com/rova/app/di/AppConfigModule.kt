package com.rova.app.di

import com.rova.app.BuildConfig
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

/**
 * Maps BuildConfig fields (resolved from config.local.properties / env) to [AppConfig].
 *
 * DEMO (demoDebug and demoPerf only): the API base URL is Kiro Cloud's demo backend
 * (rova.api.baseUrl.demo, default http://127.0.0.1:8000 with adb reverse); billing is simulated
 * and push is local. No live credentials are read.
 * LIVE: values come only from configuration; missing values stay null ("not configured").
 */
@Module
@InstallIn(SingletonComponent::class)
object AppConfigModule {

    @Provides
    @Singleton
    fun provideAppConfig(): AppConfig {
        val mode = AppMode.valueOf(BuildConfig.APP_MODE)
        val environment = BuildEnvironment.valueOf(BuildConfig.ROVA_ENVIRONMENT)
        checkModeAndEnvironment(mode, environment)
        return when (mode) {
            AppMode.DEMO -> AppConfig(
                environment = environment,
                // Kiro Cloud's demo backend (docs/HANDOVER_KIRO_LOCAL.md); configured per build.
                apiBaseUrl = BuildConfig.DEMO_API_BASE_URL.nullIfBlank(),
                googleWebClientId = null,
                // Explicit private style only. Regional downloads remain available without a key.
                mapStyleUrl = BuildConfig.MAP_STYLE_URL.nullIfBlank()?.takeIf { it.startsWith("https://") },
                terrainSourceUrl = null,
                billingChannel = BillingChannelKind.SIMULATED,
                pushProvider = PushProviderKind.DEMO_LOCAL,
                supportEmail = null,
                agencyContactEmail = null,
                versionName = BuildConfig.VERSION_NAME,
                mode = AppMode.DEMO,
            )
            AppMode.LIVE -> AppConfig(
                environment = environment,
                apiBaseUrl = BuildConfig.API_BASE_URL.nullIfBlank(),
                googleWebClientId = BuildConfig.GOOGLE_WEB_CLIENT_ID.nullIfBlank(),
                mapStyleUrl = BuildConfig.MAP_STYLE_URL.nullIfBlank(),
                terrainSourceUrl = BuildConfig.TERRAIN_SOURCE_URL.nullIfBlank(),
                billingChannel = when (BuildConfig.BILLING_CHANNEL.lowercase()) {
                    "play" -> BillingChannelKind.PLAY
                    else -> BillingChannelKind.NONE
                },
                pushProvider = when (BuildConfig.PUSH_PROVIDER.lowercase()) {
                    "fcm" -> PushProviderKind.FCM
                    else -> PushProviderKind.NONE
                },
                supportEmail = BuildConfig.SUPPORT_EMAIL.nullIfBlank(),
                agencyContactEmail = BuildConfig.AGENCY_EMAIL.nullIfBlank(),
                versionName = BuildConfig.VERSION_NAME,
                mode = AppMode.LIVE,
            )
        }
    }

    /**
     * ADR-A013 build rule: DEMO runs only in DEBUG or PERF builds, and PERF runs only in DEMO
     * mode. Throws [IllegalStateException] for any other combination.
     */
    internal fun checkModeAndEnvironment(mode: AppMode, environment: BuildEnvironment) {
        check(mode == AppMode.LIVE || environment == BuildEnvironment.DEBUG || environment == BuildEnvironment.PERF) {
            "DEMO mode is only allowed in debug and perf builds"
        }
        check(environment != BuildEnvironment.PERF || mode == AppMode.DEMO) {
            "PERF builds are only allowed in DEMO mode"
        }
    }

    private fun String.nullIfBlank(): String? = takeIf { it.isNotBlank() }
}
