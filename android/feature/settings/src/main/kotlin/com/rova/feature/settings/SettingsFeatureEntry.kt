package com.rova.feature.settings

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.OpenDataLicencesRoute
import com.rova.core.navigation.PrivacyRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SettingsRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/**
 * INV-PRF-06 Settings and Privacy, plus `PrivacyRoute` (consents, export, deletion) and
 * `OpenDataLicencesRoute` (open data and licence notices, B-31).
 */
internal class SettingsFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<SettingsRoute> { SettingsScreen(navigator) }
        composable<PrivacyRoute> { PrivacyScreen(navigator) }
        composable<OpenDataLicencesRoute> { OpenDataLicencesScreen(onBack = navigator::back) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class SettingsNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindSettingsEntry(entry: SettingsFeatureEntry): FeatureEntry
}
