package com.rova.core.entitlements
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.Entitlements
import com.rova.core.model.OfflineProofKey
import com.rova.core.model.PlusFeature
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.service.BillingService
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.transformLatest
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import java.time.Duration
import java.time.Instant
/**
 * The app's [PlusGate] (Task 11, ADR-A254 to ADR-A257).
 *
 * Sources, in order of authority:
 * 1. `GET /api/v1/entitlements`, fetched for the signed-in user on sign-in (and restore), on app
 *    foreground, when Plus access reaches `plus_until`, and on [refresh] (after purchase
 *    verification). While the latest fetch in this process succeeded, access follows the
 *    server's `features` exactly.
 * 2. Otherwise (offline, 5xx, 429, or before the first fetch completes) the cached signed offline
 *    proof (ADR-B009) decides: Granted for the features in a proof whose Ed25519 signature
 *    verifies against the cached JWKS, whose `sub` is the signed-in user and whose `exp` (±5 min)
 *    has not passed; OfflineExpired once it has, or when there is no valid proof for a cached
 *    Plus account; Locked for a cached free account.
 *
 * There is no local override, debug flag or setter. Granted is a UX decision only: every Plus
 * endpoint is still authorised server-side, and a `403 plus_required` from a feature endpoint
 * wins over the gate (features must show their locked state and should call [refresh]).
 */
