package com.rova.feature.onboarding

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.IntroRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

internal class OnboardingFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<IntroRoute> { IntroScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class OnboardingNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindOnboardingEntry(entry: OnboardingFeatureEntry): FeatureEntry
}
