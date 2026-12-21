package com.rova.core.network.mapper

import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.AppNotification
import com.rova.core.model.Appearance
import com.rova.core.model.Consent
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.DistanceUnit
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.NotificationType
import com.rova.core.model.SupportCategory
import com.rova.core.model.SupportContact
import com.rova.core.model.SupportRequest
import com.rova.core.model.SupportTicket
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.UserRole
import com.rova.core.model.VisualTheme
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.AppearanceDto
import com.rova.core.network.dto.ConsentDto
import com.rova.core.network.dto.ConsentPurposeDto
import com.rova.core.network.dto.ConsentUpdateDto
import com.rova.core.network.dto.ContactInfoDto
import com.rova.core.network.dto.DataExportDto
import com.rova.core.network.dto.DeleteAccountResultDto
import com.rova.core.network.dto.DistanceUnitDto
import com.rova.core.network.dto.MeDto
import com.rova.core.network.dto.MeUpdateDto
import com.rova.core.network.dto.NotificationOutDto
import com.rova.core.network.dto.NotificationPrefsDto
import com.rova.core.network.dto.NotificationPrefsUpdateDto
import com.rova.core.network.dto.NotificationTypeDto
import com.rova.core.network.dto.PatchField
import com.rova.core.network.dto.PreferencesDto
import com.rova.core.network.dto.PreferencesUpdateDto
import com.rova.core.network.dto.PushTokenInDto
import com.rova.core.network.dto.RoleDto
import com.rova.core.network.dto.SupportCategoryDto
import com.rova.core.network.dto.SupportCreateDto
import com.rova.core.network.dto.SupportCreatedDto
import com.rova.core.network.dto.TravelThemeDto
import kotlinx.serialization.json.JsonPrimitive

// ---- profile ----

fun MeDto.toDomain(): UserProfile = UserProfile(
    id = id,
    displayName = displayName,
    email = email,
    photoUrl = null,
    createdAt = Timestamps.parseOrNull(createdAt),
    setupRequired = setupRequired,
    onboardingCompletedAt = Timestamps.parseOrNull(onboardingCompletedAt),
    roles = roles.mapNotNull { role ->
        when (role) {
            RoleDto.ADMIN -> UserRole.ADMIN
            RoleDto.REVIEWER -> UserRole.REVIEWER
            RoleDto.UNKNOWN -> null
        }
    }.toSet(),
    isCreator = isCreator,
    consents = consents.mapNotNull { it.toDomainOrNull() } + listOfNotNull(locationAuthorization.toContribution()),
    accountPreferences = preferences.toDomain(),
)

fun TravelThemeDto?.toDomain(): VisualTheme? = when (this) {
    TravelThemeDto.BEACH -> VisualTheme.BEACH
    TravelThemeDto.MOUNTAIN -> VisualTheme.MOUNTAIN
    TravelThemeDto.UNKNOWN, null -> null
}

fun VisualTheme.toDto(): TravelThemeDto = when (this) {
    VisualTheme.BEACH -> TravelThemeDto.BEACH
    VisualTheme.MOUNTAIN -> TravelThemeDto.MOUNTAIN
}

/** An appearance this app does not know falls back to SYSTEM, which follows the device. */
fun AppearanceDto.toDomain(): Appearance = when (this) {
    AppearanceDto.LIGHT -> Appearance.LIGHT
    AppearanceDto.DARK -> Appearance.DARK
    AppearanceDto.SYSTEM, AppearanceDto.UNKNOWN -> Appearance.SYSTEM
}

fun Appearance.toDto(): AppearanceDto = when (this) {
    Appearance.LIGHT -> AppearanceDto.LIGHT
    Appearance.DARK -> AppearanceDto.DARK
    Appearance.SYSTEM -> AppearanceDto.SYSTEM
}

