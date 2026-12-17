package com.rova.core.network.mapper

import com.rova.core.model.AppNotification
import com.rova.core.model.Appearance
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.NotificationType
import com.rova.core.model.Page
import com.rova.core.model.SupportRequest
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.NotificationDto
import com.rova.core.network.dto.NotificationPageDto
import com.rova.core.network.dto.NotificationPreferencesDto
import com.rova.core.network.dto.SupportRequestDto
import com.rova.core.network.dto.UserPreferencesDto
import com.rova.core.network.dto.UserProfileDto

fun UserProfileDto.toDomain(): UserProfile = UserProfile(
    id = id,
    displayName = displayName,
    email = email,
    photoUrl = photoUrl,
    createdAt = Timestamps.parseOrNull(createdAt),
)

/**
 * Unknown theme or appearance values keep the corresponding [local] value (preferences are
 * local-first), falling back to BEACH and SYSTEM when there is no local value.
 */
fun UserPreferencesDto.toDomain(local: UserPreferences? = null): UserPreferences = UserPreferences(
    visualTheme = when (visualTheme) {
        "beach" -> VisualTheme.BEACH
        "mountain" -> VisualTheme.MOUNTAIN
        else -> local?.visualTheme ?: VisualTheme.BEACH
    },
    appearance = when (appearance) {
        "system" -> Appearance.SYSTEM
        "light" -> Appearance.LIGHT
        "dark" -> Appearance.DARK
        else -> local?.appearance ?: Appearance.SYSTEM
    },
    crowdContributionConsent = crowdContributionConsent,
)

fun UserPreferences.toDto(): UserPreferencesDto = UserPreferencesDto(
    visualTheme = when (visualTheme) {
        VisualTheme.BEACH -> "beach"
        VisualTheme.MOUNTAIN -> "mountain"
    },
    appearance = when (appearance) {
        Appearance.SYSTEM -> "system"
        Appearance.LIGHT -> "light"
        Appearance.DARK -> "dark"
    },
    crowdContributionConsent = crowdContributionConsent,
)

fun String?.toNotificationType(): NotificationType = when (this) {
    "crowd_alert" -> NotificationType.CROWD_ALERT
    "local_awareness" -> NotificationType.LOCAL_AWARENESS
    "footprint_status" -> NotificationType.FOOTPRINT_STATUS
    "creator_status" -> NotificationType.CREATOR_STATUS
    "subscription" -> NotificationType.SUBSCRIPTION
    else -> NotificationType.SYSTEM
}

/** The deep link is passed through as-is; the UI validates it against DeepLinks before opening. */
fun NotificationDto.toDomain(): AppNotification = AppNotification(
    id = id,
    type = type.toNotificationType(),
    title = title,
    body = body,
    createdAt = Timestamps.parse(createdAt, "created_at"),
    readAt = Timestamps.parseOrNull(readAt),
    deepLink = deepLink,
)

fun NotificationPageDto.toDomain(): Page<AppNotification> = toPage { it.toDomain() }

fun NotificationPreferencesDto.toDomain(): NotificationPreferences = NotificationPreferences(
    crowdAlerts = crowdAlerts,
    localAwareness = localAwareness,
    footprintUpdates = footprintUpdates,
    creatorUpdates = creatorUpdates,
    subscriptionUpdates = subscriptionUpdates,
)

fun NotificationPreferences.toDto(): NotificationPreferencesDto = NotificationPreferencesDto(
    crowdAlerts = crowdAlerts,
    localAwareness = localAwareness,
    footprintUpdates = footprintUpdates,
    creatorUpdates = creatorUpdates,
    subscriptionUpdates = subscriptionUpdates,
)

fun SupportRequest.toDto(): SupportRequestDto = SupportRequestDto(
    subject = subject.trim(),
    message = message.trim(),
    contactEmail = contactEmail?.trim()?.takeIf { it.isNotEmpty() },
)
