package com.rova.core.navigation

import kotlinx.serialization.Serializable

/*
 * Type-safe route contracts for every approved screen (Task 2, owner: Lane A).
 * Features never import other features; they navigate by emitting these routes through
 * [RovaNavigator]. Every route is documented in docs/android/NAVIGATION_ROUTES.md.
 * Adding or changing a route: update this file and NAVIGATION_ROUTES.md in the same commit.
 */

/** Marker for all ROVA routes. */
sealed interface RovaRoute

// ---- Start / onboarding / auth / setup -------------------------------------------------

/** Start gate: decides between intro, sign-in, setup and main from persisted state. */
@Serializable data object StartRoute : RovaRoute

@Serializable data object IntroRoute : RovaRoute

@Serializable data object SignInRoute : RovaRoute

@Serializable data object SetupNameRoute : RovaRoute

@Serializable data object SetupThemeRoute : RovaRoute

@Serializable data object SetupPermissionsRoute : RovaRoute

// ---- Top-level tabs ------------------------------------------------------------------------

@Serializable data object ExploreRoute : RovaRoute

@Serializable data object QuietNearbyRoute : RovaRoute

@Serializable data object OfflineMapsRoute : RovaRoute

// ---- Explore -------------------------------------------------------------------------------

/** [purpose]: "destination" opens a destination; "area" sets the manual browsing area. */
@Serializable data class SearchRoute(val purpose: String = SearchPurpose.DESTINATION) : RovaRoute

object SearchPurpose {
    const val DESTINATION = "destination"
    const val AREA = "area"
}

/** [placeId] scopes the feed to a contract `PlaceRef`; null = current area. */
@Serializable data class LocalAwarenessRoute(val placeId: String? = null) : RovaRoute

/** Full-screen dialog over the feed. [reportId] is the contract `report_id` of a tip. */
@Serializable data class LocalAwarenessDetailRoute(val reportId: String) : RovaRoute

@Serializable data object CommunityFootprintsRoute : RovaRoute

@Serializable data class CommunityFootprintDetailRoute(val footprintId: String) : RovaRoute

@Serializable data class LeaveFootprintRoute(val destinationId: String? = null) : RovaRoute

@Serializable data object PointsWalletRoute : RovaRoute

@Serializable data object HiddenGemsRoute : RovaRoute


// ---- Destinations / crowd / map discovery ---------------------------------------------------

@Serializable data class DestinationRoute(val destinationId: String) : RovaRoute

@Serializable data class CrowdInsightsRoute(val destinationId: String) : RovaRoute

/** "View on Map". Either focuses a destination or shows a region; both optional. */
@Serializable data class MapDiscoveryRoute(
    val focusDestinationId: String? = null,
    val regionId: String? = null,
) : RovaRoute

// ---- Offline maps / terrain -----------------------------------------------------------------

@Serializable data object OfflineSearchRoute : RovaRoute

/** Region selection + download progress on one map (no remount). Null = select an area on the map. */
@Serializable data class OfflineRegionRoute(val regionId: String? = null) : RovaRoute

@Serializable data class OfflineViewerRoute(val regionId: String) : RovaRoute

@Serializable data object OfflineStorageRoute : RovaRoute

@Serializable data class TerrainRoute(val regionId: String? = null) : RovaRoute

// ---- Profile ----------------------------------------------------------------------------------

@Serializable data object ProfileRoute : RovaRoute

@Serializable data object EditProfileRoute : RovaRoute

@Serializable data object MyFootprintsRoute : RovaRoute

@Serializable data object WishlistRoute : RovaRoute

@Serializable data object NotificationsRoute : RovaRoute

@Serializable data object NotificationPreferencesRoute : RovaRoute

@Serializable data object SettingsRoute : RovaRoute

@Serializable data object PrivacyRoute : RovaRoute

/** "Open data & licences": OpenStreetMap/ODbL notice, ROVA open-data publication, other credits (B-31). */
@Serializable data object OpenDataLicencesRoute : RovaRoute

@Serializable data object HelpSupportRoute : RovaRoute

// ---- ROVA Plus (compact dialogs) ---------------------------------------------------------------

/** Compact upgrade popup. [feature] is a PlusFeature name, used for contextual copy. */
@Serializable data class PlusUpgradeRoute(val feature: String) : RovaRoute

@Serializable data object PlusPlansRoute : RovaRoute

@Serializable data object TripPassRoute : RovaRoute

/** Manage an active subscription or Trip Pass (bottom sheet, Plus users). */
@Serializable data object SubscriptionRoute : RovaRoute

// ---- Creator Programme ---------------------------------------------------------------------------

@Serializable data object CreatorProgramRoute : RovaRoute

@Serializable data object CreatorApplicationRoute : RovaRoute

@Serializable data object CreatorDashboardRoute : RovaRoute

// ---- Debug-only (registered only by debug source sets) ---------------------------------------------

@Serializable data object DebugComponentCatalogRoute : RovaRoute

@Serializable data object DebugDiagnosticsRoute : RovaRoute
