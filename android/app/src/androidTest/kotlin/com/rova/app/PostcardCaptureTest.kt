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

import com.rova.feature.creator.*

class PostcardCaptureTest {
    // Only run with a disposable demo database and local API.
    private fun savedPosts(vm: LeaveFootprintViewModel, uploadId: String): List<CommunityFootprint> {
        val repository = LeaveFootprintViewModel::class.java.getDeclaredField("footprints").apply {
            isAccessible = true
        }.get(vm) as com.rova.core.data.repository.FootprintRepository
        val args = InstrumentationRegistry.getArguments()
        val context = InstrumentationRegistry.getInstrumentation().targetContext
        val records = File(context.filesDir, "audit-records.txt")
        val centre = Coordinates(15.019516, 74.001642)
        return kotlinx.coroutines.runBlocking {
            if (args.getString("isolatedSave") == "rova_ui_audit") {
                check(BuildConfig.DEMO_API_BASE_URL == "http://127.0.0.1:8000")
                val ids = listOf(null, "mountains", "beach", null).mapIndexed { i, stamp ->
                    val draft = FootprintDraft("ace8b1cc-45fd-4f79-a0c2-8ee4cf701954", centre, 12.0,
                        java.time.Instant.now(), setOf(ExperienceTag.PEACEFUL),
                        if (i == 0) "A quiet and clean beach, perfect for a relaxed evening walk." else null,
                        true, stamp, uploadId.takeIf { i == 0 })
                    val result = repository.create(draft, "audit-$uploadId-$i")
                    check(result is com.rova.core.common.result.DataResult.Success) { result.toString() }
                    result.data.id
                }
                records.writeText(ids.joinToString("\n"))
            }
            val ids = records.readLines()
            val list = repository.community(AreaSelection.DeviceLocation(centre, 12f), destinationId = "ace8b1cc-45fd-4f79-a0c2-8ee4cf701954")
            check(list is com.rova.core.common.result.DataResult.Success)
            ids.map { id ->
                check(list.data.items.any { it.id == id })
                val result = repository.communityFootprint(id)
                check(result is com.rova.core.common.result.DataResult.Success)
                result.data
            }.also {
                check(it[0].photoUrl?.endsWith("/$uploadId") == true)
                check(it[1].stickerId == "mountains" && it[2].stickerId == "beach")
                check(it[3].photoUrl == null && it[3].stickerId == null)
            }
        }
    }

