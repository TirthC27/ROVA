package com.rova.app.ui

import android.util.Log
import kotlinx.coroutines.flow.MutableSharedFlow

import androidx.annotation.StringRes
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.ui.Alignment
import androidx.compose.ui.unit.dp
import com.rova.core.brand.RovaBrandMark
import com.rova.core.brand.RovaWordmark
import com.rova.core.designsystem.component.RovaBackground
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material3.Scaffold
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.rova.app.R
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.consumeWindowInsets
import androidx.compose.foundation.layout.safeDrawing
import androidx.compose.ui.graphics.luminance
import androidx.compose.ui.platform.LocalView
import androidx.compose.runtime.SideEffect
import androidx.core.view.WindowCompat
import com.rova.core.designsystem.component.RovaNavigationBar
import com.rova.core.designsystem.component.RovaNavigationItem
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.OfflineMapsRoute
import com.rova.core.navigation.OfflineViewerRoute
import com.rova.core.navigation.PointsWalletRoute
import com.rova.core.navigation.QuietNearbyRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.navigation.SetupPermissionsRoute
import com.rova.core.navigation.SetupThemeRoute
import com.rova.core.navigation.SignInRoute
import com.rova.core.navigation.StartRoute
import com.rova.core.navigation.TopLevelDestination
import kotlin.reflect.KClass

/**
 * App frame (Task 12): start gate, DEMO ribbon, global offline banner, session-expiry handling,
 * pending deep links and the bottom navigation (shown on the three tab roots only).
 */
@Composable
fun RovaAppShell(featureEntries: Set<FeatureEntry>, viewModel: AppShellViewModel) {
    val navController = rememberNavController()
    val unavailable = remember { MutableSharedFlow<RovaRoute>(extraBufferCapacity = 4) }
    val navigator = remember(navController) { NavControllerNavigator(navController) { unavailable.tryEmit(it) } }
    val backStackEntry by navController.currentBackStackEntryAsState()
    val currentDestination = backStackEntry?.destination
    val showBottomBar = TopLevelTab.entries.any { currentDestination.isOn(it.routeClass) }

    val startRoute by viewModel.startRoute.collectAsStateWithLifecycle()
    val fullBleed = currentDestination.isOn(SignInRoute::class) ||
        currentDestination.isOn(OfflineViewerRoute::class) || currentDestination.isOn(PointsWalletRoute::class)
    val view = LocalView.current
    val lightSurface = !fullBleed && RovaTheme.colors.background.luminance() > 0.5f
    SideEffect {
        val window = (view.context as? android.app.Activity)?.window ?: return@SideEffect
        if (android.os.Build.VERSION.SDK_INT >= 29) window.isNavigationBarContrastEnforced = false
        WindowCompat.getInsetsController(window, view).apply {
            isAppearanceLightStatusBars = lightSurface
            isAppearanceLightNavigationBars = lightSurface
        }
    }
    val isOnline by viewModel.isOnline.collectAsStateWithLifecycle()
    val pendingDeepLink by viewModel.pendingDeepLink.collectAsStateWithLifecycle()
    val sessionExpired by viewModel.sessionExpired.collectAsStateWithLifecycle()
    val snackbarHostState = remember { SnackbarHostState() }
    val expiredMessage = stringResource(R.string.session_expired_message)
    val unavailableMessage = stringResource(R.string.route_unavailable_message)

    // A screen that is not part of this build yet must never crash the app (see NavControllerNavigator).
    LaunchedEffect(Unit) {
        unavailable.collect { snackbarHostState.showSnackbar(unavailableMessage) }
    }

    // Start gate: leave StartRoute once the decision exists.
    LaunchedEffect(startRoute) {
        startRoute?.let { navigator.replaceAll(it) }
    }

    // Deep links wait until the user is past the start, sign-in and setup flow.
    LaunchedEffect(pendingDeepLink, currentDestination, startRoute) {
        val link = pendingDeepLink ?: return@LaunchedEffect
        if (startRoute != null && currentDestination != null && !currentDestination.isGateFlow()) {
            viewModel.onDeepLinkConsumed()
            navigator.navigate(link)
        }
    }

    LaunchedEffect(sessionExpired) {
        if (sessionExpired) {
            viewModel.onSessionExpiredHandled()
            navigator.replaceAll(SignInRoute)
            snackbarHostState.showSnackbar(expiredMessage)
        }
    }

    Scaffold(
        containerColor = RovaTheme.colors.background,
        contentWindowInsets = if (fullBleed) WindowInsets(0, 0, 0, 0) else WindowInsets.safeDrawing,
        snackbarHost = { SnackbarHost(snackbarHostState) },
        bottomBar = {
            if (showBottomBar) {
                RovaBottomBar(currentDestination = currentDestination, onSelect = { navigator.navigateToTopLevel(it.destination) })
            }
        },
    ) { padding ->
        Column(Modifier.padding(padding).consumeWindowInsets(padding).fillMaxSize()) {
            if (!fullBleed && !isOnline && startRoute != null) {
                RovaStatusBanner(
                    text = stringResource(R.string.offline_banner_title),
                    kind = StateViewKind.OFFLINE,
                    modifier = Modifier.fillMaxWidth(),
                )
            }
            NavHost(
                navController = navController,
                startDestination = StartRoute,
                modifier = Modifier.weight(1f),
            ) {
                // Blank while the system splash is kept on screen (setKeepOnScreenCondition).
                composable<StartRoute> { StartupArtwork() }
                featureEntries.forEach { entry -> with(entry) { register(navigator) } }
            }
        }
    }
}

