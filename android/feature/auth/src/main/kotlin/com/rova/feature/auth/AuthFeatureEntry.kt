package com.rova.feature.auth

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

internal class AuthFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<SignInRoute> { SignInScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class AuthNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindAuthEntry(entry: AuthFeatureEntry): FeatureEntry
}
