package com.rova.feature.billing

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.dialog
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SubscriptionRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** INV-PLUS-03 "Your subscription" (compact dialog destination). */
internal class BillingFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        dialog<SubscriptionRoute> { SubscriptionSheet(navigator) }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class BillingNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindBillingEntry(entry: BillingFeatureEntry): FeatureEntry
}
