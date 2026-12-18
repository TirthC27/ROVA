package com.rova.feature.notifications

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.NotificationPreferencesRoute
import com.rova.core.navigation.NotificationsRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-PRF-05 inbox and notification preferences. */
internal class NotificationsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<NotificationsRoute> { NotificationsScreen(navigator) }
        composable<NotificationPreferencesRoute> { NotificationPreferencesScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class NotificationsNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindNotificationsEntry(entry: NotificationsFeatureEntry): FeatureEntry
}
