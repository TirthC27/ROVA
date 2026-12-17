package com.rova.core.navigation

import java.net.URI

/**
 * Deep-link allowlist. Only these `rova://` links are accepted (from notifications, referral
 * links and system intents); anything else is rejected. Verified https App Links need an
 * owner-approved domain (docs/BLOCKERS.md) and will map onto the same routes.
 *
 * | Link | Route |
 * |---|---|
 * | rova://destination/{id} | DestinationRoute |
 * | rova://crowd-insights/{id} | CrowdInsightsRoute |
 * | rova://local-awareness/{insightId} | LocalAwarenessDetailRoute |
 * | rova://notifications | NotificationsRoute |
 * | rova://offline-maps | OfflineMapsRoute |
 * | rova://creator/dashboard | CreatorDashboardRoute |
 * | rova://plus | PlusPlansRoute |
 */
object DeepLinks {
    const val SCHEME = "rova"

    private val ID = Regex("^[A-Za-z0-9-]{1,64}$")

    fun parse(link: String?): RovaRoute? {
        if (link.isNullOrBlank() || link.length > 512) return null
        val uri = runCatching { URI(link) }.getOrNull() ?: return null
        if (!uri.scheme.equals(SCHEME, ignoreCase = false)) return null
        if (uri.rawQuery != null || uri.rawFragment != null || uri.rawUserInfo != null) return null
        val host = uri.host ?: return null
        val segments = uri.path.orEmpty().split('/').filter { it.isNotEmpty() }
        return when (host) {
            "destination" -> segments.singleId()?.let(::DestinationRoute)
            "crowd-insights" -> segments.singleId()?.let(::CrowdInsightsRoute)
            "local-awareness" -> segments.singleId()?.let(::LocalAwarenessDetailRoute)
            "notifications" -> NotificationsRoute.takeIf { segments.isEmpty() }
            "offline-maps" -> OfflineMapsRoute.takeIf { segments.isEmpty() }
            "creator" -> CreatorDashboardRoute.takeIf { segments == listOf("dashboard") }
            "plus" -> PlusPlansRoute.takeIf { segments.isEmpty() }
            else -> null
        }
    }

    private fun List<String>.singleId(): String? = singleOrNull()?.takeIf { ID.matches(it) }
}
