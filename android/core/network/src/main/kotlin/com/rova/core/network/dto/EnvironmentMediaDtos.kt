package com.rova.core.network.dto

import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

/*
 * Contract 0.3.0 additions: environment discovery, demo sign-in, photo uploads and footprint flags.
 * `/auth/demo` and simulated payments are honoured only by a demo backend; a live backend refuses
 * them (403 demo_provider_disabled / 404), and only the demo flavour ever calls them.
 */

/** `GET /environment`. The app shows a persistent demo label while [simulatedData] is true. */
@Serializable
@SerialName("EnvironmentInfo")
data class EnvironmentInfoDto(
    @SerialName("mode") val mode: EnvironmentModeDto,
    @SerialName("simulated_data") val simulatedData: Boolean,
    @SerialName("demo_sign_in") val demoSignIn: Boolean,
    @SerialName("simulated_payments") val simulatedPayments: Boolean,
    @SerialName("notice") val notice: String?,
    @SerialName("demo_accounts") val demoAccounts: List<DemoAccountInfoDto>,
    @SerialName("contract_version") val contractVersion: String,
)

@Serializable
@SerialName("DemoAccountInfo")
data class DemoAccountInfoDto(
    @SerialName("key") val key: DemoAccountKeyDto,
    @SerialName("description") val description: String,
)

/** `POST /auth/demo` (demo backend only). */
@Serializable
@SerialName("DemoSignInRequest")
data class DemoSignInRequestDto(
    @SerialName("account") val account: DemoAccountKeyDto,
)

/** `POST /media` result and `GET /media/{id}` metadata. */
@Serializable
@SerialName("MediaOut")
data class MediaOutDto(
    @SerialName("id") val id: String,
    @SerialName("purpose") val purpose: MediaPurposeDto,
    @SerialName("status") val status: MediaStatusDto,
    @SerialName("url") val url: String?,
    @SerialName("width") val width: Int,
    @SerialName("height") val height: Int,
    @SerialName("size_bytes") val sizeBytes: Long,
    @SerialName("created_at") val createdAt: String,
)

/** `POST /footprints/{id}/flags` */
@Serializable
@SerialName("FootprintFlagRequest")
data class FootprintFlagRequestDto(
    @SerialName("reason") val reason: FootprintFlagReasonDto,
)
