@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.graphics.Bitmap
import com.rova.core.navigation.*
import com.rova.feature.quietnearby.*
import com.rova.feature.explore.*
import androidx.lifecycle.ViewModelProvider
import androidx.compose.ui.unit.dp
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

class RefinementCaptureTest {
    @Test fun boards() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            InstrumentationRegistry.getArguments().getString("refine") == "true")
        val inst = InstrumentationRegistry.getInstrumentation()
        val context = inst.targetContext
        val output = context.filesDir

        val nav = object : RovaNavigator {
            override fun navigate(route: RovaRoute) {}
            override fun navigateToTopLevel(destination: TopLevelDestination) {}
            override fun replaceAll(route: RovaRoute) {}
            override fun back() {}
        }
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            Thread.sleep(2400)
            scenario.onActivity {
                val vm = ViewModelProvider(it)[LeaveFootprintViewModel::class.java]
                vm.onReview("Calm, clean and perfect for a slow evening by the sea.")
                vm.toggleTag(ExperienceTag.PEACEFUL)
                vm.onMedia("quiet_place", null)
            }
            lateinit var upload: ContributionUpload
            lateinit var footprint: LeaveFootprintViewModel
            scenario.onActivity {
                upload = ViewModelProvider(it)[ContributionUpload::class.java]
                footprint = ViewModelProvider(it)[LeaveFootprintViewModel::class.java]
            }
            val resolver = context.contentResolver
            val uri = checkNotNull(resolver.insert(android.provider.MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
                android.content.ContentValues().apply {
                    put("_display_name", "ROVA test beach.jpg")
                    put("mime_type", "image/jpeg")
                    put("is_pending", 1)
                }))
            try {
                resolver.openOutputStream(uri)!!.use { stream ->
                    context.assets.open("nearby/Butterflybeach.jpg").use { it.copyTo(stream) }
                }
                val id = "local-preview"
                upload.restorePreview(id, uri.toString())
            for (theme in listOf(VisualTheme.BEACH, VisualTheme.MOUNTAIN)) {
                for (mode in listOf(Appearance.LIGHT, Appearance.DARK)) {
                    fun render(name: String, content: @Composable () -> Unit) {
                        if (InstrumentationRegistry.getArguments().getString("draftsOnly") == "true" &&
                            name !in listOf("Footprint", "Photo")) return
                        scenario.onActivity { activity ->
                            activity.setContent {
                                RovaTheme(visualTheme = theme, appearance = mode) {
                                    CompositionLocalProvider(
                                        androidx.compose.material3.LocalContentColor provides RovaTheme.colors.textPrimary,
                                        com.rova.core.designsystem.LocalPrivatePreview provides true
                                    ) {
                                        Box(Modifier.fillMaxSize().background(RovaTheme.colors.background)
                                            .safeDrawingPadding().padding(bottom = if (name in listOf("Explore","Quiet","Maps")) 70.dp else 0.dp)) {
                                            content()
                                        }
                                    }
                                }
                            }
                        }
                        inst.waitForIdleSync()
                        Thread.sleep(if (name in listOf("Local", "Quiet", "Explore") && theme == VisualTheme.BEACH && mode == Appearance.LIGHT) 5200 else 1050)
                        val shot = checkNotNull(inst.uiAutomation.takeScreenshot())
                        File(output, "ref_${theme}_${mode}_$name.png").outputStream().use {
                            check(shot.compress(Bitmap.CompressFormat.PNG, 100, it))
                        }
                        shot.recycle()
                    }
                    render("Explore") { ExploreRouteScreen(ExploreActions({}, {}, {}, {}, {}, {}, {}, {}, {})) }
                    render("Quiet") { QuietNearbyRouteScreen(QuietNearbyActions({}, {}, {}, {}, {}, {}, {})) }
                    render("Maps") {
                        Column {
                            MainTabHeader(onProfile = {})
                            com.rova.feature.offlinemaps.LibraryTitle()
                            RovaSearchPill("Search regions", onClick = {})
                            com.rova.feature.offlinemaps.EmptyLibrary({})
                        }
                    }
                    render("Settings") { com.rova.feature.settings.SettingsScreen(nav) }
                    render("Creator") { com.rova.feature.creator.CreatorApplicationSheet(nav) }
                    render("Local") { LocalAwarenessRouteScreen(LocalAwarenessActions({}, {}, {}, {})) }
                    render("Tip") {
                        val food = LocalAwarenessCategoryCode.FOOD
                        PostTipSheet(PostTipUiState(category = food, signedIn = true, consentGranted = true,
                            title = "Lunch", body = "The beach cafés open around eleven.", locationLabel = "South Goa",
                            stickerId = "local_food"), listOf(LocalAwarenessCategory(food, "Food")),
                            {}, {}, {}, {}, { _, _ -> }, {}, {}, {}, {})
                    }
                    scenario.onActivity { footprint.onMedia("quiet_place", null) }
                    render("Footprint") { LeaveFootprintScreen({}, {}) }
                    if (id != null) {
                        scenario.onActivity { footprint.onMedia(null, id) }
                        render("Photo") { LeaveFootprintScreen({}, {}) }
                    }
                }
            }
            } finally {
                resolver.delete(uri, null, null)
            }
        }
    }
}
