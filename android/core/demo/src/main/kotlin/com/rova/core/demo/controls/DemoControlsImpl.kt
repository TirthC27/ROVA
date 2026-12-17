package com.rova.core.demo.controls

import android.app.ActivityManager
import android.content.Context
import com.rova.core.common.demo.DemoControls
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.withContext
import javax.inject.Inject
import javax.inject.Singleton

/**
 * DEMO controls for the Settings → Demo section (ADR-A407).
 * - The simulated-location toggle is persisted (default on: a labelled fixed fix at Palolem Beach).
 * - [resetDemoData] clears all app data with `ActivityManager.clearApplicationUserData()`: the demo
 *   backend database, session, caches and downloaded packages. Android stops the app; on the next
 *   launch the demo backend reseeds deterministically.
 */
@Singleton
class DemoControlsImpl @Inject constructor(
    @ApplicationContext private val context: Context,
) : DemoControls {
    private val prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE)
    private val simulated = MutableStateFlow(prefs.getBoolean(KEY_SIMULATED_LOCATION, true))

    override val simulatedLocationEnabled: StateFlow<Boolean> = simulated.asStateFlow()

    override suspend fun setSimulatedLocationEnabled(enabled: Boolean) {
        withContext(Dispatchers.IO) { prefs.edit().putBoolean(KEY_SIMULATED_LOCATION, enabled).commit() }
        simulated.value = enabled
    }

    override suspend fun resetDemoData() {
        // A binder call that is safe on any thread; the system then stops the app process.
        val am = context.getSystemService(ActivityManager::class.java)
        check(am.clearApplicationUserData()) { "clearApplicationUserData was refused" }
    }

    override val datasetLabel: String = DATASET_LABEL

    /** Label to show wherever the simulated fix is used (not part of the shared interface yet). */
    val simulatedLocationLabel: String = SIMULATED_LOCATION_LABEL

    companion object {
        const val PREFS = "rova_demo_controls"
        const val KEY_SIMULATED_LOCATION = "simulated_location_enabled"
        const val DATASET_LABEL = "Goa demo dataset v1"
        const val SIMULATED_LOCATION_LABEL = "Simulated location: Palolem Beach, Goa (demo)"
    }
}
