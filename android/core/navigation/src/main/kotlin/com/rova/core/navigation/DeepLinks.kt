package com.rova.core.navigation

import java.net.URI

/**
 * Deep-link allowlist. Only these `rova://` links are accepted, from notifications, referral
 * links and system intents; anything else is rejected.
 *
 * The forms match the backend's published notification allow-list exactly
 * (`docs/backend/API_ROUTES.md#deep-links`, `backend/app/domains/notifications/service.py`), so
 * server-sent links open the right screen. Verified https App Links need an owner-approved
 * domain (A-LINK-01) and will map onto the same routes.
 *
 * | Link | Route |
 * |---|---|
 * | rova://destinations/{id} | DestinationRoute |
 * | rova://quiet-nearby | QuietNearbyRoute |
 * | rova://notifications | NotificationsRoute |
 * | rova://plus | PlusPlansRoute |
 * | rova://creator | CreatorDashboardRoute |
 * | rova://maps/regions/{id} | OfflineRegionRoute |
 * | rova://local-awareness/{id} | LocalAwarenessDetailRoute |
 * | rova://footprints/{id} | CommunityFootprintDetailRoute |
 */
object DeepLinks {
    const val SCHEME = "rova"

    private val ID = Regex("^[A-Za-z0-9-]{1,64}$")

    fun parse(link: String?): RovaRoute? {
        if (link.isNullOrBlank() || link.length > 512) return null
        val uri = runCatching { URI(link) }.getOrNull() ?: return null
        if (uri.scheme != SCHEME) return null
        if (uri.rawQuery != null || uri.rawFragment != null || uri.rawUserInfo != null || uri.port != -1) return null
        val host = uri.host ?: return null
        val segments = uri.path.orEmpty().split('/').filter { it.isNotEmpty() }
        return when (host) {
            "destinations" -> segments.singleId()?.let(::DestinationRoute)
            "quiet-nearby" -> QuietNearbyRoute.takeIf { segments.isEmpty() }
            "notifications" -> NotificationsRoute.takeIf { segments.isEmpty() }
            "plus" -> PlusPlansRoute.takeIf { segments.isEmpty() }
            "creator" -> CreatorDashboardRoute.takeIf { segments.isEmpty() }
            "maps" -> if (segments.size == 2 && segments[0] == "regions" && ID.matches(segments[1])) {
                OfflineRegionRoute(segments[1])
            } else {
                null
            }
            "local-awareness" -> segments.singleId()?.let(::LocalAwarenessDetailRoute)
            "footprints" -> segments.singleId()?.let(::CommunityFootprintDetailRoute)
            else -> null
        }
    }

    private fun List<String>.singleId(): String? = singleOrNull()?.takeIf { ID.matches(it) }
}
