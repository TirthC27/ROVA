package com.rova.feature.localawareness

import androidx.compose.ui.window.DialogProperties
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.compose.dialog
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.LocalAwarenessDetailRoute
import com.rova.core.navigation.LocalAwarenessRoute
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

/** INV-LA-01/02 feed and the INV-LA-03 polaroid dialog. */
internal class LocalAwarenessFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<LocalAwarenessRoute> {
            LocalAwarenessRouteScreen(
                actions = LocalAwarenessActions(
                    onBack = navigator::back,
                    onOpenTip = { id -> navigator.navigate(LocalAwarenessDetailRoute(id)) },
                    onChooseArea = { navigator.navigate(SearchRoute(SearchPurpose.AREA)) },
                    onSignIn = { navigator.navigate(SignInRoute) },
                ),
            )
        }
        dialog<LocalAwarenessDetailRoute>(
            dialogProperties = DialogProperties(usePlatformDefaultWidth = false, decorFitsSystemWindows = false),
        ) {
            LocalAwarenessTipDialogRoute(
                onDismiss = navigator::back,
                onSignIn = { navigator.navigate(SignInRoute) },
            )
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class LocalAwarenessNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindLocalAwarenessEntry(entry: LocalAwarenessFeatureEntry): FeatureEntry
}
