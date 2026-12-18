package com.rova.feature.footprints

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.CommunityFootprintDetailRoute
import com.rova.core.navigation.CommunityFootprintsRoute
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.LeaveFootprintRoute
import com.rova.core.navigation.MyFootprintsRoute
import com.rova.core.navigation.PointsWalletRoute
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

/** INV-FP-01..04 and INV-PRF-03. */
internal class FootprintsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        val signIn = { navigator.navigate(SignInRoute) }
        composable<CommunityFootprintsRoute> {
            CommunityFootprintsScreen(
                FootprintsActions(
                    onBack = navigator::back,
                    onOpen = { navigator.navigate(CommunityFootprintDetailRoute(it)) },
                    onLeave = { navigator.navigate(LeaveFootprintRoute()) },
                    onWallet = { navigator.navigate(PointsWalletRoute) },
                    onChooseArea = { navigator.navigate(SearchRoute(SearchPurpose.AREA)) },
                    onSignIn = signIn,
                    onDestination = { navigator.navigate(DestinationRoute(it)) },
                ),
            )
        }
        composable<CommunityFootprintDetailRoute> {
            CommunityFootprintDetailScreen(navigator::back, signIn, onDestination = { navigator.navigate(DestinationRoute(it)) })
        }
        composable<LeaveFootprintRoute> { LeaveFootprintScreen(navigator::back, signIn) }
        composable<MyFootprintsRoute> { MyFootprintsScreen(navigator::back, signIn) }
        composable<PointsWalletRoute> { PointsWalletScreen(navigator::back, signIn) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class FootprintsNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindFootprintsEntry(entry: FootprintsFeatureEntry): FeatureEntry
}