@Composable
internal fun StartupArtwork() {
    RovaBackground {
        Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally) {
                RovaBrandMark(height = 72.dp, clearSpace = 0.dp)
                RovaWordmark(Modifier.padding(top = 22.dp), height = 34.dp, clearSpace = 0.dp, decorative = false)
            }
            Row(Modifier.padding(top = 240.dp), horizontalArrangement = Arrangement.spacedBy(12.dp),
                verticalAlignment = Alignment.CenterVertically) {
                repeat(5) { index ->
                    val distance = kotlin.math.abs(index - 2)
                    Box(Modifier.size((7 - distance * 2).dp)
                        .background(RovaTheme.colors.primary.copy(alpha = 1f - distance * .36f), CircleShape))
                }
            }
        }
    }
}

private val gateFlowRoutes: List<KClass<out RovaRoute>> = listOf(
    StartRoute::class, IntroRoute::class, SignInRoute::class,
    SetupNameRoute::class, SetupThemeRoute::class, SetupPermissionsRoute::class,
)

private fun NavDestination.isGateFlow(): Boolean = gateFlowRoutes.any { isOn(it) }

private enum class TopLevelTab(
    val destination: TopLevelDestination,
    val routeClass: KClass<out RovaRoute>,
    @StringRes val label: Int,
    val icon: ImageVector,
) {
    EXPLORE(TopLevelDestination.EXPLORE, ExploreRoute::class, R.string.nav_explore, Icons.Outlined.Home),
    QUIET_NEARBY(TopLevelDestination.QUIET_NEARBY, QuietNearbyRoute::class, R.string.nav_quiet_nearby, Icons.Outlined.Explore),
    OFFLINE_MAPS(TopLevelDestination.OFFLINE_MAPS, OfflineMapsRoute::class, R.string.nav_offline_maps, Icons.Outlined.Download),
}

@Composable
private fun RovaBottomBar(currentDestination: NavDestination?, onSelect: (TopLevelTab) -> Unit) {
    RovaNavigationBar {
        TopLevelTab.entries.forEach { tab ->
            RovaNavigationItem(
                selected = currentDestination.isOn(tab.routeClass),
                onClick = { onSelect(tab) },
                icon = tab.icon,
                label = stringResource(tab.label),
            )
        }
    }
}

private fun NavDestination?.isOn(route: KClass<out RovaRoute>): Boolean =
    this?.hierarchy?.any { it.hasRoute(route) } == true

/**
 * [onUnavailable] is called instead of crashing when [route] has no registered destination in this
 * build (Navigation throws IllegalArgumentException). Every approved route gets a screen; the guard
 * only keeps partially built builds usable.
 */
internal class NavControllerNavigator(
    private val navController: NavHostController,
    private val onUnavailable: (RovaRoute) -> Unit = {},
) : RovaNavigator {
    override fun navigate(route: RovaRoute) {
        try {
            navController.navigate(route)
        } catch (missing: IllegalArgumentException) {
            Log.w("RovaNavigation", "No destination registered for ${route::class.simpleName}")
            onUnavailable(route)
        }
    }

    override fun navigateToTopLevel(destination: TopLevelDestination) {
        navController.navigate(destination.route) {
            // The gate replaces StartRoute with ExploreRoute, so Explore is the tab-root anchor.
            popUpTo<ExploreRoute> { saveState = true }
            launchSingleTop = true
            restoreState = true
        }
    }

    override fun replaceAll(route: RovaRoute) {
        navController.navigate(route) {
            popUpTo(navController.graph.id) { inclusive = true }
            launchSingleTop = true
        }
    }

    override fun back() {
        navController.popBackStack()
    }
}