    @Test fun boards() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            InstrumentationRegistry.getArguments().getString("refine") == "true")
        val inst = InstrumentationRegistry.getInstrumentation()
        val context = inst.targetContext
        val output = context.filesDir

        lateinit var controller: androidx.navigation.NavHostController
        val nav = object : RovaNavigator {
            override fun navigate(route: RovaRoute) { controller.navigate(route) }
            override fun navigateToTopLevel(destination: TopLevelDestination) {}
            override fun replaceAll(route: RovaRoute) {}
            override fun back() { controller.popBackStack() }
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
                val source = readCropSource(context, uri)
                val format = CropFormat.Standard
                val crop = cropRect(source, format, 1f, androidx.compose.ui.geometry.Offset(source.width/2f, source.height/2f))
                val id = "capture"
                val cached = File(context.cacheDir, "capture.jpg")
                cached.writeBytes(encodeCrop(source, crop, format))
                source.recycle()
                val uploaded = File(context.filesDir, "crop-test-id").takeIf { it.exists() }?.readText()
                upload.restorePreview(id, if (uploaded != null) "${BuildConfig.DEMO_API_BASE_URL}/api/v1/media/$uploaded"
                    else android.net.Uri.fromFile(cached).toString())
                val photo = checkNotNull(upload.previewFor(id))
                val args = InstrumentationRegistry.getArguments()
                val audit = args.getString("audit") == "true"
                val saved = if (audit) savedPosts(footprint, checkNotNull(uploaded)) else null
                if (args.getString("isolatedSave") != null) return
                for (theme in listOf(VisualTheme.MOUNTAIN, VisualTheme.BEACH)) {
                    val mode = if (theme == VisualTheme.MOUNTAIN) Appearance.DARK else Appearance.LIGHT
                    fun capture(name: String) {
                        Thread.sleep(if (name == "Default" || name == "Add" || name == "Photo" || name == "Selected") 2250 else 1050)
                        val shot = checkNotNull(inst.uiAutomation.takeScreenshot())
                        File(output, "post_${theme}_$name.png").outputStream().use {
                            check(shot.compress(Bitmap.CompressFormat.PNG, 100, it))
                        }
                        shot.recycle()
                    }
                    fun show(content: @Composable () -> Unit) {
                        scenario.onActivity { activity ->
                            androidx.core.view.WindowCompat.getInsetsController(activity.window, activity.window.decorView).apply {
                                isAppearanceLightStatusBars = mode == Appearance.LIGHT
                                isAppearanceLightNavigationBars = mode == Appearance.LIGHT
                            }
                            activity.setContent {
                                RovaTheme(visualTheme = theme, appearance = mode) {
                                    CompositionLocalProvider(
                                        androidx.compose.material3.LocalContentColor provides RovaTheme.colors.textPrimary,
                                        com.rova.core.designsystem.LocalPrivatePreview provides true
                                    ) {
                                        Box(Modifier.fillMaxSize().background(RovaTheme.colors.background).safeDrawingPadding()) {
                                            content()
                                        }
                                    }
                                }
                            }
                        }
                        inst.waitForIdleSync()
                    }
                    fun tap(x: Float, y: Float) {
                        val device = inst.uiAutomation
                        val time = android.os.SystemClock.uptimeMillis()
                        for (action in listOf(0,1)) {
                            val event = android.view.MotionEvent.obtain(time, time+action*55,action,x,y,0)
                            event.source = android.view.InputDevice.SOURCE_TOUCHSCREEN
                            device.injectInputEvent(event,true)
                            event.recycle()
                        }
                    }
                    val section = args.getString("section")
                    if (section == null || section == "creator" || section == "program") {
                    show {
                        controller = androidx.navigation.compose.rememberNavController()
                        androidx.navigation.compose.NavHost(controller, startDestination = CreatorProgramRoute) {
                            with(CreatorFeatureEntry()) { register(nav) }
                        }
                    }
                    Thread.sleep(850)
                    if (section == "program") {
                        Thread.sleep(1550)
                        capture("Program")
                        continue
                    }
                    capture("Program")
                    val frame = inst.uiAutomation.takeScreenshot()
                    val height = frame.height
                    frame.recycle()
                    inst.uiAutomation.executeShellCommand("input swipe 450 900 450 290 330").close()
                    capture("Route")
                    val width = context.resources.displayMetrics.widthPixels.toFloat()
                    val actionY = height - 60f * context.resources.displayMetrics.density
                    tap(width / 2, actionY)
                    Thread.sleep(800)
                    scenario.onActivity { check(controller.currentDestination?.route?.contains("Application") == true) }
                    Thread.sleep(750)
                    scenario.onActivity {
                        val vm = ViewModelProvider(controller.currentBackStackEntry!!)[CreatorApplicationViewModel::class.java]
                        vm.onFullName("Mira Rao")
                        vm.onEmail("mira@example.com")
                        vm.onInstagram("@miratravels")
                        vm.onX("@miratravels")
                        vm.onAudience(AudienceRange.FROM_10K_TO_50K)
                    }
                    capture("Details")
                    if (height < 1400) {
                        tap(240f,800f)
                        capture("Keyboard")
                        scenario.onActivity { it.window.insetsController?.hide(android.view.WindowInsets.Type.ime()) }
                        Thread.sleep(850)
                    }
                    tap(width * .72f, actionY)
                    capture("Social")
                    tap(width * .72f, actionY)
                    capture("Review")
                    tap(width * .21f, actionY)
                    Thread.sleep(580)
                    scenario.onActivity { nav.back() }
                    Thread.sleep(700)
                    }
                    if (section == "creator") continue
                    scenario.onActivity {
                        footprint.onMedia(null,null)
                        footprint.onReview("")
                        if (ExperienceTag.PEACEFUL in footprint.state.value.tags) footprint.toggleTag(ExperienceTag.PEACEFUL)
                    }
                    show { LeaveFootprintScreen({}, {}) }
                    capture("Default")
                    scenario.onActivity {
                        footprint.onMedia(if (theme == VisualTheme.MOUNTAIN) "mountains" else "beach",null)
                        footprint.toggleTag(ExperienceTag.PEACEFUL)
                        footprint.onReview("A peaceful sunset spot with a clean beach and a calming vibe.")
                    }
                    capture("Add")
                    inst.uiAutomation.executeShellCommand("input swipe 450 850 450 270 400").close()
                    capture("Sharing")
                    scenario.onActivity { footprint.onMedia(null, id) }
                    show { key("photo") { LeaveFootprintScreen({}, {}) } }
                    capture("Selected")
                    scenario.onActivity { footprint.onMedia("footprints", null) }
                    show {
                        Column(Modifier.fillMaxSize().padding(16.dp)) {
                            val state by footprint.state.collectAsState()
                            val destination = (state.destination as UiState.Content).data
                            DraftStamp(destination, state.copy(share = true), null)
                            DraftStamp(destination, state.copy(stickerId = null), photo)
                        }
                    }
                    capture("Previews")
                    if (saved != null) {
                        fun reopen(index: Int) {
                            val record = saved[index]
                            show {
                                key(record.id) {
                                    controller = androidx.navigation.compose.rememberNavController()
                                    androidx.navigation.compose.NavHost(controller,
                                        startDestination = CommunityFootprintDetailRoute(record.id)) {
                                        with(FootprintsFeatureEntry()) { register(nav) }
                                    }
                                }
                            }
                            Thread.sleep(700)
                            scenario.onActivity {
                                val vm = ViewModelProvider(controller.currentBackStackEntry!!)[CommunityFootprintDetailViewModel::class.java]
                                check((vm.state.value.item as? UiState.Content)?.data == record)
                            }
                        }
                        reopen(3)
                        capture("NoMedia")
                        for (hasPhoto in listOf(true, false)) {
                            reopen(if (hasPhoto) 0 else if (theme == VisualTheme.MOUNTAIN) 1 else 2)
                            capture(if (hasPhoto) "Photo" else "Sticker")
                            inst.uiAutomation.executeShellCommand("input swipe 450 850 450 270 400").close()
                            capture(if (hasPhoto) "Reactions" else "Footer")
                        }
                        continue
                    }
                    val place = (footprint.state.value.destination as UiState.Content).data
                    show {
                        val item = CommunityFootprint("media-free", place, emptySet(), null, null, false,
                            LocalDate.of(2026,12,10),0,0,emptySet())
                        DetailPage({},remember { SnackbarHostState() }) { DetailContent(item, true, {}, {}) }
                    }
                    capture("NoMedia")
                    for (hasPhoto in listOf(true,false)) {
                        val item = CommunityFootprint("preview", place, setOf(ExperienceTag.PEACEFUL),
                            if (hasPhoto) "A quiet and clean beach, perfect for a relaxed evening walk." else null,
                            photo.takeIf { hasPhoto }, true, LocalDate.of(2026,12,10),2,4,emptySet(),
                            if (hasPhoto) null else if (theme == VisualTheme.MOUNTAIN) "mountains" else "beach")
                        show { key(hasPhoto) { DetailPage({},remember { SnackbarHostState() }) { DetailContent(item,true,{},{}) } } }
                        capture(if (hasPhoto) "Photo" else "Sticker")
                        inst.uiAutomation.executeShellCommand("input swipe 450 850 450 270 400").close()
                        capture(if (hasPhoto) "Reactions" else "Footer")
                    }
                }
            } finally {
                File(context.cacheDir, "capture.jpg").delete()
                resolver.delete(uri, null, null)
            }
        }
    }
}
