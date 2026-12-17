package com.rova.app.di

import com.rova.app.BuildConfig
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

/** Maps BuildConfig fields (resolved from config.local.properties / env) to [AppConfig]. */
@Module
@InstallIn(SingletonComponent::class)
object AppConfigModule {

    @Provides
    @Singleton
    fun provideAppConfig(): AppConfig = AppConfig(
        environment = BuildEnvironment.valueOf(BuildConfig.ROVA_ENVIRONMENT),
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
    )

    private fun String.nullIfBlank(): String? = takeIf { it.isNotBlank() }
}
