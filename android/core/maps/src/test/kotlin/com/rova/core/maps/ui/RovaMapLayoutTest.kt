package com.rova.core.maps.ui

import android.content.Context
import android.view.View
import android.widget.FrameLayout
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.RectangleShape
import androidx.compose.ui.graphics.Shape
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.platform.UriHandler
import androidx.compose.ui.test.assertHasClickAction
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.performClick
import androidx.compose.ui.test.junit4.v2.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.MapCamera
import com.rova.core.maps.MapPin
import com.rova.core.maps.MapSource
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.style.MapStyleResolver
import com.rova.core.maps.style.MapStyleSpec
import com.rova.core.maps.style.ResolvedMapStyle
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdLevel
import com.rova.core.model.EntityId
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertSame
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

/** MapLibre's native renderer does not run under Robolectric, so the map host is a fake (test seam). */
@RunWith(RobolectricTestRunner::class)
class RovaMapLayoutTest {

    @get:Rule
    val compose = createComposeRule()

    private class FakeHost(context: Context) : RovaMapHost {
        override val view: View = FrameLayout(context)
        val events = mutableListOf<String>()
        val styles = mutableListOf<MapStyleSpec>()
        var lastLayers: MapLayerData? = null
        var listener: RovaMapHost.StyleListener? = null
        var pinListener: ((EntityId) -> Unit)? = null

        override fun onCreate() { events += "create" }
        override fun onStart() { events += "start" }
        override fun onResume() { events += "resume" }
        override fun onPause() { events += "pause" }
        override fun onStop() { events += "stop" }
        override fun onDestroy() { events += "destroy" }
        override fun onLowMemory() = Unit
        override fun setStyle(spec: MapStyleSpec, listener: RovaMapHost.StyleListener) {
            styles += spec
            this.listener = listener
        }
        override fun render(layers: MapLayerData) {
            lastLayers = layers
        }
        override fun moveCamera(camera: MapCamera, animate: Boolean) { events += "camera" }
        override fun setOnPinClickListener(listener: ((EntityId) -> Unit)?) {
            pinListener = listener
        }
    }

    private val hosts = mutableListOf<FakeHost>()
    private val factory = MapHostFactory { context -> FakeHost(context).also { hosts += it } }

    private val online = ResolvedMapStyle.Ready(MapStyleSpec.Url("https://demo.rova.invalid/demo-assets/maps/style.json"), null)
    private val offline = ResolvedMapStyle.Ready(MapStyleSpec.Json("{\"version\":8}"), "Protomaps © OpenStreetMap contributors")
    private val resolver = MapStyleResolver { source -> if (source is MapSource.OfflinePackageSource) offline else online }

    private val opened = mutableListOf<String>()
    private val uriHandler = object : UriHandler {
        override fun openUri(uri: String) { opened += uri }
    }

    private val pin = MapPin("cola", Coordinates(15.05, 74.03), "Cola Beach", CrowdLevel.LOW)

    private fun setMap(
        content: () -> RovaMapContent,
        clip: () -> Shape = { RectangleShape },
        resolver: MapStyleResolver = this.resolver,
        permission: Boolean = true,
        onFailure: (() -> Unit)? = null,
        onPin: (EntityId) -> Unit = {},
    ) {
        compose.setContent {
            CompositionLocalProvider(LocalUriHandler provides uriHandler) { RovaTheme {
                RovaMapLayout(
                    content = content(),
                    modifier = Modifier.size(300.dp),
                    camera = MapCamera.Center(Coordinates(15.05, 74.03), 12.0),
                    clipShape = clip(),
                    onPinSelected = onPin,
                    contentDescription = null,
                    styleResolver = resolver,
                    hostFactory = factory,
                    destinationPins = onFailure != null,
                    onMapFailure = onFailure,
                    hasLocationPermission = { permission },
                )
            } }
        }
    }

    @Test
    fun `changing the organic clip does not recreate the map`() {
        var clip by mutableStateOf<Shape>(RoundedCornerShape(48.dp))
        setMap(content = { RovaMapContent(pins = listOf(pin)) }, clip = { clip })
        compose.waitForIdle()
        val first = hosts.single()
        val view = first.view

        clip = CircleShape
        compose.waitForIdle()
        clip = RoundedCornerShape(topStart = 80.dp, bottomEnd = 12.dp)
        compose.waitForIdle()

        assertEquals(1, hosts.size)
        assertSame(view, hosts.single().view)
        assertTrue("destroy" !in first.events)
        assertEquals(1, first.events.count { it == "create" })
    }

    @Test
    fun `switching between online and offline styles reuses the same map`() {
        var source by mutableStateOf<MapSource>(MapSource.ConfiguredOnline)
        setMap(content = { RovaMapContent(source = source) })
        compose.waitForIdle()

        source = MapSource.OfflinePackageSource("2716479d-b724-4ea7-8f23-228bbd5480da")
        compose.waitForIdle()

        assertEquals(1, hosts.size)
        assertEquals(listOf<MapStyleSpec>(online.spec, offline.spec), hosts.single().styles)
    }

