package com.rova.feature.profile

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.EditProfileRoute
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.ProfileRoute
import com.rova.core.navigation.RovaNavigator
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-PRF-01 Profile, INV-PRF-02 Edit profile. My Footprints lives in feature/footprints. */
internal class ProfileFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<ProfileRoute> { ProfileScreen(navigator) }
        composable<EditProfileRoute> { EditProfileScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class ProfileNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindProfileEntry(entry: ProfileFeatureEntry): FeatureEntry
}
