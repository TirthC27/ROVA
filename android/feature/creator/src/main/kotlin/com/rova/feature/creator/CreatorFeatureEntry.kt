package com.rova.feature.creator

import androidx.compose.ui.window.DialogProperties
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import androidx.navigation.compose.dialog
import com.rova.core.navigation.CreatorApplicationRoute
import com.rova.core.navigation.CreatorDashboardRoute
import com.rova.core.navigation.CreatorProgramRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-CR-01..03 Creator Program, application sheet (dialog over the programme page) and dashboard. */
internal class CreatorFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<CreatorProgramRoute> { CreatorProgramScreen(navigator) }
        dialog<CreatorApplicationRoute>(dialogProperties = DialogProperties(usePlatformDefaultWidth = false)) {
            CreatorApplicationSheet(navigator)
        }
        composable<CreatorDashboardRoute> { CreatorDashboardScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class CreatorNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindCreatorEntry(entry: CreatorFeatureEntry): FeatureEntry
}
