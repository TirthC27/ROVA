package com.rova.feature.plus

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.dialog
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.TripPassRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** ROVA Plus compact popups (plus.md): upgrade, plans and Trip pass, all dialog destinations. */
internal class PlusFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        dialog<PlusUpgradeRoute> { PlusUpgradeDialog(navigator) }
        dialog<PlusPlansRoute>(dialogProperties = androidx.compose.ui.window.DialogProperties(usePlatformDefaultWidth = false)) { PlusPlansDialog(navigator) }
        dialog<TripPassRoute> { TripPassDialog(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class PlusNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindPlusEntry(entry: PlusFeatureEntry): FeatureEntry
}
