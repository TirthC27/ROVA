package com.rova.core.location

import javax.inject.Qualifier

/**
 * Qualifies the real device [LocationProvider] (fused + platform GPS fallback), bound by
 * :core:location for every environment.
 *
 * The UNQUALIFIED [LocationProvider] used by features is environment-specific (ADR-A013):
 * - LIVE: bound in `app/src/live` to the `@DeviceLocation` provider.
 * - DEMO: bound in :core:demo to a provider that returns a clearly labelled simulated Goa
 *   location, or delegates to the `@DeviceLocation` provider when simulation is switched off.
 * :core:location must therefore never bind the unqualified interface itself.
 */
@Qualifier
@Retention(AnnotationRetention.RUNTIME)
annotation class DeviceLocation
