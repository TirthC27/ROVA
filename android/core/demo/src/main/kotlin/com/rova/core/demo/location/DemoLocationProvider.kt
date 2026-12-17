package com.rova.core.demo.location

import com.rova.core.common.demo.DemoControls
import com.rova.core.location.DeviceLocation
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.Coordinates
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.flow.flowOf
import java.util.Optional
import javax.inject.Inject
import javax.inject.Singleton

/**
 * DEMO binding of the unqualified [LocationProvider] (ADR-A013, ADR-A407). While simulation is on
 * (the default) it returns a fixed, clearly labelled fix at Palolem Beach, South Goa (the
 * Wikidata P625 point of Q2048357). When switched off in Settings → Demo it delegates to the real
 * `@DeviceLocation` provider; if no device provider is bound it reports [LocationFix.Unavailable].
 * It never invents a location in LIVE mode: this class exists only in the demo build.
 */
@Singleton
class DemoLocationProvider @Inject constructor(
    private val controls: DemoControls,
    @DeviceLocation private val device: Optional<LocationProvider>,
) : LocationProvider {

    override suspend fun currentLocation(timeoutMillis: Long): LocationFix =
        if (controls.simulatedLocationEnabled.value) simulatedFix() else device.orElse(null)?.currentLocation(timeoutMillis) ?: LocationFix.Unavailable

    @OptIn(ExperimentalCoroutinesApi::class)
    override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = controls.simulatedLocationEnabled.flatMapLatest { simulated ->
        when {
            simulated -> flow {
                while (true) {
                    emit(simulatedFix())
                    delay(intervalMillis.coerceAtLeast(1_000))
                }
            }
            device.isPresent -> device.get().locationUpdates(intervalMillis)
            else -> flowOf(LocationFix.Unavailable)
        }
    }

    companion object {
        const val SIMULATED_LATITUDE = 15.00888889
        const val SIMULATED_LONGITUDE = 74.02277778
        const val SIMULATED_ACCURACY_M = 12f
        const val LABEL = "Simulated location: Palolem Beach, Goa (demo)"

        fun simulatedFix(): LocationFix.Available =
            LocationFix.Available(Coordinates(SIMULATED_LATITUDE, SIMULATED_LONGITUDE), SIMULATED_ACCURACY_M, System.currentTimeMillis())
    }
}
