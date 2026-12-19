package com.rova.feature.destination

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.CrowdInsightsRoute
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.LeaveFootprintRoute
import com.rova.core.navigation.MapDiscoveryRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** Destination details (INV-QN-02). */
internal class DestinationFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<MapDiscoveryRoute> {
            MapDiscoveryScreen(
                onBack = navigator::back,
                onDetails = { navigator.navigate(DestinationRoute(it)) },
            )
        }
        composable<DestinationRoute> {
            DestinationRouteScreen(
                actions = DestinationActions(
                    onBack = navigator::back,
                    onViewOnMap = { id -> navigator.navigate(MapDiscoveryRoute(focusDestinationId = id)) },
                    onLeaveFootprint = { id -> navigator.navigate(LeaveFootprintRoute(destinationId = id)) },
                    onCrowdInsights = { id -> navigator.navigate(CrowdInsightsRoute(id)) },
                    onRelated = { id -> navigator.navigate(DestinationRoute(id)) },
                    onSignIn = { navigator.navigate(SignInRoute) },
                ),
            )
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class DestinationNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindDestinationEntry(entry: DestinationFeatureEntry): FeatureEntry
}
