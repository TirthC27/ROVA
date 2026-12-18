package com.rova.app

import android.app.Application
import com.rova.core.maps.maplibre.MapLibreSetup
import dagger.hilt.android.HiltAndroidApp
import javax.inject.Inject

/**
 * OfflineDownloadWorker is built by WorkManager's default factory and reads its dependencies
 * from a Hilt entry point, so no HiltWorkerFactory / Configuration.Provider is needed here.
 */
@HiltAndroidApp
class RovaApplication : Application() {

    @Inject
    lateinit var mapLibreSetup: MapLibreSetup

    override fun onCreate() {
        super.onCreate()
        mapLibreSetup.ensureInitialized()
    }
}
