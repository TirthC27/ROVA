package com.rova.app.ui

import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBars
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material3.Icon
import androidx.compose.material3.NavigationBar
import androidx.compose.material3.NavigationBarItem
import androidx.compose.material3.NavigationBarItemDefaults
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.navigation.NavDestination
import androidx.navigation.NavDestination.Companion.hasRoute
import androidx.navigation.NavDestination.Companion.hierarchy
import androidx.navigation.NavGraph.Companion.findStartDestination
import androidx.navigation.NavHostController
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.currentBackStackEntryAsState
import androidx.navigation.compose.rememberNavController
import com.rova.app.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.OfflineMapsRoute
import com.rova.core.navigation.QuietNearbyRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.TopLevelDestination
import kotlin.reflect.KClass

/**
 * App frame: bottom navigation (Explore, Quiet Nearby, Offline) shown on top-level screens
 * only, and a NavHost that hosts every feature's registered destinations.
 * Task 12 (Lane A) adds the start gate, session-expired handling, offline banner and deep links.
 */
@Composable
fun RovaAppShell(featureEntries: Set<FeatureEntry>, isDemo: Boolean) {
    val navController = rememberNavController()
    val navigator = remember(navController) { NavControllerNavigator(navController) }
    val backStackEntry by navController.currentBackStackEntryAsState()
    val currentDestination = backStackEntry?.destination
    val showBottomBar = TopLevelTab.entries.any { currentDestination.isOn(it.routeClass) }

    Scaffold(
        containerColor = RovaTheme.colors.background,
        topBar = { if (isDemo) DemoRibbon() },
        bottomBar = {
            if (showBottomBar) {
                RovaBottomBar(currentDestination = currentDestination, onSelect = { navigator.navigateToTopLevel(it.destination) })
            }
        },
    ) { padding ->
        NavHost(
            navController = navController,
            startDestination = ExploreRoute,
            modifier = Modifier.padding(padding),
        ) {
            featureEntries.forEach { entry -> with(entry) { register(navigator) } }
        }
    }
}

/** Permanent DEMO marker (ADR-A013): every demo screen is clearly identified as simulated. */
@Composable
private fun DemoRibbon() {
    val label = stringResource(R.string.demo_ribbon)
    Text(
        text = label,
        style = RovaTheme.typography.technical,
        color = RovaTheme.colors.onPrimary,
        modifier = Modifier
            .fillMaxWidth()
            .background(RovaTheme.colors.primaryStrong)
            .windowInsetsPadding(WindowInsets.statusBars)
            .padding(vertical = 2.dp)
            .semantics { contentDescription = label },
        textAlign = TextAlign.Center,
    )
}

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
    NavigationBar(containerColor = RovaTheme.colors.surface) {
        TopLevelTab.entries.forEach { tab ->
            val selected = currentDestination.isOn(tab.routeClass)
            NavigationBarItem(
                selected = selected,
                onClick = { onSelect(tab) },
                icon = { Icon(tab.icon, contentDescription = null) },
                label = { Text(stringResource(tab.label), style = RovaTheme.typography.label) },
                colors = NavigationBarItemDefaults.colors(
                    selectedIconColor = RovaTheme.colors.onPrimary,
                    selectedTextColor = RovaTheme.colors.primaryStrong,
                    indicatorColor = RovaTheme.colors.primaryStrong,
                    unselectedIconColor = RovaTheme.colors.textPrimary,
                    unselectedTextColor = RovaTheme.colors.textPrimary,
                ),
            )
        }
    }
}

private fun NavDestination?.isOn(route: KClass<out RovaRoute>): Boolean =
    this?.hierarchy?.any { it.hasRoute(route) } == true

internal class NavControllerNavigator(private val navController: NavHostController) : RovaNavigator {
    override fun navigate(route: RovaRoute) {
        navController.navigate(route)
    }

    override fun navigateToTopLevel(destination: TopLevelDestination) {
        navController.navigate(destination.route) {
            popUpTo(navController.graph.findStartDestination().id) { saveState = true }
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
