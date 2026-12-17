package com.rova.feature.offlinemaps

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.OfflineMapsRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/**
 * TEMPORARY scaffold entry (Task 2) so the app shell has a destination for this tab.
 * The owning lane replaces the destination body with the real screen; status is tracked in
 * docs/DEVELOPMENT_STATUS.md.
 */
internal class OfflineMapsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<OfflineMapsRoute> {
            RovaBackground { RovaStateView(kind = StateViewKind.NOT_CONFIGURED) }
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