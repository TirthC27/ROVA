package com.rova.feature.quietnearby

import androidx.compose.ui.window.DialogProperties
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.compose.dialog
import com.rova.core.navigation.CrowdInsightsRoute
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.MapDiscoveryRoute
import com.rova.core.navigation.NotificationsRoute
import com.rova.core.navigation.ProfileRoute
import com.rova.core.navigation.QuietNearbyRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SearchPurpose
import com.rova.core.navigation.SearchRoute
import com.rova.core.navigation.SignInRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** Quiet Nearby tab root (INV-QN-01 / 01M) and the crowd insights sheet (INV-QN-03). */
internal class QuietNearbyFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<QuietNearbyRoute> {
            QuietNearbyRouteScreen(
                actions = QuietNearbyActions(
                    onNotifications = { navigator.navigate(NotificationsRoute) },
                    onProfile = { navigator.navigate(ProfileRoute) },
                    onDestination = { id -> navigator.navigate(DestinationRoute(id)) },
                    onCrowdInsights = { id -> navigator.navigate(CrowdInsightsRoute(id)) },
                    onCrowdMap = { id -> navigator.navigate(MapDiscoveryRoute(focusDestinationId = id)) },
                    onViewOnMap = { navigator.navigate(MapDiscoveryRoute()) },
                    onChooseArea = { navigator.navigate(SearchRoute(SearchPurpose.AREA)) },
                    onSignIn = { navigator.navigate(SignInRoute) },
                ),
            )
        }
        // A dialog destination drawn as a bottom sheet, so it opens over Quiet Nearby or details.
        dialog<CrowdInsightsRoute>(
            dialogProperties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false),
        ) {
            CrowdInsightsRouteSheet(
                actions = CrowdInsightsActions(
                    onDismiss = navigator::back,
                    onUpgrade = { route -> navigator.navigate(route) },
                    onSignIn = { navigator.navigate(SignInRoute) },
                ),
            )
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class QuietNearbyNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindQuietNearbyEntry(entry: QuietNearbyFeatureEntry): FeatureEntry
}
