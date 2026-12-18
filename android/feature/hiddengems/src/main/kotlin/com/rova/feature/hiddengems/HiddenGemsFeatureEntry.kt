package com.rova.feature.hiddengems

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.HiddenGemsRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-HG-01 Hidden Nearby Gems (ROVA Plus). */
internal class HiddenGemsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<HiddenGemsRoute> { HiddenGemsScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class HiddenGemsNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindHiddenGemsEntry(entry: HiddenGemsFeatureEntry): FeatureEntry
}
