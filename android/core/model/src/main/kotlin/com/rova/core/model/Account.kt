package com.rova.core.model

import java.time.Instant

/** Visual identity preference. Not a gender question; never affects recommendations. */
enum class VisualTheme { BEACH, MOUNTAIN }

/** Light/dark appearance, independent from [VisualTheme]. */
enum class Appearance { SYSTEM, LIGHT, DARK }

data class UserProfile(
    val id: EntityId,
    val displayName: String?,
    val email: String?,
    val photoUrl: String?,
    val createdAt: Instant?,
)

data class UserPreferences(
    val visualTheme: VisualTheme,
    val appearance: Appearance,
    /** Optional, revocable consent to contribute anonymous location samples for crowd data. */
    val crowdContributionConsent: Boolean,
)

/** Locally persisted first-run state (DataStore). */
data class OnboardingProgress(
    val introCompleted: Boolean,
    val nameConfirmed: Boolean,
    val themeChosen: Boolean,
    val permissionsExplained: Boolean,
) {
    val setupCompleted: Boolean get() = nameConfirmed && themeChosen && permissionsExplained

    companion object {
        val Initial = OnboardingProgress(false, false, false, false)
    }
}

enum class NotificationType { CROWD_ALERT, LOCAL_AWARENESS, FOOTPRINT_STATUS, CREATOR_STATUS, SUBSCRIPTION, SYSTEM }

data class AppNotification(
    val id: EntityId,
    val type: NotificationType,
    val title: String,
    val body: String?,
    val createdAt: Instant,
    val readAt: Instant?,
    /** Server-supplied deep link; validated against the allowlist before opening. */
    val deepLink: String?,
) {
    val isRead: Boolean get() = readAt != null
}

data class NotificationPreferences(
    val crowdAlerts: Boolean,
    val localAwareness: Boolean,
    val footprintUpdates: Boolean,
    val creatorUpdates: Boolean,
    val subscriptionUpdates: Boolean,
)

data class SupportRequest(
    val subject: String,
    val message: String,
    val contactEmail: String?,
)
