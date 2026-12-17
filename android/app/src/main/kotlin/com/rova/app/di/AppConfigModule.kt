package com.rova.app.di

import com.rova.app.BuildConfig
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.DemoEnvironment
import com.rova.core.common.config.PushProviderKind
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

/**
 * Maps BuildConfig fields (resolved from config.local.properties / env) to [AppConfig].
 *
 * DEMO (demoDebug only): the API base URL is the reserved demo host answered by the in-app
 * demo backend; billing is simulated and push is local. No live credentials are read.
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
        check(mode == AppMode.LIVE || environment == BuildEnvironment.DEBUG) {
            "DEMO mode is only allowed in debug builds"
        }
        return when (mode) {
            AppMode.DEMO -> AppConfig(
                environment = environment,
                apiBaseUrl = DemoEnvironment.BASE_URL,
                googleWebClientId = null,
                mapStyleUrl = DemoEnvironment.MAP_STYLE_URL,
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

    private fun String.nullIfBlank(): String? = takeIf { it.isNotBlank() }
}
