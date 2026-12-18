package com.rova.app.demo

import com.rova.core.location.DeviceLocation
import com.rova.core.location.LocationProvider
import dagger.BindsOptionalOf
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/**
 * Demo build only. `:core:demo`'s `DemoLocationProvider` injects
 * `@DeviceLocation Optional<LocationProvider>` so it can fall back to the real device provider
 * when simulation is switched off. Dagger needs this declaration to provide the Optional; it is
 * present because `:core:location`'s `LocationModule` binds `@DeviceLocation LocationProvider`.
 * The LIVE build binds the unqualified provider directly (`app/src/live`) and does not need it.
 */
@Module
@InstallIn(SingletonComponent::class)
internal abstract class DemoDeviceLocationModule {
    @BindsOptionalOf
    @DeviceLocation
    abstract fun optionalDeviceLocationProvider(): LocationProvider
}
