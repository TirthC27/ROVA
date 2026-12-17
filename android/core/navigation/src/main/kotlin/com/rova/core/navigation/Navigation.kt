package com.rova.core.navigation

import androidx.navigation.NavGraphBuilder
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.Multibinds

/** The three bottom-navigation tabs approved in the main screen references. */
enum class TopLevelDestination(val route: RovaRoute) {
    EXPLORE(ExploreRoute),
    QUIET_NEARBY(QuietNearbyRoute),
    OFFLINE_MAPS(OfflineMapsRoute),
}

/** Navigation actions available to features. Implemented by the app shell (Lane A). */
interface RovaNavigator {
    fun navigate(route: RovaRoute)

    /** Switches tab, restoring that tab's saved back stack. */
    fun navigateToTopLevel(destination: TopLevelDestination)

    /** Clears the back stack and makes [route] the new root (e.g. after sign-in or logout). */
    fun replaceAll(route: RovaRoute)

    fun back()
}

/**
 * Each feature contributes its destinations through a Hilt `@IntoSet` binding:
 *
 * ```
 * @Binds @IntoSet abstract fun entry(impl: ExploreFeatureEntry): FeatureEntry
 * ```
 *
 * The app shell calls [register] for every entry inside its NavHost.
 */
interface FeatureEntry {
    fun NavGraphBuilder.register(navigator: RovaNavigator)
}

@Module
@InstallIn(SingletonComponent::class)
abstract class FeatureEntryModule {
    @Multibinds
    abstract fun featureEntries(): Set<FeatureEntry>
}
