package com.rova.core.network.dto

import com.rova.core.network.call.FreshnessDto
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

// /auth/google, /auth/refresh, /auth/logout

@Serializable
@SerialName("GoogleSignInRequest")
data class GoogleSignInRequestDto(
    @SerialName("id_token") val idToken: String,
    @SerialName("nonce") val nonce: String? = null,
) {
    override fun toString(): String = "GoogleSignInRequestDto(<redacted>)"
}

@Serializable
@SerialName("RefreshRequest")
data class RefreshRequestDto(
    @SerialName("refresh_token") val refreshToken: String,
) {
    override fun toString(): String = "RefreshRequestDto(<redacted>)"
}

@Serializable
@SerialName("LogoutRequest")
data class LogoutRequestDto(
    @SerialName("refresh_token") val refreshToken: String? = null,
) {
    override fun toString(): String = "LogoutRequestDto(<redacted>)"
}

@Serializable
@SerialName("SessionTokens")
data class SessionTokensDto(
    @SerialName("access_token") val accessToken: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("token_type") val tokenType: String,
    @SerialName("access_token_expires_at") val accessTokenExpiresAt: String,
    @SerialName("refresh_token_expires_at") val refreshTokenExpiresAt: String? = null,
    @SerialName("user") val user: UserProfileDto,
) {
    override fun toString(): String = "SessionTokensDto(<redacted>, user=${user.id})"
}

// /me, /me/preferences, /me/delete, /me/points

@Serializable
@SerialName("UserProfile")
data class UserProfileDto(
    @SerialName("id") val id: String,
    @SerialName("display_name") val displayName: String? = null,
    @SerialName("email") val email: String? = null,
    @SerialName("photo_url") val photoUrl: String? = null,
    @SerialName("created_at") val createdAt: String? = null,
) {
    override fun toString(): String = "UserProfileDto(id=$id, <personal data redacted>)"
}

@Serializable
@SerialName("ProfileUpdateRequest")
data class ProfileUpdateRequestDto(
    @SerialName("display_name") val displayName: String,
)

@Serializable
@SerialName("UserPreferences")
data class UserPreferencesDto(
    @SerialName("visual_theme") val visualTheme: String,
    @SerialName("appearance") val appearance: String,
    @SerialName("crowd_contribution_consent") val crowdContributionConsent: Boolean,
)

@Serializable
@SerialName("AccountDeletion")
data class AccountDeletionDto(
    @SerialName("status") val status: String,
    @SerialName("scheduled_for") val scheduledFor: String? = null,
)

@Serializable
@SerialName("PointsLedgerEntry")
data class PointsLedgerEntryDto(
    @SerialName("id") val id: String,
    @SerialName("reason") val reason: String,
    @SerialName("points") val points: Int,
    @SerialName("created_at") val createdAt: String,
    @SerialName("description") val description: String? = null,
)

/** Proposal CC-02. */
@Serializable
@SerialName("PointsWallet")
data class PointsWalletDto(
    @SerialName("balance") val balance: Int,
    @SerialName("footprint_points") val footprintPoints: Int,
    @SerialName("referral_points") val referralPoints: Int,
    @SerialName("history") val history: List<PointsLedgerEntryDto> = emptyList(),
    @SerialName("as_of") override val asOf: String? = null,
    @SerialName("valid_until") override val validUntil: String? = null,
) : FreshnessDto

// /notifications, /notifications/preferences, /devices/push-token, /support

@Serializable
@SerialName("Notification")
data class NotificationDto(
    @SerialName("id") val id: String,
    @SerialName("type") val type: String,
    @SerialName("title") val title: String,
    @SerialName("body") val body: String? = null,
    @SerialName("created_at") val createdAt: String,
    @SerialName("read_at") val readAt: String? = null,
    @SerialName("deep_link") val deepLink: String? = null,
)

@Serializable
@SerialName("NotificationPage")
data class NotificationPageDto(
    @SerialName("items") override val items: List<NotificationDto> = emptyList(),
    @SerialName("next_cursor") override val nextCursor: String? = null,
    @SerialName("unread_count") val unreadCount: Int,
) : com.rova.core.network.call.CursorPageDto<NotificationDto>

@Serializable
@SerialName("NotificationPreferences")
data class NotificationPreferencesDto(
    @SerialName("crowd_alerts") val crowdAlerts: Boolean,
    @SerialName("local_awareness") val localAwareness: Boolean,
    @SerialName("footprint_updates") val footprintUpdates: Boolean,
    @SerialName("creator_updates") val creatorUpdates: Boolean,
    @SerialName("subscription_updates") val subscriptionUpdates: Boolean,
)

@Serializable
@SerialName("PushTokenRegistration")
data class PushTokenRegistrationDto(
    @SerialName("token") val token: String,
    @SerialName("provider") val provider: String,
    @SerialName("platform") val platform: String = "android",
    @SerialName("app_version") val appVersion: String,
) {
    override fun toString(): String = "PushTokenRegistrationDto(<redacted>, provider=$provider)"
}

@Serializable
@SerialName("SupportRequest")
data class SupportRequestDto(
    @SerialName("subject") val subject: String,
    @SerialName("message") val message: String,
    @SerialName("contact_email") val contactEmail: String? = null,
) {
    override fun toString(): String = "SupportRequestDto(<redacted>)"
}

@Serializable
@SerialName("SupportTicket")
data class SupportTicketDto(
    @SerialName("id") val id: String,
    @SerialName("received_at") val receivedAt: String,
)
