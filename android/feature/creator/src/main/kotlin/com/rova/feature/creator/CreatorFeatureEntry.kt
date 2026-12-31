package com.rova.feature.creator

import androidx.compose.animation.EnterExitState
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.tween
import com.rova.core.designsystem.theme.RovaTheme
import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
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

/** INV-CR-01..03 Creator Program, application and dashboard. */
internal class CreatorFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<CreatorProgramRoute> { CreatorPalette { CreatorProgramScreen(navigator) } }
        composable<CreatorApplicationRoute>(
            enterTransition = { androidx.compose.animation.EnterTransition.None },
            popExitTransition = { androidx.compose.animation.ExitTransition.None },
        ) {
            val duration = RovaTheme.motion.durationMillis(420)
            val reveal = transition.animateFloat(transitionSpec = { tween(duration) }, label = "Open application") {
                if (it == EnterExitState.Visible) 1f else 0f
            }
            // Read in the sheet's graphicsLayer only, so the form does not recompose on every frame.
            CreatorPalette { CreatorApplicationSheet(navigator, reveal = { reveal.value }) }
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
