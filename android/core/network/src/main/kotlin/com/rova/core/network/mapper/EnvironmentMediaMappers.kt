package com.rova.core.network.mapper

import com.rova.core.model.AppEnvironment
import com.rova.core.model.BackendMode
import com.rova.core.model.DemoAccountOption
import com.rova.core.model.MediaPurpose
import com.rova.core.model.MediaStatus
import com.rova.core.model.MediaUpload
import com.rova.core.network.call.Timestamps
import com.rova.core.network.dto.DemoAccountKeyDto
import com.rova.core.network.dto.EnvironmentInfoDto
import com.rova.core.network.dto.EnvironmentModeDto
import com.rova.core.network.dto.MediaOutDto
import com.rova.core.network.dto.MediaPurposeDto
import com.rova.core.network.dto.MediaStatusDto

/** The admin account is a moderator tool and is never offered in the app. */
fun EnvironmentInfoDto.toDomain(): AppEnvironment = AppEnvironment(
    mode = when (mode) {
        EnvironmentModeDto.DEMO -> BackendMode.DEMO
        EnvironmentModeDto.LIVE -> BackendMode.LIVE
        EnvironmentModeDto.UNKNOWN -> BackendMode.UNKNOWN
    },
    simulatedData = simulatedData,
    demoSignIn = demoSignIn,
    simulatedPayments = simulatedPayments,
    notice = notice?.takeIf { it.isNotBlank() },
    demoAccounts = demoAccounts
        .filter { it.key != DemoAccountKeyDto.ADMIN && it.key != DemoAccountKeyDto.UNKNOWN }
        .map { DemoAccountOption(key = it.key.wire, description = it.description) },
    contractVersion = contractVersion,
)

/** Wire key for `POST /auth/demo`; null for keys this client does not offer. */
fun demoAccountKeyOrNull(key: String): DemoAccountKeyDto? =
    DemoAccountKeyDto.entries.firstOrNull { it.wire == key && it != DemoAccountKeyDto.ADMIN && it != DemoAccountKeyDto.UNKNOWN }

fun MediaOutDto.toDomain(): MediaUpload = MediaUpload(
    id = id,
    purpose = when (purpose) {
        MediaPurposeDto.FOOTPRINT -> MediaPurpose.FOOTPRINT
        MediaPurposeDto.LOCAL_AWARENESS -> MediaPurpose.LOCAL_AWARENESS
        MediaPurposeDto.UNKNOWN -> null
    },
    status = when (status) {
        MediaStatusDto.PENDING_REVIEW -> MediaStatus.PENDING_REVIEW
        MediaStatusDto.APPROVED -> MediaStatus.APPROVED
        MediaStatusDto.REJECTED -> MediaStatus.REJECTED
        MediaStatusDto.REMOVED -> MediaStatus.REMOVED
        MediaStatusDto.UNKNOWN -> MediaStatus.UNKNOWN
    },
    url = url?.takeIf { status == MediaStatusDto.APPROVED },
    width = width,
    height = height,
    sizeBytes = sizeBytes,
    createdAt = Timestamps.parse(createdAt, "MediaOut.created_at"),
)

fun MediaPurpose.toDto(): MediaPurposeDto = when (this) {
    MediaPurpose.FOOTPRINT -> MediaPurposeDto.FOOTPRINT
    MediaPurpose.LOCAL_AWARENESS -> MediaPurposeDto.LOCAL_AWARENESS
}
