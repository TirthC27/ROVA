package com.rova.feature.wishlist

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.WishlistRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-PRF-04 Wishlist. */
internal class WishlistFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<WishlistRoute> { WishlistScreen(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class WishlistNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindWishlistEntry(entry: WishlistFeatureEntry): FeatureEntry
}
