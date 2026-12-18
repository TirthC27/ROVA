package com.rova.core.demo.di

import com.rova.core.common.demo.DemoControls
import com.rova.core.demo.accounts.DemoGoogleIdTokenProvider
import com.rova.core.demo.accounts.ServerDemoAccountDirectory
import com.rova.core.demo.billing.SimulatedBillingChannel
import com.rova.core.demo.controls.DemoControlsImpl
import com.rova.core.demo.location.DemoLocationProvider
import com.rova.core.entitlements.BillingChannel
import com.rova.core.location.LocationProvider
import com.rova.core.session.DemoAccountDirectory
import com.rova.core.session.GoogleIdTokenProvider
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/**
 * DEMO MODE ONLY bindings (ADR-A013, ADR-A415). Hilt installs them automatically because
 * :core:demo is on the classpath of the demoDebug variant only. There is no in-app backend: the
 * demo flavour calls Kiro Cloud's demo backend at the configured base URL.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class DemoBindingsModule {
    @Binds
    abstract fun demoAccountDirectory(impl: ServerDemoAccountDirectory): DemoAccountDirectory

    @Binds
    abstract fun googleIdTokenProvider(impl: DemoGoogleIdTokenProvider): GoogleIdTokenProvider

    @Binds
    abstract fun billingChannel(impl: SimulatedBillingChannel): BillingChannel

    @Binds
    abstract fun locationProvider(impl: DemoLocationProvider): LocationProvider

    @Binds
    abstract fun demoControls(impl: DemoControlsImpl): DemoControls
}
