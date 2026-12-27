package com.rova.core.network.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable
import kotlinx.serialization.json.JsonObject

// ---- auth ----

@Serializable
@SerialName("GoogleSignInRequest")
data class GoogleSignInRequestDto(
    /** Single-use Google ID token from Credential Manager. Never logged. */
    @SerialName("id_token") val idToken: String,
    @SerialName("device_label") val deviceLabel: String? = null,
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
@SerialName("SignInResponse")
data class SignInResponseDto(
    @SerialName("token_type") val tokenType: String = "Bearer",
    @SerialName("access_token") val accessToken: String,
    @SerialName("access_expires_at") val accessExpiresAt: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("refresh_expires_at") val refreshExpiresAt: String,
    @SerialName("is_new_user") val isNewUser: Boolean,
    @SerialName("user") val user: MeDto,
) {
    override fun toString(): String = "SignInResponseDto(isNewUser=$isNewUser, tokens=<redacted>)"
}

@Serializable
@SerialName("TokenPair")
data class TokenPairDto(
    @SerialName("token_type") val tokenType: String = "Bearer",
    @SerialName("access_token") val accessToken: String,
    @SerialName("access_expires_at") val accessExpiresAt: String,
    @SerialName("refresh_token") val refreshToken: String,
    @SerialName("refresh_expires_at") val refreshExpiresAt: String,
) {
    override fun toString(): String = "TokenPairDto(<redacted>)"
}

// ---- profile ----

@Serializable
@SerialName("Me")
data class MeDto(
    @SerialName("id") val id: String,
    @SerialName("display_name") val displayName: String?,
    @SerialName("email") val email: String?,
    @SerialName("setup_required") val setupRequired: Boolean,
    @SerialName("onboarding_completed_at") val onboardingCompletedAt: String?,
    @SerialName("created_at") val createdAt: String,
    @SerialName("roles") val roles: List<RoleDto>,
    @SerialName("is_creator") val isCreator: Boolean,
    @SerialName("preferences") val preferences: PreferencesDto,
    @SerialName("consents") val consents: List<ConsentDto>,
    @SerialName("location_authorization") val locationAuthorization: LocationAuthorizationDto,
) {
    override fun toString(): String = "MeDto(id=$id, <redacted>)"
}

/** `PATCH /me`. The server ignores a null display name; omitted fields are unchanged. */
@Serializable
@SerialName("MeUpdate")
data class MeUpdateDto(
    @SerialName("display_name") val displayName: PatchField<String> = PatchField.Absent,
    @SerialName("onboarding_completed") val onboardingCompleted: PatchField<Boolean> = PatchField.Absent,
)

@Serializable
@SerialName("Preferences")
data class PreferencesDto(
    @SerialName("travel_theme") val travelTheme: TravelThemeDto?,
    @SerialName("appearance") val appearance: AppearanceDto,
    @SerialName("locale") val locale: String?,
    @SerialName("distance_unit") val distanceUnit: DistanceUnitDto,
    @SerialName("updated_at") val updatedAt: String,
)

/** `PATCH /me/preferences`. An explicit null `travel_theme` clears the theme. */
@Serializable
@SerialName("PreferencesUpdate")
data class PreferencesUpdateDto(
    @SerialName("travel_theme") val travelTheme: PatchField<TravelThemeDto> = PatchField.Absent,
    @SerialName("appearance") val appearance: PatchField<AppearanceDto> = PatchField.Absent,
    @SerialName("locale") val locale: PatchField<String> = PatchField.Absent,
    @SerialName("distance_unit") val distanceUnit: PatchField<DistanceUnitDto> = PatchField.Absent,
)

@Serializable
@SerialName("Consent")
data class ConsentDto(
    @SerialName("purpose") val purpose: ConsentPurposeDto,
    @SerialName("granted") val granted: Boolean,
    @SerialName("policy_version") val policyVersion: String?,
    @SerialName("updated_at") val updatedAt: String?,
)

@Serializable
@SerialName("ConsentUpdate")
data class ConsentUpdateDto(
    @SerialName("granted") val granted: Boolean,
    /** Version of the privacy text the user was shown (1..32 characters). */
    @SerialName("policy_version") val policyVersion: String,
)

@Serializable
@SerialName("DataExport")
data class DataExportDto(
    @SerialName("generated_at") val generatedAt: String,
    @SerialName("data") val data: JsonObject,
) {
    override fun toString(): String = "DataExportDto(generatedAt=$generatedAt, data=<redacted>)"
}

@Serializable
@SerialName("DeleteAccountRequest")
data class DeleteAccountRequestDto(
    /** Must be the literal string [CONFIRM]. */
    @SerialName("confirm") val confirm: String,
) {
    companion object {
        const val CONFIRM: String = "DELETE"

        fun confirmed(): DeleteAccountRequestDto = DeleteAccountRequestDto(CONFIRM)
    }
}

@Serializable
@SerialName("DeleteAccountResult")
data class DeleteAccountResultDto(
    @SerialName("deleted") val deleted: Boolean,
    @SerialName("subscription_notice") val subscriptionNotice: String?,
)

@Serializable
@SerialName("LocationAuthorization")
data class LocationAuthorizationDto(
    val status: AuthorizationStatusDto,
    @SerialName("disclosure_version") val version: String?,
    @SerialName("required_disclosure_version") val requiredVersion: String?,
    val purposes: List<LocationPurposeDto>,
    @SerialName("crowd_contribution_active") val active: Boolean,
    @SerialName("updated_at") val updatedAt: String?,
    /** 18+ declaration under the accepted disclosure; required for venue presence (0.9.0). */
    @SerialName("adult_confirmed") val adultConfirmed: Boolean = false,
    /** Moves on each withdrawal; presence events carry the value they were made under (0.12.0). */
    @SerialName("consent_generation") val consentGeneration: Int = 1,
)

@Serializable
@SerialName("LocationAuthorizationUpdate")
data class LocationAuthorizationUpdateDto(
    val granted: Boolean,
    @SerialName("disclosure_version") val version: String,
    @SerialName("age_18_or_over") val age18OrOver: Boolean? = null,
)
