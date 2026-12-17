package com.rova.core.location.di

import com.rova.core.location.DeviceLocation
import com.rova.core.location.DeviceLocationProvider
import com.rova.core.location.LocationPermissionController
import com.rova.core.location.LocationProvider
import com.rova.core.location.device.AndroidLocationAccess
import com.rova.core.location.device.FusedLocationFixSource
import com.rova.core.location.device.FusedSource
import com.rova.core.location.device.LocationAccess
import com.rova.core.location.device.LocationFixSource
import com.rova.core.location.device.PlatformLocationFixSource
import com.rova.core.location.device.PlatformSource
import com.rova.core.location.permission.AndroidLocationPermissionController
import com.rova.core.location.permission.PermissionStateStore
import com.rova.core.location.permission.SharedPreferencesPermissionStateStore
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/**
 * Environment-independent location bindings (ADR-A013, ADR-A307).
 *
 * This module binds ONLY `@DeviceLocation LocationProvider`. The unqualified [LocationProvider]
 * used by features is bound per environment: `app/src/live` delegates to `@DeviceLocation`, and
 * :core:demo provides the labelled simulated Goa location. Never add an unqualified binding here.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class LocationModule {

    @Binds
    @DeviceLocation
    abstract fun bindDeviceLocationProvider(impl: DeviceLocationProvider): LocationProvider

    @Binds
    abstract fun bindPermissionController(impl: AndroidLocationPermissionController): LocationPermissionController

    @Binds
    abstract fun bindLocationAccess(impl: AndroidLocationAccess): LocationAccess

    @Binds
    abstract fun bindPermissionStateStore(impl: SharedPreferencesPermissionStateStore): PermissionStateStore

    @Binds
    @FusedSource
    abstract fun bindFusedSource(impl: FusedLocationFixSource): LocationFixSource

    @Binds
    @PlatformSource
    abstract fun bindPlatformSource(impl: PlatformLocationFixSource): LocationFixSource
}
