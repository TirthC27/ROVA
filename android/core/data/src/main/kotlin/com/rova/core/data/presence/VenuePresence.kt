package com.rova.core.data.presence

import android.content.Context
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import com.rova.core.common.dispatchers.ApplicationScope
import com.rova.core.common.result.DataResult
import com.rova.core.data.cache.DataClock
import com.rova.core.data.session.AccountState
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.location.device.RawFix
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.AuthorizationStatusDto
import com.rova.core.network.dto.LocationAuthorizationDto
import com.rova.core.network.dto.LocationAuthorizationUpdateDto
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.GeofenceService
import com.rova.core.network.service.ProfileService
import dagger.Lazy
import dagger.hilt.android.qualifiers.ApplicationContext
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import java.io.File
import javax.inject.Inject
import javax.inject.Singleton

/** What the venue detection consent screen needs from the server. */
data class VenuePresenceSetup(
    /** Disclosure version to accept, or null while the server has none (the feature is then hidden). */
    val disclosureVersion: String?,
    /** `granted` with the 18+ declaration under the current disclosure. */
    val authorized: Boolean,
)

/** Consent entry points for the UI and the lifecycle hooks of the app. */
interface VenuePresence {
    suspend fun setup(): DataResult<VenuePresenceSetup>

    /** Records the accepted disclosure and the user's 18+ declaration. */
    suspend fun authorize(disclosureVersion: String): DataResult<VenuePresenceSetup>

    /** Call when the app is opened. */
    fun onAppStart()

    /** Call on every resume; at most one check per few minutes does any work. */
    fun onAppForeground()

    /** Call after a location permission result. */
    fun onPermissionsChanged()

    /** Stops all monitoring and deletes local presence data. */
    suspend fun withdraw()

    /**
     * True while the signed-in account has withdrawn on this device and the server has not
     * confirmed it: monitoring is off here, the server copy is not updated yet.
     */
    val withdrawalPending: Flow<Boolean> get() = flowOf(false)

    /** Call when an account is signed in: sends its pending withdrawal without waiting for backoff. */
    fun syncPendingWithdrawal() = Unit
}

private fun LocationAuthorizationDto.allowsPresence() = status == AuthorizationStatusDto.GRANTED && adultConfirmed

private fun LocationAuthorizationDto.toSetup() = VenuePresenceSetup(requiredVersion?.takeIf { it.isNotBlank() }, allowsPresence())

/** Builds the [PresenceEngine] over the Android implementations and exposes it to the app. */
@Singleton
class VenuePresenceController @Inject internal constructor(
    @ApplicationContext context: Context,
    geofencing: PlayServicesGeofencing,
    fixes: DevicePresenceFixes,
    permissions: AndroidPresencePermissions,
    scheduler: WorkManagerPresenceScheduler,
    private val profile: Lazy<ProfileService>,
    crowds: Lazy<CrowdService>,
    boundaries: Lazy<GeofenceService>,
    account: AccountState,
    clock: DataClock,
    private val preferences: RovaPreferencesDataSource,
    private val withdrawals: ConsentWithdrawals,
    @ApplicationScope private val scope: CoroutineScope,
) : VenuePresence {

    private val engine: PresenceEngine by lazy {
        val directory = File(context.noBackupFilesDir, "presence")
        val dataStore = PreferenceDataStoreFactory.create(scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)) {
            File(directory, "state.preferences_pb")
        }
        PresenceEngine(
            store = PresenceStore(dataStore, File(directory, "cells")),
            geofencing = geofencing,
            fixes = fixes,
            permissions = permissions,
            authorization = {
                (safeApiCall { profile.get().getLocationAuthorization() } as? DataResult.Success)?.data
                    ?.let { PresenceAuthorization(it.allowsPresence(), it.consentGeneration) }
            },
            scheduler = scheduler,
            crowds = crowds.get(),
            boundaries = boundaries.get(),
            account = account,
            clock = clock,
            revokedOnDevice = ::revokedOnDevice,
        )
    }

    private suspend fun revokedOnDevice(): Boolean =
        preferences.data.first().contributionRevoked || withdrawals.isPending()

    override val withdrawalPending: Flow<Boolean> get() = withdrawals.pendingForAccount

    override fun syncPendingWithdrawal() {
        scope.launch { runCatching { withdrawals.resume() } }
    }

    override suspend fun setup(): DataResult<VenuePresenceSetup> {
        val result = safeApiCall({ profile.get().getLocationAuthorization() }) { it.toSetup() }
        // A withdrawal the server has not received still shows as off, so it can be granted again.
        return if (result is DataResult.Success && revokedOnDevice()) {
            DataResult.Success(result.data.copy(authorized = false))
        } else {
            result
        }
    }

    override suspend fun authorize(disclosureVersion: String): DataResult<VenuePresenceSetup> {
        val result = withdrawals.grant {
            safeApiCall({
                profile.get().setLocationAuthorization(LocationAuthorizationUpdateDto(true, disclosureVersion, age18OrOver = true))
            }) { it.toSetup() }
        }
        if (result is DataResult.Success && result.data.authorized) preferences.setContributionRevoked(false)
        return result
    }

    @Volatile
    private var lastForegroundCheck = 0L

    override fun onAppStart() {
        lastForegroundCheck = System.currentTimeMillis()
        scope.launch { runCatching { engine.onAppStart() } }
    }

    override fun onAppForeground() {
        val now = System.currentTimeMillis()
        if (now - lastForegroundCheck < FOREGROUND_INTERVAL_MILLIS) return
        lastForegroundCheck = now
        scope.launch { runCatching { engine.onResume() } }
    }

    override fun onPermissionsChanged() {
        lastForegroundCheck = System.currentTimeMillis()
        scope.launch {
            runCatching {
                engine.onAppStart()
                engine.onForeground()
            }
        }
    }

    override suspend fun withdraw() = engine.withdraw()

    internal suspend fun run(job: PresenceJob): Boolean {
        when (job) {
            PresenceJob.REGION, PresenceJob.REGION_RECHECK, PresenceJob.CELLS -> engine.runRegion(job)
            PresenceJob.DWELL -> engine.runDwell()
            PresenceJob.RECHECK -> engine.runRecheck()
            PresenceJob.HEARTBEAT -> engine.runHeartbeat()
            PresenceJob.UPLOAD -> return engine.runUpload()
        }
        return false
    }

    internal suspend fun onEnter(requestIds: List<String>, triggering: RawFix?) = engine.onVenueEnter(requestIds, triggering)

    internal suspend fun onExit(requestIds: List<String>, triggering: RawFix?) {
        if (Fence.REGION_ID in requestIds) engine.onRegionExit()
        if (requestIds.any { Fence.venueIdOf(it) != null }) engine.onVenueExit(requestIds, triggering)
    }

    internal suspend fun onGeofencesLost() = engine.onGeofencesLost()

    private companion object {
        const val FOREGROUND_INTERVAL_MILLIS = 5 * 60_000L
    }
}
