package com.rova.core.data.presence

import com.rova.core.location.device.RawFix

/** A circle to register natively. */
internal data class Fence(val requestId: String, val lat: Double, val lon: Double, val radiusMeters: Float) {
    override fun toString(): String = "Fence($requestId)"

    companion object {
        const val REGION_ID = "rova:region"
        private const val VENUE_PREFIX = "rova:v:"

        fun venueRequestId(venueId: String, version: String): String = "$VENUE_PREFIX$venueId:$version"

        fun venueIdOf(requestId: String): String? =
            requestId.takeIf { it.startsWith(VENUE_PREFIX) }?.removePrefix(VENUE_PREFIX)?.substringBeforeLast(':')
    }
}

/** Native geofencing. Every method returns false instead of throwing. */
internal interface PresenceGeofencing {
    /** ENTER and EXIT, with an initial ENTER trigger. */
    suspend fun addVenues(fences: List<Fence>): Boolean

    /** EXIT only. Re-adding the same request id replaces the circle. */
    suspend fun addRegion(fence: Fence): Boolean

    suspend fun remove(requestIds: List<String>): Boolean

    suspend fun removeAll()
}

internal interface PresenceFixes {
    /** One bounded current fix, or null. Never continuous updates. */
    suspend fun current(): RawFix?
}

internal fun interface PresencePermissions {
    /** Precise AND background location are both granted. */
    fun canMonitor(): Boolean
}

/** [authorized]: `granted` and `adult_confirmed`. [generation]: the server's consent generation. */
internal data class PresenceAuthorization(val authorized: Boolean, val generation: Int)

internal fun interface PresenceAuthorizationSource {
    /** From the server, null when it cannot be read now. */
    suspend fun current(): PresenceAuthorization?
}

/** Unique one-time jobs. There is no periodic work, alarm or push trigger. */
internal enum class PresenceJob(val workName: String, val needsNetwork: Boolean = false) {
    REGION("rova-presence-region"),
    REGION_RECHECK("rova-presence-region-recheck"),
    CELLS("rova-presence-cells", needsNetwork = true),
    DWELL("rova-presence-dwell"),
    RECHECK("rova-presence-recheck"),
    HEARTBEAT("rova-presence-heartbeat"),
    UPLOAD("rova-presence-upload", needsNetwork = true),
}

internal enum class JobPolicy { REPLACE, KEEP, APPEND }

internal interface PresenceScheduler {
    fun schedule(job: PresenceJob, delaySeconds: Long, policy: JobPolicy)

    fun cancel(job: PresenceJob)

    fun cancelAll()
}
