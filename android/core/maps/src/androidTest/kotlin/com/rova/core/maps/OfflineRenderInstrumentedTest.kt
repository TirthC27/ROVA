package com.rova.core.maps

import android.content.Context
import androidx.compose.foundation.layout.size
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.maplibre.MapLibreSetup
import com.rova.core.maps.network.MapsHttp
import com.rova.core.maps.style.BundledMapAssets
import com.rova.core.maps.style.MapStyleResolver
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.maps.style.OfflineStyleWriter
import com.rova.core.maps.style.ResolvedMapStyle
import com.rova.core.maps.ui.MapHostFactory
import com.rova.core.maps.ui.MapLibreMapHost
import com.rova.core.maps.ui.RovaMapHost
import com.rova.core.maps.ui.RovaMapLayout
import com.rova.core.model.Coordinates
import okhttp3.Interceptor
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.concurrent.CountDownLatch
import java.util.concurrent.TimeUnit
import java.util.concurrent.atomic.AtomicInteger

/**
 * Renders an installed offline package with real MapLibre and proves that no HTTP request is
 * made: every request through the maps OkHttpClient is counted and must stay at zero.
 *
 * Needs a real extract copied into the test APK, which is not committed (map data):
 * copy `devtools/maps/data/tiles/south-goa-<version>.pmtiles` to
 * `core/maps/src/androidTest/assets/offline-test/south-goa.pmtiles` (gitignored), then run
 * `./scripts/gw.ps1 :core:maps:connectedDebugAndroidTest` on an emulator in airplane mode.
 * Without the file the test is skipped (assumption), not passed.
 */
@RunWith(AndroidJUnit4::class)
class OfflineRenderInstrumentedTest {

    @get:Rule
    val compose = createComposeRule()

    private val context = ApplicationProvider.getApplicationContext<Context>()

    @Test
    fun installedPackageRendersWithoutNetwork() {
        val archive = runCatching { context.assets.open(TEST_ARCHIVE).use { it.readBytes() } }.getOrNull()
        assumeTrue("Copy a dev extract to androidTest/assets/$TEST_ARCHIVE to run this test", archive != null)

        val dir = File(context.filesDir, "offline_maps/2716479d-b724-4ea7-8f23-228bbd5480da/test").apply { mkdirs() }
        val tiles = File(dir, "tiles.pmtiles").apply { writeBytes(archive!!) }
        val assets = BundledMapAssets(context)
        val style = OfflineStyleWriter.write(
            style = assets.styleTemplate(),
            tilesPath = tiles.absolutePath,
            glyphsUrl = assets.glyphsUrl(),
            spriteUrl = assets.spriteUrl(),
            attribution = "Protomaps © OpenStreetMap contributors",
        )

        val httpRequests = AtomicInteger()
        val countingInterceptor = Interceptor { chain ->
            httpRequests.incrementAndGet()
            chain.proceed(chain.request())
        }
        val setup = MapLibreSetup(context, MapsHttp.build(setOf(countingInterceptor), "instrumented-test"))
        val loaded = CountDownLatch(1)
        val failed = AtomicInteger()
        val factory = MapHostFactory { ctx -> ObservedHost(MapLibreMapHost(ctx, setup), loaded, failed) }
        val resolver = MapStyleResolver { ResolvedMapStyle.Ready(MapStyleSpec.Json(style), "Protomaps © OpenStreetMap contributors") }

        compose.setContent {
            RovaTheme {
                RovaMapLayout(
                    content = RovaMapContent(source = MapSource.OfflinePackageSource("2716479d-b724-4ea7-8f23-228bbd5480da")),
                    modifier = Modifier.size(320.dp),
                    camera = MapCamera.Center(Coordinates(15.0539, 74.0306), 13.0),
                    clipShape = RectangleShape,
                    onPinSelected = {},
                    contentDescription = null,
                    styleResolver = resolver,
                    hostFactory = factory,
                    hasLocationPermission = { false },
                )
            }
        }

        assertTrue("offline style did not load", loaded.await(30, TimeUnit.SECONDS))
        compose.waitForIdle()
        assertEquals(0, failed.get())
        assertEquals("offline rendering must not make HTTP requests", 0, httpRequests.get())
    }

    private class ObservedHost(
        private val delegate: RovaMapHost,
        private val loaded: CountDownLatch,
        private val failed: AtomicInteger,
    ) : RovaMapHost by delegate {
        override fun setStyle(spec: MapStyleSpec, listener: RovaMapHost.StyleListener) {
            delegate.setStyle(
                spec,
                object : RovaMapHost.StyleListener {
                    override fun onStyleLoaded(attribution: String) {
                        listener.onStyleLoaded(attribution)
                        loaded.countDown()
                    }

                    override fun onStyleFailed() {
                        failed.incrementAndGet()
                        listener.onStyleFailed()
                    }
                },
            )
        }
    }

    private companion object {
        const val TEST_ARCHIVE = "offline-test/south-goa.pmtiles"
    }
}
