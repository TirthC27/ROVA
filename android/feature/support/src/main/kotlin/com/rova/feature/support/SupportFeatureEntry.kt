package com.rova.feature.support

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.HelpSupportRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-PRF-07 Help and Support. */
internal class SupportFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<HelpSupportRoute> { HelpSupportScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class SupportNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindSupportEntry(entry: SupportFeatureEntry): FeatureEntry
}