fun PreferencesDto.toDomain(): AccountPreferences = AccountPreferences(
    travelTheme = travelTheme.toDomain(),
    appearance = appearance.toDomain(),
    locale = locale,
    distanceUnit = if (distanceUnit == DistanceUnitDto.MI) DistanceUnit.MI else DistanceUnit.KM,
    updatedAt = Timestamps.parse(updatedAt, "Preferences.updated_at"),
)

/** `PATCH /me/preferences` for the local-first theme and appearance. Consent is not part of it. */
fun UserPreferences.toPreferencesUpdate(): PreferencesUpdateDto = PreferencesUpdateDto(
    travelTheme = PatchField.of(visualTheme.toDto()),
    appearance = PatchField.of(appearance.toDto()),
)

/** Server preferences back into the local-first model, keeping the local consent flag. */
fun AccountPreferences.toUserPreferences(local: UserPreferences): UserPreferences = local.copy(
    visualTheme = travelTheme ?: local.visualTheme,
    appearance = appearance,
)

fun displayNameUpdate(name: String): MeUpdateDto = MeUpdateDto(displayName = PatchField.of(name))

fun onboardingCompletedUpdate(): MeUpdateDto = MeUpdateDto(onboardingCompleted = PatchField.of(true))

fun ConsentPurposeDto.toDomainOrNull(): ConsentPurpose? = when (this) {
    ConsentPurposeDto.COMMUNITY_SHARING -> ConsentPurpose.COMMUNITY_SHARING
    ConsentPurposeDto.CROWD_ALERTS -> ConsentPurpose.CROWD_ALERTS
    ConsentPurposeDto.PUSH_NOTIFICATIONS -> ConsentPurpose.PUSH_NOTIFICATIONS
    ConsentPurposeDto.UNKNOWN -> null
}

fun ConsentPurpose.toDto(): ConsentPurposeDto = when (this) {
    ConsentPurpose.LOCATION_CONTRIBUTION -> error("Use the separate location authorization endpoint")
    ConsentPurpose.COMMUNITY_SHARING -> ConsentPurposeDto.COMMUNITY_SHARING
    ConsentPurpose.CROWD_ALERTS -> ConsentPurposeDto.CROWD_ALERTS
    ConsentPurpose.PUSH_NOTIFICATIONS -> ConsentPurposeDto.PUSH_NOTIFICATIONS
}

/** Consents for purposes this app does not know are dropped (never treated as granted). */
fun ConsentDto.toDomainOrNull(): Consent? = purpose.toDomainOrNull()?.let { purpose ->
    Consent(
        purpose = purpose,
        granted = granted,
        policyVersion = policyVersion,
        updatedAt = Timestamps.parseOrNull(updatedAt),
    )
}

fun consentUpdate(granted: Boolean, policyVersion: String): ConsentUpdateDto {
    require(policyVersion.length in 1..32) { "policy_version must be 1..32 characters" }
    return ConsentUpdateDto(granted = granted, policyVersion = policyVersion)
}

fun DataExportDto.toDomain(): DataExport = DataExport(
    generatedAt = Timestamps.parse(generatedAt, "DataExport.generated_at"),
    json = data.toString(),
)

fun DeleteAccountResultDto.toDomain(): AccountDeletion {
    if (!deleted) throw ContractMappingException("DeleteAccountResult.deleted must be true")
    return AccountDeletion(subscriptionNotice = subscriptionNotice)
}

// ---- notifications ----

fun NotificationTypeDto.toDomain(): NotificationType = when (this) {
    NotificationTypeDto.CROWD_ALERT -> NotificationType.CROWD_ALERT
    NotificationTypeDto.CREATOR_APPLICATION -> NotificationType.CREATOR_APPLICATION
    NotificationTypeDto.CREATOR_REWARD -> NotificationType.CREATOR_REWARD
    NotificationTypeDto.SUBSCRIPTION -> NotificationType.SUBSCRIPTION
    NotificationTypeDto.SUPPORT -> NotificationType.SUPPORT
    NotificationTypeDto.COMMUNITY -> NotificationType.COMMUNITY
    NotificationTypeDto.UNKNOWN -> NotificationType.UNKNOWN
}

