@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.onSizeChanged
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.core.ui.*
import com.rova.feature.footprints.*
import com.rova.feature.localawareness.*
import java.io.File
import java.time.Instant
import java.time.LocalDate
import org.junit.Test

class PhaseTwoCaptureTest {
    @Test fun boards() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            InstrumentationRegistry.getArguments().getString("phaseTwo") == "true")
        val inst = InstrumentationRegistry.getInstrumentation()
        val context = inst.targetContext
        val output = context.filesDir
        val metrics = File(output, "dimensions.csv")
        metrics.writeText("theme,card,sample,width,height\n")
        StickerRegistry.all.forEach { sticker ->
            listOf(sticker.mountain, sticker.beach).forEach { id ->
                val image = checkNotNull(BitmapFactory.decodeResource(context.resources, id))
                check(image.width == image.height && image.hasAlpha())
                image.recycle()
            }
        }
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            for (theme in listOf(VisualTheme.MOUNTAIN, VisualTheme.BEACH)) {
                val categories = listOf(LocalAwarenessCategory(LocalAwarenessCategoryCode.EXPENSES, "Payments"),
                    LocalAwarenessCategory(LocalAwarenessCategoryCode.FOOD, "Local tips"))
                val photos = listOf("file:///android_asset/nearby/Rajbagh_view_Goa.JPG",
                    "file:///android_asset/nearby/Butterflybeach.jpg")
                val tips = List(4) { i ->
                    LocalAwarenessTip("tip$i", categories[i % 2], "Local advice",
                        when (i) {
                            0 -> "Carry cash near the beach."
                            1 -> "Some shacks open later (around 11 AM)."
                            else -> "Check with the driver before boarding. ".repeat(3).take(80)
                        }, if (i % 2 == 0) "Rajbagh, South Goa" else "Agonda, South Goa",
                        Coordinates(15.1, 74.0), null, null, if (i % 2 == 0) photos[i / 2] else null,
                        listOf("Anaya Shah", "Rohan Desai", "An unusually long contributor name for testing", null)[i],
                        true, TipVotes(124 - i * 23, 9 - i, null), Instant.now(), Instant.now().plusSeconds(3000),
                        false, listOf(null, "beach_shack", null, "invalid")[i])
                }
                val items = List(4) { i ->
                    CommunityFootprint("post$i", DestinationSummary("dest$i", if (i % 2 == 0) "Rajbagh Beach" else "Butterfly Beach",
                        "South Goa", null, null, null, null, null), setOf(ExperienceTag.PEACEFUL),
                        if (i > 1) "A peaceful stretch of coast near the rocks. ".repeat(3).take(100)
                        else if (i == 0) "Peaceful just after sunrise." else "A quieter stretch near the rocks.",
                        tips[i].photoUrl, i < 2, LocalDate.of(2026, 12, 13 - i), 34, 27, emptySet(),
                        if (i == 1) "beach" else null)
                }
                fun render(name: String, content: @Composable () -> Unit) {
                    scenario.onActivity { activity ->
                        activity.setContent {
                            RovaTheme(visualTheme = theme) {
                                Box(Modifier.fillMaxSize().background(RovaTheme.colors.background).safeDrawingPadding()) { content() }
                            }
                        }
                    }
                    inst.waitForIdleSync()
                    Thread.sleep(when (name) { "" -> 500; "local0" -> 4200; else -> 2000 })
                    if (name.isNotEmpty()) {
                        val shot = checkNotNull(inst.uiAutomation.takeScreenshot())
                        File(output, "${theme}_$name.png").outputStream().use { check(shot.compress(Bitmap.CompressFormat.PNG, 100, it)) }
                        shot.recycle()
                    }
                }
                for (sample in 0..1) {
                    val area = if (sample == 0) "South Goa" else "Canacona"
                    val order = if (sample == 0) listOf(0, 1, 2, 3) else listOf(3, 2, 1, 0)
                    render("local$sample") {
                        LocalAwarenessContent(LocalAwarenessUiState(areaName = area, categories = categories,
                            feed = UiState.Content(TipFeed(order.map(tips::get), null))),
                            LocalAwarenessActions({}, {}, {}, {}), {}, { _, _ -> }, {}, {}, {}, {})
                    }
                    render("community$sample") {
                        CommunityContent(CommunityFootprintsUiState(sort = CommunityFootprintSort.NEARBY,
                            areaName = area, signedIn = true, pointsBalance = 19,
                            feed = UiState.Content(FootprintList(order.map(items::get), null))),
                            FootprintsActions({}, {}, {}, {}, {}, {}, {}), remember { SnackbarHostState() },
                            {}, {}, { _, _ -> }, {})
                    }
                    for (local in listOf(true, false)) render("") {
                        Column(Modifier.fillMaxWidth().padding(horizontal = ContributionSizes.inset)) {
                            for (i in 2 * sample..2 * sample + 1) {
                                val type = (if (local) "local" else "community") + if (i % 2 == 0) "Photo" else "Sticker"
                                Box(Modifier.onSizeChanged { metrics.appendText("$theme,$type,$sample,${it.width},${it.height}\n") }) {
                                    when {
                                        local && i % 2 == 0 -> LocalAwarenessPhotoCard(tips[i], true, {}) {}
                                        local -> LocalAwarenessStickerCard(tips[i], true, {}) {}
                                        i % 2 == 0 -> CommunityFootprintPhotoCard(items[i], true, {}) {}
                                        else -> CommunityFootprintStickerCard(items[i], true, {}) {}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
