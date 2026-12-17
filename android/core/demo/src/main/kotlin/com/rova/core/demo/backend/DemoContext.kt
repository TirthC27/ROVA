package com.rova.core.demo.backend

import com.rova.core.demo.backend.core.Catalog
import com.rova.core.demo.backend.core.CrowdSimulator
import com.rova.core.demo.backend.core.OfflineProofSigner
import com.rova.core.demo.data.DemoDatabase
import com.rova.core.demo.maps.DemoAssetSource
import com.rova.core.demo.maps.DemoMapCatalog
import com.rova.core.demo.seed.DemoSeeder
import java.time.Clock

/** Shared state of the in-app demo backend. All API mutations run under [lock]. */
class DemoContext(
    val db: DemoDatabase,
    val clock: Clock,
    val assets: DemoAssetSource,
    /** Optional dev map server (`rova.demo.mapServerUrl`); null serves bundled packages. */
    val mapServerUrl: String?,
) {
    val dao = db.dao()
    val lock = Any()
    val simulator = CrowdSimulator()
    val seeder = DemoSeeder(db, assets, clock)
    val maps: DemoMapCatalog by lazy { DemoMapCatalog.load(assets) }

    @Volatile private var catalogRef: Catalog? = null
    @Volatile private var signerRef: OfflineProofSigner? = null
    @Volatile private var seeded = false

    val catalog: Catalog get() = catalogRef ?: Catalog(dao).also { catalogRef = it }
    val signer: OfflineProofSigner get() = signerRef ?: OfflineProofSigner(seeder.assetSeedVersion()).also { signerRef = it }

    fun now(): Long = clock.millis()

    /** Seeds on first use, and reseeds when the bundled seed version differs from the stored one. */
    fun ensureSeeded() {
        if (seeded) return
        synchronized(lock) {
            if (seeded) return
            if (seeder.seedIfNeeded()) {
                catalogRef = null
            }
            seeded = true
        }
    }
}