    @Test
    fun `content updates are rendered into the existing host`() {
        var pins by mutableStateOf(listOf(pin))
        setMap(content = { RovaMapContent(pins = pins) })
        compose.waitForIdle()
        pins = listOf(pin, pin.copy(id = "agonda", crowdLevel = CrowdLevel.HIGH, selected = true))
        compose.waitForIdle()

        assertEquals(1, hosts.size)
        assertTrue(hosts.single().lastLayers!!.pins.contains("rova-pin-high-selected"))
    }

    @Test
    fun `pin taps are reported`() {
        val selected = mutableListOf<EntityId>()
        setMap(content = { RovaMapContent(pins = listOf(pin)) }, onPin = { selected += it })
        compose.waitForIdle()
        hosts.single().pinListener!!.invoke("cola")
        assertEquals(listOf("cola"), selected)
    }

    @Test
    fun `location dot needs a permission even when a position is given`() {
        val content = RovaMapContent(showUserLocation = true, userLocation = Coordinates(15.05, 74.03), userLocationAccuracyMeters = 12f)
        setMap(content = { content }, permission = false)
        compose.waitForIdle()
        assertNull(hosts.single().lastLayers!!.userLocation)
    }

    @Test
    fun `location dot is drawn with permission`() {
        val content = RovaMapContent(showUserLocation = true, userLocation = Coordinates(15.05, 74.03))
        setMap(content = { content }, permission = true)
        compose.waitForIdle()
        assertTrue(hosts.single().lastLayers!!.userLocation != null)
    }

    @Test
    fun `destination style failure notifies caller without remounting`() {
        var failures = 0
        setMap(content = { RovaMapContent() }, onFailure = { failures++ })
        compose.waitForIdle()
        compose.runOnIdle { hosts.single().listener!!.onStyleFailed() }
        compose.waitForIdle()
        assertEquals(1, failures)
        assertEquals(1, hosts.size)
    }

    @Test
    fun `retry after unavailable style resolves the newly installed package`() {
        var source by mutableStateOf<MapSource>(MapSource.ConfiguredOnline)
        var failures = 0
        setMap(
            content = { RovaMapContent(source = source) },
            resolver = { if (it == MapSource.ConfiguredOnline) ResolvedMapStyle.NotConfigured else offline },
            onFailure = { failures++ },
        )
        compose.waitForIdle()
        assertEquals(1, failures)
        assertTrue(hosts.isEmpty())
        source = MapSource.OfflinePackageSource("goa")
        compose.waitForIdle()
        assertEquals(listOf<MapStyleSpec>(offline.spec), hosts.single().styles)
    }

    @Test
    fun `not configured shows an honest state and creates no map`() {
        setMap(content = { RovaMapContent() }, resolver = { ResolvedMapStyle.NotConfigured })
        compose.waitForIdle()
        compose.onNodeWithText("Map unavailable").assertIsDisplayed()
        assertTrue(hosts.isEmpty())
    }

    @Test
    fun `offline attribution is always visible`() {
        setMap(content = { RovaMapContent(source = MapSource.OfflinePackageSource("r")) })
        compose.waitForIdle()
        compose.onNodeWithText("Protomaps © OpenStreetMap contributors").assertIsDisplayed()
        compose.onNodeWithTag(MAP_HOST_TAG).assertIsDisplayed()
    }

    @Test
    fun `online attribution comes from the loaded style`() {
        setMap(content = { RovaMapContent() })
        compose.waitForIdle()
        compose.runOnIdle { hosts.single().listener!!.onStyleLoaded("© OpenStreetMap contributors") }
        compose.onNodeWithText("© OpenStreetMap contributors").assertIsDisplayed()
    }

    @Test
    fun `style failure shows an error over the map without remounting it`() {
        setMap(content = { RovaMapContent() })
        compose.waitForIdle()
        compose.runOnIdle { hosts.single().listener!!.onStyleFailed() }
        compose.onNodeWithText("Map unavailable").assertIsDisplayed()
        assertEquals(1, hosts.size)
    }

    @Test
    fun `online map shows the OpenStreetMap credit before the style reports one`() {
        setMap(content = { RovaMapContent() })
        compose.waitForIdle()
        compose.onNodeWithText("© OpenStreetMap contributors").assertIsDisplayed()
    }

    @Test
    fun `style credit without OpenStreetMap gets the OSM credit appended`() {
        setMap(content = { RovaMapContent() })
        compose.waitForIdle()
        compose.runOnIdle { hosts.single().listener!!.onStyleLoaded("© Example Tiles") }
        compose.onNodeWithText("© Example Tiles · © OpenStreetMap contributors").assertIsDisplayed()
    }

    @Test
    fun `tapping the map credit opens the OpenStreetMap copyright page`() {
        setMap(content = { RovaMapContent(source = MapSource.OfflinePackageSource("r")) })
        compose.waitForIdle()
        compose.onNodeWithText("Protomaps © OpenStreetMap contributors").assertHasClickAction().performClick()
        assertEquals(listOf("https://www.openstreetmap.org/copyright"), opened)
    }
}
