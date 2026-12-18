package com.rova.core.model

import java.time.Instant

/** Backend environment reported by `GET /environment` (contract 0.3.0). */
enum class BackendMode { DEMO, LIVE, UNKNOWN }

/** A demo test account offered by a demo backend for `POST /auth/demo`. */
data class DemoAccountOption(
    /** Contract key: `traveller`, `plus`, `creator`, `newcomer` (`admin` is not offered in the app). */
    val key: String,
    val description: String,
)

data class AppEnvironment(
    val mode: BackendMode,
    /** True on a demo backend: the app shows a persistent "simulated data" label. */
    val simulatedData: Boolean,
    val demoSignIn: Boolean,
    val simulatedPayments: Boolean,
    val notice: String?,
    val demoAccounts: List<DemoAccountOption>,
    val contractVersion: String,
)

enum class MediaPurpose { FOOTPRINT, LOCAL_AWARENESS }

enum class MediaStatus { PENDING_REVIEW, APPROVED, REJECTED, REMOVED, UNKNOWN }

/** A photo uploaded through `POST /media`; attach it with its [id] (`photo_upload_id`). */
data class MediaUpload(
    val id: EntityId,
    val purpose: MediaPurpose?,
    val status: MediaStatus,
    val url: String?,
    val width: Int,
    val height: Int,
    val sizeBytes: Long,
    val createdAt: Instant,
)
