package com.rova.feature.offlinemaps

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.NotificationsRoute
import com.rova.core.navigation.OfflineMapsRoute
import com.rova.core.navigation.OfflineRegionRoute
import com.rova.core.navigation.OfflineSearchRoute
import com.rova.core.navigation.OfflineStorageRoute
import com.rova.core.navigation.OfflineViewerRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.navigation.ProfileRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** Offline Maps tab (INV-OFF-01/06), search (02), region + download progress (03/04), viewer and storage. */
internal class OfflineMapsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<OfflineMapsRoute> {
            OfflineLibraryRouteScreen(
                onNotifications = { navigator.navigate(NotificationsRoute) },
                onProfile = { navigator.navigate(ProfileRoute) },
                onDownloadMap = { navigator.navigate(OfflineSearchRoute) },
                onOpen = { id -> navigator.navigate(OfflineViewerRoute(id)) },
                onStorage = { navigator.navigate(OfflineStorageRoute) },
            )
        }
        composable<OfflineStorageRoute> {
            OfflineStorageRouteScreen(onBack = navigator::back, onOpen = { id -> navigator.navigate(OfflineViewerRoute(id)) })
        }
        composable<OfflineSearchRoute> {
            OfflineSearchRouteScreen(onBack = navigator::back, onRegion = { id -> navigator.navigate(OfflineRegionRoute(id)) })
        }
        composable<OfflineRegionRoute> {
            OfflineRegionRouteScreen(
                onBack = navigator::back,
                onSignIn = { navigator.navigate(SignInRoute) },
                onSearch = { navigator.navigate(OfflineSearchRoute) },
                onOpen = { id -> navigator.navigate(OfflineViewerRoute(id)) },
            )
        }
        composable<OfflineViewerRoute> {
            OfflineViewerRouteScreen(onPlus = { navigator.navigate(PlusUpgradeRoute("TERRAIN_3D")) }, onBack = navigator::back, onDownload = { id -> navigator.navigate(OfflineRegionRoute(id)) })
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class OfflineMapsNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindOfflineMapsEntry(entry: OfflineMapsFeatureEntry): FeatureEntry
}
