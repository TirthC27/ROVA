package com.rova.app

import android.graphics.Bitmap
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.runtime.*
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.InstalledPackage
import com.rova.core.maps.di.MapsModule
import com.rova.core.maps.offline.LocalPlace
import com.rova.core.maps.offline.db.OfflinePackageEntity
import com.rova.core.maps.ui.MapControls
import com.rova.core.model.*
import com.rova.core.network.dto.*
import com.rova.feature.footprints.RewardCatalogue
import com.rova.feature.offlinemaps.*
import java.io.File
import java.util.UUID
import kotlinx.coroutines.runBlocking
import org.json.JSONObject
import org.junit.Assume.assumeTrue
import org.junit.Test

/** Opt-in with private test inputs in files/design-qa. No map data or account details in the APK. */
class CatalogueRouteCaptureTest {
    @Test fun capture() {
        assumeTrue(InstrumentationRegistry.getArguments().getString("captureCatalogueRoutes") == "yes")
        val inst = InstrumentationRegistry.getInstrumentation()
        val ctx = inst.targetContext
        val dir = File(ctx.filesDir, "design-qa")
        val catalog = JSONObject(File(dir,"catalogue.json").readText())
        val items = catalog.getJSONArray("items")
        val data = RewardCatalogueDto(catalog.getInt("balance"), catalog.getInt("reserved"), List(items.length()) {
            val row = items.getJSONObject(it)
            RewardDto(row.getString("code"), row.getString("title"), row.getInt("price"),
                row.getString("conditions"), row.getBoolean("available"))
        }, emptyList())
        fun save(name: String, delay: Long = 2100) {
            Thread.sleep(delay)
            inst.waitForIdleSync()
            val image = requireNotNull(inst.uiAutomation.takeScreenshot())
            File(dir, "$name-${image.height}.png").outputStream().use { check(image.compress(Bitmap.CompressFormat.PNG, 100, it)); it.fd.sync() }
            image.recycle()
        }
        val db = MapsModule.offlineMapsDatabase(ctx)
        val dao = db.packages()
        val only = androidx.test.platform.app.InstrumentationRegistry.getArguments().getString("region")
        runBlocking {
            dao.all().filter { it.localPath?.startsWith(dir.absolutePath + "/") == true && it.key == it.regionId }
                .forEach { dao.delete(it.key) }
        }
        val keys = mutableListOf<String>()
        try {
            ActivityScenario.launch(MainActivity::class.java).use { scenario ->
                var look by mutableStateOf(VisualTheme.MOUNTAIN)
                var current by mutableStateOf<InstalledPackage?>(null)
                var session by mutableStateOf<RouteSession?>(null)
                val controls = MapControls()
                scenario.onActivity { activity ->
                    activity.enableEdgeToEdge()
                    activity.setContent {
                        RovaTheme(visualTheme = look) {
                            val pkg = current
                            if (pkg == null) RewardCatalogue(data, false, null, null, {}, {}, {}, {}, { _,_,_ -> })
                            else OfflineMapSurface(pkg, ViewerState(regionName = pkg.regionId), controls, session,
                                null, 0.dp, {}, {}) {}
                        }
                    }
                }
                save("Rewards-Mountain", 4000)
                scenario.onActivity { look = VisualTheme.BEACH }
                save("Rewards-Beach", 3200)
                fun point(name: String, lat: Double, lon: Double) = LocalPlace(name, Coordinates(lat,lon), "place")
                val regions = mapOf(
                    "Manali" to (point("Post Office Manali",32.2437986,77.1883245) to point("Cottage Cold Corner",32.2570747,77.1776684)),
                    "Goa" to (point("Old Bus Stand",15.2741821,73.9572573) to point("Margao Market",15.2854284,73.9580290)),
                    "Mumbai" to (point("Churchgate",18.9319334,72.8271436) to point("Ideal Corner",18.9349624,72.8342167)),
                )
                for ((region, pair) in regions) {
                    if (only != null && region != only) continue
                    val folder = File(dir, region)
                    val id = UUID.randomUUID().toString()
                    val size = File(folder,"tiles.pmtiles").length()
                    check(size > 0)
                    val header = File(folder,"routes.tsv").bufferedReader().use { it.readLine().split('\t') }
                    val b = GeoBounds(header[1].toDouble(), header[2].toDouble(),header[3].toDouble(),header[4].toDouble())
                    val credit = "© OpenStreetMap contributors · Protomaps"
                    val row = OfflinePackageEntity(id,id,region,"1",id,"pmtiles","mvt",0,15,OfflinePackageState.INSTALLED,
                        size,size,"",credit,"ODbL",null,b.south,b.west,b.north,b.east,folder.absolutePath,1,null,null,1,1)
                    runBlocking { dao.insertPackage(row) }
                    keys.add(id)
                    val pkg = InstalledPackage(id,"1",folder.absolutePath,credit,"ODbL",b,0,15)
                    val trip = RouteSession(pair.first, pair.second)
                    scenario.onActivity { current = pkg; session = trip }
                    Thread.sleep(2200)
                    for (theme in VisualTheme.entries) {
                        val tag = "$region-${theme.name.lowercase()}"
                        scenario.onActivity { look = theme; trip.walking = false }
                        Thread.sleep(1200)
                        check(trip.plan != null) { "$tag ${trip.status}" }
                        save("$tag-driving",1800)
                        scenario.onActivity { trip.walking = true }
                        save("$tag-walking",2500)
                        check(trip.plan != null) { "$tag ${trip.status}" }
                        scenario.onActivity { controls.zoom(1.5) }
                        save("$tag-street")
                    }
                    if (region == "Manali") {
                        scenario.onActivity { trip.swap() }
                        save("Manali-swap")
                        scenario.onActivity { trip.destination = regions.getValue("Goa").second }
                        save("Manali-no-route")
                        scenario.onActivity {
                            current = pkg.copy(directory = dir.absolutePath)
                            session = RouteSession(pair.first, pair.second)
                        }
                        save("Manali-missing-graph")
                        check(session?.plan == null)
                    }
                }
            }
        } finally {
            runBlocking { keys.forEach { dao.delete(it) } }
            db.close()
        }
    }
}