@OptIn(ExperimentalCoroutinesApi::class)
internal class DefaultPlusGate(
    private val session: SessionRepository,
    private val billing: BillingService,
    private val cache: EntitlementsCache,
    foreground: AppForegroundSignal,
    private val scope: CoroutineScope,
    private val now: () -> Instant = Instant::now,
) : PlusGate {
    private val gate = MutableStateFlow<GateState>(GateState.Restoring)
    private val refreshMutex = Mutex()
    @Volatile
    private var userJob: Job? = null
    @Volatile
    private var expiryRefresh: Job? = null
    /** User and time of the latest successful fetch; throttles the foreground refresh only. */
    @Volatile
    private var lastFetch: Pair<String, Instant>? = null

    override val entitlements: StateFlow<Entitlements?> = gate
        .map { (it as? GateState.SignedIn)?.snapshot?.entitlements }
        .stateIn(scope, SharingStarted.Eagerly, null)
    init {
        scope.launch { session.state.collect { onSessionState(it) } }
        scope.launch {
            foreground.foregrounded.collect {
                if (session.state.value is SessionState.SignedIn && !fetchedRecently()) refresh()
            }
        }
    }
    override fun access(feature: PlusFeature): Flow<FeatureAccess> = gate
        .transformLatest { state ->
            // Re-evaluates when a time-bound grant (the offline proof) runs out.
            while (true) {
                val at = now()
                val decision = decide(feature, state, at)
                emit(decision.access)
                val next = decision.reevaluateAt ?: break
                delay(Duration.between(at, next).toMillis().coerceAtLeast(0) + 1)
            }
        }
        .distinctUntilChanged()
    /**
     * Fetches `GET /entitlements` for the signed-in user (and the JWKS when the proof's key is not
     * cached or the cached keys are older than 24 h), caches the result and updates every
     * [access] flow. Returns `Failure(SessionExpired)` without a request when signed out.
     * Calls are serialised, so a refresh after a purchase always fetches after the purchase.
     */
    override suspend fun refresh(): DataResult<Entitlements> =
        // Runs in the gate's scope: a caller that goes away (closed screen) does not abort the
        // fetch half-way, so the gate never stays "loading".
        scope.async { refreshLocked() }.await()
    private suspend fun refreshLocked(): DataResult<Entitlements> = refreshMutex.withLock {
        val userId = signedInUser() ?: return@withLock DataResult.Failure(RovaError.SessionExpired)
        updateFor(userId) { it.copy(loading = true) }
        val result = safeApiCall({ billing.getEntitlements() }) { it.toDomain() }
        if (signedInUser() != userId) return@withLock DataResult.Failure(RovaError.SessionExpired)
        when (result) {
            is DataResult.Success -> {
                lastFetch = userId to now()
                val previous = (gate.value as? GateState.SignedIn)?.takeIf { it.userId == userId }?.snapshot
                val (keys, keysFetchedAt) = keysFor(result.data, previous)
                val snapshot = Snapshot.of(userId, CachedEntitlements(result.data, keys, keysFetchedAt))
                cache.write(userId, snapshot.cached)
                if (signedInUser() == userId) {
                    updateFor(userId) { GateState.SignedIn(userId, snapshot, fresh = true, loading = false, error = null) }
                    scheduleExpiryRefresh(result.data.expiresAt)
                }
            }
            is DataResult.Failure ->
                updateFor(userId) { it.copy(fresh = false, loading = false, error = result.error) }
        }
        result
    }
    private suspend fun onSessionState(state: SessionState) {
        when (state) {
            SessionState.Restoring -> gate.value = GateState.Restoring
            SessionState.SignedOut, is SessionState.Expired -> {
                userJob?.cancel()
                expiryRefresh?.cancel()
                gate.value = GateState.SignedOut
            }
            is SessionState.SignedIn -> {
                val userId = state.userId
                if ((gate.value as? GateState.SignedIn)?.userId == userId) return
                userJob?.cancel()
                expiryRefresh?.cancel()
                gate.value = GateState.SignedIn(userId, snapshot = null, fresh = false, loading = true, error = null)
                userJob = scope.launch {
                    cache.read(userId)?.let { cached ->
                        // Offline baseline until the fetch answers; never replaces a fetched result.
                        updateFor(userId) { current ->
                            if (current.snapshot == null) current.copy(snapshot = Snapshot.of(userId, cached)) else current
                        }
                    }
                    refresh()
                }
            }
        }
    }
    private suspend fun keysFor(entitlements: Entitlements, previous: Snapshot?): Pair<List<OfflineProofKey>, Instant?> {
        val cachedKeys = previous?.cached?.keys.orEmpty()
        val cachedAt = previous?.cached?.keysFetchedAt
        val proof = entitlements.offlineProof ?: return cachedKeys to cachedAt
        val kid = OfflineProofVerifier.keyId(proof)
        val at = now()
        val upToDate = cachedAt != null && Duration.between(cachedAt, at) < KEYS_MAX_AGE &&
            (if (kid != null) cachedKeys.any { it.keyId == kid } else cachedKeys.isNotEmpty())
        if (upToDate) return cachedKeys to cachedAt
        return when (val keys = safeApiCall({ billing.getEntitlementKeys() }) { it.toDomain() }) {
            is DataResult.Success -> keys.data to at
            // Keep what we had; without the key the proof simply does not verify offline.
            is DataResult.Failure -> cachedKeys to cachedAt
        }
    }
    private fun scheduleExpiryRefresh(expiresAt: Instant?) {
        expiryRefresh?.cancel()
        if (expiresAt == null) return
        val wait = Duration.between(now(), expiresAt).toMillis()
        if (wait <= 0) return
        expiryRefresh = scope.launch {
            delay(wait + EXPIRY_REFRESH_DELAY_MILLIS)
            refresh()
        }
    }
    /**
     * True while the server answer on screen is under [FOREGROUND_MIN_INTERVAL] old and Plus has not
     * run out, so a quick app switch sends no request. Purchases call [refresh] directly.
     */
    private fun fetchedRecently(): Boolean {
        val state = gate.value as? GateState.SignedIn ?: return false
        val (userId, at) = lastFetch ?: return false
        val time = now()
        val expiresAt = state.snapshot?.entitlements?.expiresAt
        return state.fresh && userId == state.userId && userId == signedInUser() &&
            !time.isBefore(at) && Duration.between(at, time) < FOREGROUND_MIN_INTERVAL &&
            (expiresAt == null || time.isBefore(expiresAt))
    }

    private fun signedInUser(): String? = (session.state.value as? SessionState.SignedIn)?.userId
    /**
     * Applies [transform] only while the gate belongs to [userId]. The signed-in gate state is
     * created by [onSessionState] alone, so a late result never resurrects a signed-out user.
     */
    private fun updateFor(userId: String, transform: (GateState.SignedIn) -> GateState.SignedIn) {
        gate.update { current ->
            if (current is GateState.SignedIn && current.userId == userId) transform(current) else current
        }
    }
    companion object {
        /** Re-fetch the JWKS when the cached copy is older than this. */
        val KEYS_MAX_AGE: Duration = Duration.ofHours(24)
        val FOREGROUND_MIN_INTERVAL: Duration = Duration.ofMinutes(5)
        private const val EXPIRY_REFRESH_DELAY_MILLIS = 1_000L
    }
}
/** Everything the gate knows; [decide] turns it into a [FeatureAccess]. */
internal sealed interface GateState {
    data object Restoring : GateState
    data object SignedOut : GateState
    data class SignedIn(
        val userId: String,
        /** Latest known entitlements (fetched in this process or from the cache). */
        val snapshot: Snapshot?,
        /** True while the latest fetch in this process succeeded. */
        val fresh: Boolean,
        val loading: Boolean,
        /** Error of the latest fetch, if it failed. */
        val error: RovaError?,
    ) : GateState
}
/** Entitlements plus the result of verifying their offline proof for the user. */
internal class Snapshot private constructor(val cached: CachedEntitlements, val proof: ProofCheck?) {
    val entitlements: Entitlements get() = cached.entitlements
    override fun toString(): String = "Snapshot(${cached.entitlements}, proof=${proof?.let { it::class.simpleName }})"
    companion object {
        fun of(userId: String, cached: CachedEntitlements): Snapshot =
            Snapshot(cached, cached.entitlements.offlineProof?.let { OfflineProofVerifier.verify(it, cached.keys, userId) })
    }
}
internal data class Decision(val access: FeatureAccess, val reevaluateAt: Instant? = null)
/** Pure access decision for [feature] at [now] (ADR-A256). */
internal fun decide(feature: PlusFeature, state: GateState, now: Instant): Decision = when (state) {
    GateState.Restoring -> Decision(FeatureAccess.Checking)
    GateState.SignedOut -> Decision(FeatureAccess.SignInRequired)
    is GateState.SignedIn -> decideSignedIn(feature, state, now)
}
private fun decideSignedIn(feature: PlusFeature, state: GateState.SignedIn, now: Instant): Decision {
    val snapshot = state.snapshot
    val error = state.error
    if (snapshot == null) {
        return if (state.loading || error == null) Decision(FeatureAccess.Checking) else Decision(FeatureAccess.Unknown(error.reason()))
    }
    if (state.fresh) {
        // Server-confirmed in this process. `features` is empty unless tier = plus, and never
        // contains LOCAL_AWARENESS_UNLIMITED (no contract counterpart).
        return Decision(if (feature in snapshot.entitlements.features) FeatureAccess.Granted else FeatureAccess.Locked)
    }
    // The server refused for a reason the offline proof cannot override (403, 4xx, 401).
    if (error != null && !error.allowsOfflineFallback()) return Decision(FeatureAccess.Unknown(error.reason()))
    val check = snapshot.proof
    if (check is ProofCheck.Valid) {
        val proof = check.proof
        if (!proof.isValidAt(now)) return Decision(FeatureAccess.OfflineExpired)
        val access = if (feature in proof.features) FeatureAccess.Granted else FeatureAccess.Locked
        return Decision(access, reevaluateAt = proof.validUntil)
    }
    // No verifiable proof: a cached Plus account must go online again; a cached free one is locked.
    return Decision(if (snapshot.entitlements.isPlus) FeatureAccess.OfflineExpired else FeatureAccess.Locked)
}
private fun RovaError.allowsOfflineFallback(): Boolean = when (this) {
    RovaError.Offline, is RovaError.Server, is RovaError.RateLimited, is RovaError.Unknown, is RovaError.NotConfigured -> true
    RovaError.SessionExpired, is RovaError.Forbidden, is RovaError.Validation, RovaError.NotFound -> false
}
/** Short reason for [FeatureAccess.Unknown]; never contains user data. */
private fun RovaError.reason(): String = when (this) {
    RovaError.Offline -> "offline"
    RovaError.SessionExpired -> "session_expired"
    is RovaError.Forbidden -> code ?: "forbidden"
    RovaError.NotFound -> "not_found"
    is RovaError.Validation -> code ?: "validation_failed"
    is RovaError.RateLimited -> "rate_limited"
    is RovaError.Server -> code ?: "server_error"
    is RovaError.NotConfigured -> "${what}_not_configured"
    is RovaError.Unknown -> "unknown"
}
