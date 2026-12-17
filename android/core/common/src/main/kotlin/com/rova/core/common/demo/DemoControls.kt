package com.rova.core.common.demo

import dagger.BindsOptionalOf
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.flow.StateFlow

/**
 * Demo-mode controls (ADR-A013). Bound only by :core:demo, which exists only in the demoDebug
 * variant. Shared code injects `Optional<DemoControls>`; it is empty in LIVE builds, so demo
 * controls can never appear there.
 */
interface DemoControls {
    /** True while the simulated Goa location is used instead of the device location. */
    val simulatedLocationEnabled: StateFlow<Boolean>

    suspend fun setSimulatedLocationEnabled(enabled: Boolean)

    /** Restores the demo backend and all app data to the seeded state (restarts the app). */
    suspend fun resetDemoData()

    /** Human-readable label of the active demo dataset, e.g. "Goa demo dataset v1". */
    val datasetLabel: String
}

@Module
@InstallIn(SingletonComponent::class)
abstract class DemoControlsOptionalModule {
    @BindsOptionalOf
    abstract fun optionalDemoControls(): DemoControls
}
