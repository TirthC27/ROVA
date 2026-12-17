package com.rova.core.demo.di

import android.content.Context
import com.rova.core.common.demo.DemoControls
import com.rova.core.demo.accounts.DemoAccountDirectoryImpl
import com.rova.core.demo.accounts.DemoGoogleIdTokenProvider
import com.rova.core.demo.backend.DemoBackend
import com.rova.core.demo.backend.DemoBackendConfig
import com.rova.core.demo.backend.DemoBackendInterceptor
import com.rova.core.demo.backend.DemoContext
import com.rova.core.demo.billing.SimulatedBillingChannel
import com.rova.core.demo.controls.DemoControlsImpl
import com.rova.core.demo.data.DemoDatabase
import com.rova.core.demo.location.DemoLocationProvider
import com.rova.core.demo.maps.AndroidDemoAssetSource
import com.rova.core.entitlements.BillingChannel
import com.rova.core.location.DeviceLocation
import com.rova.core.location.LocationProvider
import com.rova.core.network.env.EnvironmentInterceptors
import com.rova.core.session.DemoAccountDirectory
import com.rova.core.session.GoogleIdTokenProvider
import dagger.Binds
import dagger.BindsOptionalOf
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import okhttp3.Interceptor
import java.time.Clock
import java.util.Optional
import javax.inject.Qualifier
import javax.inject.Singleton

/**
 * Optional dev map server for demo downloads over the real network (`rova.demo.mapServerUrl`,
 * ADR-A014), e.g. `http://10.0.2.2:8090`. When bound to a non-blank value, demo manifests point
 * at `<url>/tiles/<file>` instead of the bundled extracts. The app shell binds it from
 * `BuildConfig.DEMO_MAP_SERVER_URL` in `app/src/demo` (see docs/android/DEMO_MODE.md).
 */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class DemoMapServerUrl

/**
 * DEMO MODE ONLY bindings (ADR-A013). Hilt installs them automatically because :core:demo is on
 * the classpath of the demoDebug variant only.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class DemoBindingsModule {
    @Binds
    @IntoSet
    @EnvironmentInterceptors
    abstract fun demoBackendInterceptor(impl: DemoBackendInterceptor): Interceptor

    @Binds
    abstract fun demoAccountDirectory(impl: DemoAccountDirectoryImpl): DemoAccountDirectory

    @Binds
    abstract fun googleIdTokenProvider(impl: DemoGoogleIdTokenProvider): GoogleIdTokenProvider

    @Binds
    abstract fun billingChannel(impl: SimulatedBillingChannel): BillingChannel

    @Binds
    abstract fun locationProvider(impl: DemoLocationProvider): LocationProvider

    @Binds
    abstract fun demoControls(impl: DemoControlsImpl): DemoControls

    /** Lane D binds the real device provider; absent until then (falls back to Unavailable). */
    @BindsOptionalOf
    @DeviceLocation
    abstract fun optionalDeviceLocation(): LocationProvider

    @BindsOptionalOf
    @DemoMapServerUrl
    abstract fun optionalMapServerUrl(): String
}

@Module
@InstallIn(SingletonComponent::class)
object DemoProvidesModule {
    @Provides
    @Singleton
    fun demoDatabase(@ApplicationContext context: Context): DemoDatabase = DemoDatabase.create(context)

    @Provides
    @Singleton
    fun demoContext(
        @ApplicationContext context: Context,
        db: DemoDatabase,
        @DemoMapServerUrl mapServerUrl: Optional<String>,
    ): DemoContext = DemoContext(
        db = db,
        clock = Clock.systemUTC(),
        assets = AndroidDemoAssetSource(context.assets),
        mapServerUrl = mapServerUrl.orElse(null)?.takeIf { it.isNotBlank() },
    )

    @Provides
    @Singleton
    fun demoBackend(ctx: DemoContext): DemoBackend = DemoBackend(ctx)

    @Provides
    fun demoBackendConfig(): DemoBackendConfig = DemoBackendConfig()
}
