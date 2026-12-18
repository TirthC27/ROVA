package com.rova.feature.search

import androidx.navigation.NavGraphBuilder
import androidx.navigation.compose.composable
import com.rova.core.navigation.FeatureEntry
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SearchRoute
import dagger.Binds
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
import javax.inject.Inject

/** Destination search and manual area picker (`SearchRoute(purpose)`). */
internal class SearchFeatureEntry @Inject constructor() : FeatureEntry {
    override fun NavGraphBuilder.register(navigator: RovaNavigator) {
        composable<SearchRoute> {
            SearchRouteScreen(
                onNavigate = { event ->
                    when (event) {
                        is SearchEvent.Navigate -> navigator.navigate(event.route)
                        SearchEvent.Back -> navigator.back()
                    }
                },
            )
        }
    }
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class SearchNavigationModule {
    @Binds
    @IntoSet
    abstract fun bindSearchEntry(entry: SearchFeatureEntry): FeatureEntry
}
