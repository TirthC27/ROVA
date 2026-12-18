package com.rova.core.maps.style

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.DemoEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.result.DataResult
import com.rova.core.maps.DownloadRequestResult
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.MapSource
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflinePackageManifest
import com.rova.core.model.EntityId
import com.rova.core.model.OfflinePackage
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.test.runTest
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class MapStyleResolverTest {

    @get:Rule
    val temp = TemporaryFolder()

    private val context = ApplicationProvider.getApplicationContext<Context>()

    private fun config(mode: AppMode, styleUrl: String?) = AppConfig(
        environment = BuildEnvironment.DEBUG, apiBaseUrl = null, googleWebClientId = null, mapStyleUrl = styleUrl,
        terrainSourceUrl = null, billingChannel = BillingChannelKind.NONE, pushProvider = PushProviderKind.NONE,
        supportEmail = null, agencyContactEmail = null, versionName = "0.1.0", mode = mode,
    )

    private class FakeManager(private val installed: InstalledPackage?) : OfflineRegionManager {
        override fun observePackages(): Flow<List<OfflinePackage>> = emptyFlow()
        override fun observePackage(regionId: EntityId): Flow<OfflinePackage?> = emptyFlow()
        override suspend fun download(manifest: OfflinePackageManifest): DataResult<DownloadRequestResult> = error("unused")
        override suspend fun pause(regionId: EntityId) = Unit
        override suspend fun resume(regionId: EntityId) = Unit
        override suspend fun cancel(regionId: EntityId) = Unit
        override suspend fun retry(regionId: EntityId) = Unit
        override suspend fun delete(regionId: EntityId) = Unit
        override suspend fun onLatestVersionKnown(regionId: EntityId, latestVersion: String) = Unit
        override suspend fun installedPackage(regionId: EntityId): InstalledPackage? = installed
        override suspend fun availableStorageBytes(): Long = 0
    }

    private fun resolver(config: AppConfig, installed: InstalledPackage? = null) =
        DefaultMapStyleResolver(config, FakeManager(installed), BundledMapAssets(context), com.rova.core.maps.offline.PackageFiles(temp.root), Dispatchers.IO)

    @Test
    fun `LIVE without a configured style is not configured, never a dev style`() = runTest {
        assertEquals(ResolvedMapStyle.NotConfigured, resolver(config(AppMode.LIVE, null)).resolve(MapSource.ConfiguredOnline))
        assertEquals(ResolvedMapStyle.NotConfigured, resolver(config(AppMode.LIVE, " ")).resolve(MapSource.ConfiguredOnline))
    }

    @Test
    fun `configured style URLs are used as is`() = runTest {
        val demo = resolver(config(AppMode.DEMO, DemoEnvironment.MAP_STYLE_URL)).resolve(MapSource.ConfiguredOnline)
        assertEquals(ResolvedMapStyle.Ready(MapStyleSpec.Url(DemoEnvironment.MAP_STYLE_URL), null), demo)
        val dev = resolver(config(AppMode.LIVE, "http://10.0.2.2:8090/style/rova-dev.json")).resolve(MapSource.ConfiguredOnline)
        assertEquals(MapStyleSpec.Url("http://10.0.2.2:8090/style/rova-dev.json"), (dev as ResolvedMapStyle.Ready).spec)
    }

    @Test
    fun `a missing offline package is reported, not replaced by an online map`() = runTest {
        val result = resolver(config(AppMode.LIVE, "https://maps.example/style.json")).resolve(MapSource.OfflinePackageSource("r1"))
        assertEquals(ResolvedMapStyle.Unavailable(UnavailableReason.OFFLINE_PACKAGE_MISSING), result)
    }

    @Test
    fun `installed packages render from local files only`() = runTest {
        val dir = temp.newFolder("offline_maps", "r1", "3")
        File(dir, "tiles.pmtiles").writeBytes(byteArrayOf(0x50, 0x4D))
        val installed = InstalledPackage("r1", "3", dir.absolutePath, "Protomaps © OpenStreetMap contributors", "ODbL-1.0", null, 0, 15)

        val result = resolver(config(AppMode.LIVE, null), installed).resolve(MapSource.OfflinePackageSource("r1"))

        val ready = result as ResolvedMapStyle.Ready
        val json = (ready.spec as MapStyleSpec.Json).json
        val basemapUrl = Json.parseToJsonElement(json).jsonObject["sources"]!!.jsonObject["basemap"]!!
            .jsonObject["url"]!!.jsonPrimitive.content
        assertEquals("pmtiles://file://${File(dir, "tiles.pmtiles").absolutePath}", basemapUrl)
        assertTrue("no network URL in an offline style", !json.contains("http://") && !json.contains("https://"))
        assertEquals("Protomaps © OpenStreetMap contributors", ready.attribution)
    }
}
