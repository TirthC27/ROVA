package com.rova.feature.explore

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.CommunityFootprintsRoute
import com.rova.core.navigation.CreatorProgramRoute
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.LocalAwarenessRoute
import com.rova.core.navigation.NotificationsRoute
import com.rova.core.navigation.ProfileRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SearchPurpose
import com.rova.core.navigation.SearchRoute
import androidx.hilt.navigation.compose.hiltViewModel
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** Explore tab root (INV-EXP-01). */
internal class ExploreFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<ExploreRoute> {
            val viewModel: ExploreViewModel = hiltViewModel()
            ExploreRouteScreen(
                viewModel = viewModel,
                actions = ExploreActions(
                    onNotifications = { navigator.navigate(NotificationsRoute) },
                    onProfile = { navigator.navigate(ProfileRoute) },
                    onHero = { viewModel.heroTarget()?.let(navigator::navigate) },
                    onLocalAwareness = { placeId -> navigator.navigate(LocalAwarenessRoute(placeId)) },
                    onCommunityFootprints = { navigator.navigate(CommunityFootprintsRoute) },
                    onReferral = { navigator.navigate(CreatorProgramRoute) },
                    onDestination = { id -> navigator.navigate(DestinationRoute(id)) },
                    onChooseArea = { navigator.navigate(SearchRoute(SearchPurpose.AREA)) },
                    onSearch = { navigator.navigate(SearchRoute(SearchPurpose.DESTINATION)) },
                ),
            )
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class ExploreNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindExploreEntry(entry: ExploreFeatureEntry): FeatureEntry
}
