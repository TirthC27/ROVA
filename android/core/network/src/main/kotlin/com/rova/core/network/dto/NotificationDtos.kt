package com.rova.core.network.dto

import com.rova.core.network.call.CursorPageDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

// ---- notifications ----

@Serializable
@SerialName("NotificationOut")
data class NotificationOutDto(
    @SerialName("id") val id: String,
    @SerialName("type") val type: NotificationTypeDto,
    @SerialName("title") val title: String,
    @SerialName("body") val body: String,
    /** `rova://` deep link; validated against the allowlist before opening. */
    @SerialName("deep_link") val deepLink: String?,
    @SerialName("data") val data: JsonObject,
    @SerialName("created_at") val createdAt: String,
    @SerialName("read_at") val readAt: String?,
)

@Serializable
@SerialName("NotificationPage")
data class NotificationPageDto(
    @SerialName("items") override val items: List<NotificationOutDto>,
    @SerialName("next_cursor") override val nextCursor: String?,
    @SerialName("unread_count") val unreadCount: Int,
) : CursorPageDto<NotificationOutDto>

@Serializable
@SerialName("NotificationPrefs")
data class NotificationPrefsDto(
    @SerialName("push_enabled") val pushEnabled: Boolean,
    @SerialName("crowd_alerts") val crowdAlerts: Boolean,
    @SerialName("community_activity") val communityActivity: Boolean,
    @SerialName("creator_updates") val creatorUpdates: Boolean,
    @SerialName("subscription_updates") val subscriptionUpdates: Boolean,
    @SerialName("quiet_hours_start") val quietHoursStart: String?,
    @SerialName("quiet_hours_end") val quietHoursEnd: String?,
    @SerialName("timezone") val timezone: String?,
)

/** `PATCH /notifications/preferences`. Every present field is set, including explicit nulls. */
@Serializable
@SerialName("NotificationPrefsUpdate")
data class NotificationPrefsUpdateDto(
    @SerialName("push_enabled") val pushEnabled: PatchField<Boolean> = PatchField.Absent,
    @SerialName("crowd_alerts") val crowdAlerts: PatchField<Boolean> = PatchField.Absent,
    @SerialName("community_activity") val communityActivity: PatchField<Boolean> = PatchField.Absent,
    @SerialName("creator_updates") val creatorUpdates: PatchField<Boolean> = PatchField.Absent,
    @SerialName("subscription_updates") val subscriptionUpdates: PatchField<Boolean> = PatchField.Absent,
    @SerialName("quiet_hours_start") val quietHoursStart: PatchField<String> = PatchField.Absent,
    @SerialName("quiet_hours_end") val quietHoursEnd: PatchField<String> = PatchField.Absent,
    @SerialName("timezone") val timezone: PatchField<String> = PatchField.Absent,
)

/** FCM registration token. Never logged. */
@Serializable
@SerialName("PushTokenIn")
data class PushTokenInDto(
    @SerialName("token") val token: String,
    @SerialName("platform") val platform: String = PLATFORM_ANDROID,
) {
    override fun toString(): String = "PushTokenInDto(<redacted>)"

    companion object {
        const val PLATFORM_ANDROID: String = "android"
    }
}

// ---- support ----

@Serializable
@SerialName("ContactInfo")
data class ContactInfoDto(
    @SerialName("support_email") val supportEmail: String?,
    @SerialName("travel_agency_email") val travelAgencyEmail: String?,
    @SerialName("help_topics") val helpTopics: List<String>,
)

@Serializable
@SerialName("SupportCreate")
data class SupportCreateDto(
    @SerialName("category") val category: SupportCategoryDto,
    @SerialName("subject") val subject: String,
    @SerialName("message") val message: String,
    /** Required when not signed in. */
    @SerialName("contact_email") val contactEmail: String? = null,
    @SerialName("app_version") val appVersion: String? = null,
) {
    override fun toString(): String = "SupportCreateDto(category=$category, <redacted>)"
}

@Serializable
@SerialName("SupportCreated")
data class SupportCreatedDto(
    @SerialName("id") val id: String,
    /** Always `open`. */
    @SerialName("status") val status: String,
    @SerialName("created_at") val createdAt: String,
)
