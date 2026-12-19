@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.graphics.Bitmap
import androidx.activity.compose.setContent
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import com.rova.feature.plus.PurchaseResult
import com.rova.feature.plus.PurchaseStatus
import com.rova.feature.setup.*
import androidx.compose.runtime.collectAsState
import com.rova.core.common.ui.UiState
import com.rova.core.model.WishlistItem
import com.rova.feature.explore.*
import com.rova.feature.quietnearby.*
import com.rova.feature.wishlist.*
import org.junit.Test
import java.io.File

/** Opt-in emulator evidence only. No profile writes or transactions. */
class DesignCaptureTest {
    @Test fun captureIsolatedStates() {
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            InstrumentationRegistry.getArguments().getString("captureBoards") == "true")
        val instrumentation = InstrumentationRegistry.getInstrumentation()
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            fun capture(name: String, screen: @Composable () -> Unit) {
                scenario.onActivity { activity ->
                    activity.setContent {
                        RovaTheme {
                            Box(Modifier.fillMaxSize().background(RovaTheme.colors.background).safeDrawingPadding()) {
                                screen()
                            }
                        }
                    }
                }
                instrumentation.waitForIdleSync()
                Thread.sleep(if (name == "mountain") 5500 else 1100)
                val target = File(instrumentation.targetContext.filesDir, "$name.png")
                val bitmap = checkNotNull(instrumentation.uiAutomation.takeScreenshot())
                target.outputStream().use { check(bitmap.compress(Bitmap.CompressFormat.PNG, 100, it)) }
                bitmap.recycle()
            }
            capture("startup") { com.rova.app.ui.StartupArtwork() }
            capture("loading") { ExploreScreen(ExploreUiState(), ExploreActions({}, {}, {}, {}, {}, {}, {}, {}, {}), {}, {}) }
            capture("mountain") {
                RovaTheme(visualTheme = VisualTheme.MOUNTAIN) {
                    QuietNearbyRouteScreen(QuietNearbyActions({}, {}, {}, {}, {}, {}, {}))
                }
            }
            capture("populated") {
                val model = androidx.lifecycle.viewmodel.compose.viewModel<QuietNearbyViewModel>()
                val content = model.state.collectAsState().value.content
                val items = (content as? UiState.Content)?.data?.favourites?.map {
                    WishlistItem(it, java.time.Instant.now(), false)
                }
                WishlistContent(WishlistUiState(items = items), {}, {}, {}, {}, {}, {}, {}, {}, {}, {})
            }
            capture("name") { SetupNameContent(SetupNameUiState(name = "Tirth Chudasama", problem = null), {}, {}, {}) }
            capture("theme") { SetupThemeContent(SetupThemeUiState(selected = VisualTheme.BEACH), {}, {}, {}) }
            capture("permission") { SetupPermissionsContent(SetupPermissionsUiState(), true, {}, {}, {}, {}, {}) }
            capture("location") { RovaStateView(StateViewKind.PERMISSION_DENIED, actionLabel = "Choose area", onAction = {}) }
            capture("error") { RovaStateView(StateViewKind.ERROR, actionLabel = "Try again", onAction = {}) }
            capture("offlineState") { RovaStateView(StateViewKind.OFFLINE, actionLabel = "Open offline maps", onAction = {}) }
            listOf("success" to PurchaseStatus.Granted(null, true), "failure" to PurchaseStatus.Failed(true)).forEach { (name, result) ->
                capture(name) {
                    Box(Modifier.fillMaxSize().background(Color.Black.copy(alpha = .45f)).padding(22.dp),
                        contentAlignment = Alignment.Center) {
                        PurchaseResult(result, {}, {}, {}, {})
                    }
                }
            }
        }
    }
}
