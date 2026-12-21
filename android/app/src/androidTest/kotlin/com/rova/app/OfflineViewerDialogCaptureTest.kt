package com.rova.app

import androidx.activity.compose.setContent
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.rememberNavController
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.app.ui.NavControllerNavigator
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.OfflineViewerRoute
import com.rova.core.navigation.PlusUpgradeRoute
import kotlinx.coroutines.delay
import org.junit.Assume.assumeTrue
import org.junit.Test

/** Opt-in visual fixture. Opens the real locked-state dialog without changing account entitlements. */
class OfflineViewerDialogCaptureTest {
    @Test fun terrainDialog() {
        val args = InstrumentationRegistry.getArguments()
        val region = args.getString("viewerRegion").orEmpty()
        assumeTrue(region.isNotBlank())
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                activity.setContent {
                    RovaTheme(visualTheme = VisualTheme.MOUNTAIN) {
                        val controller = rememberNavController()
                        val navigator = remember(controller) { NavControllerNavigator(controller) }
                        NavHost(controller, startDestination = OfflineViewerRoute(region)) {
                            activity.featureEntries.forEach { entry -> with(entry) { register(navigator) } }
                        }
                        LaunchedEffect(controller) {
                            delay(3000)
                            navigator.navigate(PlusUpgradeRoute("TERRAIN_3D"))
                        }
                    }
                }
            }
            Thread.sleep(8500)
            val instrumentation = InstrumentationRegistry.getInstrumentation()
            val bitmap = requireNotNull(instrumentation.uiAutomation.takeScreenshot())
            val dir = instrumentation.targetContext.filesDir
            java.io.File(dir, "viewer-plus-${bitmap.height}.png").outputStream().use {
                check(bitmap.compress(android.graphics.Bitmap.CompressFormat.PNG, 100, it))
            }
            bitmap.recycle()
        }
    }
}
