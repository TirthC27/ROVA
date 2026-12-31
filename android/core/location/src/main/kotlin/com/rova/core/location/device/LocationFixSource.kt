package com.rova.core.location.device

import kotlinx.coroutines.flow.Flow
import javax.inject.Qualifier

/**
 * A raw position from one location backend. Kept inside :core:location; never logged
 * (see docs/android/SECURITY_PRIVACY.md).
 */
data class RawFix(
    val latitude: Double,
    val longitude: Double,
    val accuracyMeters: Float?,
    val timeMillis: Long,
    val speedMps: Float? = null,
    val isMock: Boolean = false,
) {
    override fun toString(): String = "RawFix(<redacted>)"
}

/**
 * One location backend: Google Play services fused location, or the platform LocationManager.
 * Implementations throw [SecurityException] when the permission disappears mid-call.
 */
interface LocationFixSource {
    /** False when the backend cannot be used on this device (for example, no Play services). */
    fun isAvailable(): Boolean

    /** A single fresh fix, or null when the backend has none. Callers bound the wait with a timeout. */
    suspend fun currentFix(precise: Boolean, timeoutMillis: Long): RawFix?

    /** Continuous foreground updates until the collector is cancelled. */
    fun fixes(precise: Boolean, intervalMillis: Long): Flow<RawFix>
}

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class FusedSource

@Qualifier
@Retention(AnnotationRetention.BINARY)
annotation class PlatformSource