fun NotificationOutDto.toDomain(): AppNotification = AppNotification(
    id = id,
    type = type.toDomain(),
    title = title,
    body = body,
    createdAt = Timestamps.parse(createdAt, "NotificationOut.created_at"),
    readAt = Timestamps.parseOrNull(readAt),
    deepLink = deepLink,
    payload = data.mapNotNull { (key, value) -> (value as? JsonPrimitive)?.let { key to it.content } }.toMap(),
)

fun NotificationPrefsDto.toDomain(): NotificationPreferences = NotificationPreferences(
    pushEnabled = pushEnabled,
    crowdAlerts = crowdAlerts,
    communityActivity = communityActivity,
    creatorUpdates = creatorUpdates,
    subscriptionUpdates = subscriptionUpdates,
    quietHoursStart = quietHoursStart,
    quietHoursEnd = quietHoursEnd,
    timezone = timezone,
)

/** Full desired state: every field is sent, including explicit nulls that clear quiet hours. */
fun NotificationPreferences.toUpdateDto(): NotificationPrefsUpdateDto = NotificationPrefsUpdateDto(
    pushEnabled = PatchField.of(pushEnabled),
    crowdAlerts = PatchField.of(crowdAlerts),
    communityActivity = PatchField.of(communityActivity),
    creatorUpdates = PatchField.of(creatorUpdates),
    subscriptionUpdates = PatchField.of(subscriptionUpdates),
    quietHoursStart = PatchField.of(quietHoursStart),
    quietHoursEnd = PatchField.of(quietHoursEnd),
    timezone = PatchField.of(timezone),
)

/** The contract registers Android FCM tokens only. */
fun pushToken(token: String): PushTokenInDto {
    require(token.length in 20..4096) { "FCM token must be 20..4096 characters" }
    return PushTokenInDto(token = token)
}

// ---- support ----

fun SupportCategory.toDto(): SupportCategoryDto = when (this) {
    SupportCategory.ACCOUNT -> SupportCategoryDto.ACCOUNT
    SupportCategory.BILLING -> SupportCategoryDto.BILLING
    SupportCategory.MAPS -> SupportCategoryDto.MAPS
    SupportCategory.CROWDS -> SupportCategoryDto.CROWDS
    SupportCategory.CONTENT -> SupportCategoryDto.CONTENT
    SupportCategory.PRIVACY -> SupportCategoryDto.PRIVACY
    SupportCategory.CREATOR -> SupportCategoryDto.CREATOR
    SupportCategory.OTHER -> SupportCategoryDto.OTHER
}

fun SupportRequest.toDto(): SupportCreateDto = SupportCreateDto(
    category = category.toDto(),
    subject = subject,
    message = message,
    contactEmail = contactEmail,
    appVersion = appVersion,
)

fun SupportCreatedDto.toDomain(): SupportTicket = SupportTicket(
    id = id,
    createdAt = Timestamps.parse(createdAt, "SupportCreated.created_at"),
)

fun ContactInfoDto.toDomain(): SupportContact = SupportContact(
    supportEmail = supportEmail?.takeIf { it.isNotBlank() },
    travelAgencyEmail = travelAgencyEmail?.takeIf { it.isNotBlank() },
    helpTopics = helpTopics,
)

fun com.rova.core.network.dto.LocationAuthorizationDto.toContribution(): Consent? =
    if (status == com.rova.core.network.dto.AuthorizationStatusDto.UNKNOWN) null else Consent(
        ConsentPurpose.LOCATION_CONTRIBUTION,
        active && status == com.rova.core.network.dto.AuthorizationStatusDto.GRANTED,
        version,
        Timestamps.parseOrNull(updatedAt),
    )
