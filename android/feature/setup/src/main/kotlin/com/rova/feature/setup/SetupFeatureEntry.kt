package com.rova.feature.setup

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SetupNameRoute
import com.rova.core.navigation.SetupPermissionsRoute
import com.rova.core.navigation.SetupThemeRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** First-run setup: INV-SET-01 name, INV-SET-02 theme, INV-SET-03 permissions. */
internal class SetupFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<SetupNameRoute> { SetupNameScreen(navigator) }
        composable<SetupThemeRoute> { SetupThemeScreen(navigator) }
        composable<SetupPermissionsRoute> { SetupPermissionsScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class SetupNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindSetupEntry(entry: SetupFeatureEntry): FeatureEntry
}
