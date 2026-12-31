package com.rova.core.model

import java.time.Instant

/** Visual identity preference. Not a gender question; never affects recommendations. */
enum class VisualTheme { BEACH, MOUNTAIN }

/** Light/dark appearance, independent from [VisualTheme]. */
enum class Appearance { SYSTEM, LIGHT, DARK }

/** Server roles (contract `Me.roles`). Granted by operators only; never by the app. */
enum class UserRole { ADMIN, REVIEWER }

/**
 * The signed-in user's profile (contract `Me`).
 *
 * [photoUrl] is always null: contract 0.2.0 has no profile photo (B-18).
 */
data class UserProfile(
    val id: EntityId,
    val displayName: String?,
    val email: String?,
    val photoUrl: String?,
    val createdAt: Instant?,
    /** True until a display name has been set (Name setup screen). */
    val setupRequired: Boolean = false,
    val onboardingCompletedAt: Instant? = null,
    val roles: Set<UserRole> = emptySet(),
    val isCreator: Boolean = false,
    val consents: List<Consent> = emptyList(),
    /** Server copy of the account preferences, when the response included them. */
    val accountPreferences: AccountPreferences? = null,
) {
    fun consent(purpose: ConsentPurpose): Consent? = consents.firstOrNull { it.purpose == purpose }
}

/**
 * Local-first preferences kept in DataStore (Lane C-data). Theme/appearance are synced to
 * `PATCH /me/preferences`. [crowdContributionConsent] is the local copy of the
 * `location_contribution` consent; the server copy is changed only with
 * `PUT /me/consents/location_contribution` (ProfileRepository.setConsent).
 */
data class UserPreferences(
    val visualTheme: VisualTheme,
    val appearance: Appearance,
    /** Optional, revocable consent to contribute anonymous location samples for crowd data. */
    val crowdContributionConsent: Boolean,
)

enum class DistanceUnit { KM, MI }

/** Server copy of the account preferences (contract `Preferences`). */
data class AccountPreferences(
    /** Null until the user chose a theme at setup. */
    val travelTheme: VisualTheme?,
    val appearance: Appearance,
    /** BCP 47 language tag, e.g. `en-IN`. */
    val locale: String?,
    val distanceUnit: DistanceUnit,
    val updatedAt: Instant,
)

/** Optional, revocable consent purposes (contract `PUT /me/consents/{purpose}`). */
enum class ConsentPurpose {
    /** Opt-in anonymous crowd contributions (venue presence, `POST /crowds/presence`). */
    LOCATION_CONTRIBUTION,

    /** Community footprints and Local Awareness posts. */
    COMMUNITY_SHARING,

    /** Crowd alert subscriptions. */
    CROWD_ALERTS,

    /** Push delivery (the inbox works without it). */
    PUSH_NOTIFICATIONS,
}

data class Consent(
    val purpose: ConsentPurpose,
    val granted: Boolean,
    /** Version of the privacy text the user was shown; null when never set. */
    val policyVersion: String?,
    val updatedAt: Instant?,
)

/** Copy of the user's personal data (`GET /me/export`). [json] is the server's `data` object as JSON text. */
data class DataExport(val generatedAt: Instant, val json: String)

/** Result of `POST /me/delete`. */
data class AccountDeletion(
    /** Set when a Google Play subscription is still renewing and must be cancelled in Google Play. */
    val subscriptionNotice: String?,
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

/** Contract `NotificationOut.type`. [UNKNOWN] covers values added by a newer server. */
enum class NotificationType {
    CROWD_ALERT,
    CREATOR_APPLICATION,
    CREATOR_REWARD,
    SUBSCRIPTION,
    SUPPORT,
    COMMUNITY,
    UNKNOWN,
}

data class AppNotification(
    val id: EntityId,
    val type: NotificationType,
    val title: String,
    val body: String?,
    val createdAt: Instant,
    val readAt: Instant?,
    /** Server-supplied deep link; validated against the allowlist before opening. */
    val deepLink: String?,
    /** Contract `data`: primitive values only, as strings. Nested values are dropped. */
    val payload: Map<String, String> = emptyMap(),
) {
    val isRead: Boolean get() = readAt != null
}

/** Contract `NotificationPrefs`. Updates send every field (full desired state). */
data class NotificationPreferences(
    val pushEnabled: Boolean,
    val crowdAlerts: Boolean,
    val communityActivity: Boolean,
    val creatorUpdates: Boolean,
    val subscriptionUpdates: Boolean,
    /** Local time `HH:MM`, or null for no quiet hours. */
    val quietHoursStart: String?,
    val quietHoursEnd: String?,
    /** IANA time zone for the quiet hours, e.g. `Asia/Kolkata`. */
    val timezone: String?,
)

/** Contract `SupportCreate.category`. */
enum class SupportCategory { ACCOUNT, BILLING, MAPS, CROWDS, CONTENT, PRIVACY, CREATOR, OTHER }

data class SupportRequest(
    val subject: String,
    val message: String,
    /** Required by the server when the user is not signed in. */
    val contactEmail: String?,
    val category: SupportCategory = SupportCategory.OTHER,
    val appVersion: String? = null,
)

/** Receipt for a created support request (contract `SupportCreated`). */
data class SupportTicket(val id: EntityId, val createdAt: Instant)

/** Owner-configured contact paths (contract `ContactInfo`). Null addresses are not configured (B-06). */
data class SupportContact(
    val supportEmail: String?,
    /** Travel agencies contact ROVA by email only; there is no registration portal. */
    val travelAgencyEmail: String?,
    val helpTopics: List<String>,
)
