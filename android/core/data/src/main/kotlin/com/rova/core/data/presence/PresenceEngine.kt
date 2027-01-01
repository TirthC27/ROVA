package com.rova.core.data.presence

import com.rova.core.data.cache.DataClock
import com.rova.core.data.session.AccountState
import com.rova.core.location.device.RawFix
import com.rova.core.location.geometry.GeoPoint
import com.rova.core.location.geometry.GridCells
import com.rova.core.location.geometry.VenueCandidate
import com.rova.core.location.geometry.VenueSelection
import com.rova.core.location.geometry.distanceMeters
import com.rova.core.location.geometry.selectVenue
import com.rova.core.network.call.errorFrom
import com.rova.core.network.call.retryAfterSeconds
import com.rova.core.network.dto.GeofenceCellResponseDto
import com.rova.core.network.dto.PresenceAccuracyBandDto
import com.rova.core.network.dto.PresenceEventInDto
import com.rova.core.network.dto.PresenceEventTypeDto
import com.rova.core.network.dto.PresenceResultStatusDto
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.GeofenceService
import com.rova.core.common.result.RovaError
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import okhttp3.Headers
import java.time.Instant
import java.time.OffsetDateTime
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter
import java.util.UUID

/**
 * Regional monitoring, venue geofences, the visit state machine, rechecks, heartbeat and the
 * offline queue (contract 0.9.0 §10). Coordinates live only in memory: they are never persisted,
 * uploaded or logged.
 *
 * Every state change runs in [transaction] (one at a time). Fixes and HTTP calls happen outside
 * it, so a geofence broadcast is never blocked by the network. Scheduler calls are applied after
 * the state is saved, because cancelling a job may cancel the very worker that asked for it.
 */
internal class PresenceEngine(
    private val store: PresenceStore,
    private val geofencing: PresenceGeofencing,
    private val fixes: PresenceFixes,
    private val permissions: PresencePermissions,
    private val authorization: PresenceAuthorizationSource,
    private val scheduler: PresenceScheduler,
    private val crowds: CrowdService,
    private val boundaries: GeofenceService,
    private val account: AccountState,
    private val clock: DataClock,
    private val eventIds: () -> String = { UUID.randomUUID().toString() },
    /** Withdrawn on this device, whatever the server still says. */
    private val revokedOnDevice: suspend () -> Boolean = { false },
) {
    private val mutex = Mutex()
    private val downloads = Mutex()

    private class Txn(val s: PresenceState) {
        val effects = mutableListOf<() -> Unit>()
    }

    private suspend fun <T> transaction(block: suspend Txn.() -> T): T = mutex.withLock {
        val txn = Txn(store.load())
        val day = now() / 86_400_000L
        if (txn.s.day != day) {
            txn.s.day = day
            txn.s.enterChecks = 0
            txn.s.recheckFixes = 0
            txn.s.cellRequests = 0
        }
        val result = txn.block()
        store.save(txn.s)
        txn.effects.forEach { it() }
        result
    }

    private fun now(): Long = clock.now().toEpochMilli()

    private fun Txn.schedule(job: PresenceJob, delaySeconds: Long = 0, policy: JobPolicy = JobPolicy.REPLACE) {
        effects += { scheduler.schedule(job, delaySeconds, policy) }
    }

    private fun Txn.cancel(job: PresenceJob) {
        effects += { scheduler.cancel(job) }
    }

    // ---- Authorization and lifecycle -------------------------------------------------------

    /** Turns monitoring on after the server confirmed consent and adulthood. */
    suspend fun enable(generation: Int? = null) {
        if (!permissions.canMonitor()) return
        transaction {
            // Read under the lock: a concurrent withdrawal either sets this first or clears after us.
            if (revokedOnDevice()) return@transaction
            s.authorized = true
            generation?.let { adopt(it) }
            schedule(PresenceJob.REGION, policy = JobPolicy.KEEP)
        }
    }

    /** A newer generation means a withdrawal happened elsewhere: what was queued before it can never count. */
    private fun Txn.adopt(generation: Int) {
        s.consentGeneration = generation
        s.queue = s.queue.filter { it.consentGeneration == generation }
    }

    /**
     * Withdrawal (in app, OS permission revoked, sign-out, account deletion): remove every
     * geofence, cancel all work and delete state, pending set, queue and cached cells.
     */
    suspend fun withdraw() = mutex.withLock {
        val registered = store.load().registered.toList()
        geofencing.removeAll()
        if (registered.isNotEmpty()) geofencing.remove(registered)
        store.clear()
        scheduler.cancelAll()
    }

    /** True while monitoring may run; withdraws when a previously enabled precondition is gone. */
    private suspend fun guard(): Boolean {
        val s = mutex.withLock { store.load() }
        if (!s.authorized) return false
        // Also covers a process that died between recording a withdrawal and stopping monitoring.
        if (!permissions.canMonitor() || !account.isSignedIn() || revokedOnDevice()) {
            withdraw()
            return false
        }
        return true
    }

    /** App start: re-checks authorization, drops expired visits and re-registers by diff. */
    suspend fun onAppStart() {
        if (!permissions.canMonitor()) {
            if (mutex.withLock { store.load() }.authorized) withdraw()
            return
        }
        if (!account.isSignedIn()) return
        val server = authorization.current()
        if (server?.authorized == false) {
            if (mutex.withLock { store.load() }.authorized) withdraw()
            return
        }
        server?.let { enable(it.generation) }
        if (!guard()) return
        transaction {
            val expiry = (s.policy.freshSeconds + s.policy.graceSeconds) * 1000
            if (s.phase == VisitPhase.ACTIVE_PRESENCE && now() - s.lastConfirmedAt > expiry) endPresence()
            if (s.phase == VisitPhase.CANDIDATE && now() - s.candidateSince > PresenceLimits.CANDIDATE_TIMEOUT_MS) {
                s.phase = VisitPhase.OUTSIDE
                cancel(PresenceJob.DWELL)
            }
            schedule(PresenceJob.REGION, policy = JobPolicy.KEEP)
            if (s.queue.isNotEmpty()) schedule(PresenceJob.UPLOAD, policy = JobPolicy.APPEND)
        }
    }

    /** Boot, package replace or `GEOFENCE_NOT_AVAILABLE`: the system dropped every geofence. */
    suspend fun onGeofencesLost() {
        if (!guard()) return
        transaction {
            s.registered = emptySet()
            schedule(PresenceJob.REGION, policy = JobPolicy.KEEP)
        }
    }

    /** A resume: checks the permissions, then looks for a visit or (not yet enabled) re-reads consent. */
    suspend fun onResume() {
        if (mutex.withLock { store.load() }.authorized) onForeground() else onAppStart()
    }

    /** App open with a reliable inside fix may start a CANDIDATE, outside the daily caps. */
    suspend fun onForeground() {
        if (!guard()) return
        val phase = mutex.withLock { store.load() }.phase
        if (phase != VisitPhase.OUTSIDE && phase != VisitPhase.OUTSIDE_OR_UNCERTAIN) return
        if (mutex.withLock { store.load() }.registered.none { Fence.venueIdOf(it) != null }) return
        val fix = fixes.current() ?: return
        transaction {
            val selection = evaluate(fix)
            if (s.authorized && selection is VenueSelection.Inside) startCandidate(selection.venueId)
        }
    }

    // ---- Geofence transitions ---------------------------------------------------------------

    /** Regional EXIT: debounced, the region work does the rest. */
    suspend fun onRegionExit() {
        if (!guard()) return
        transaction { schedule(PresenceJob.REGION, PresenceLimits.REGION_DEBOUNCE_S, JobPolicy.KEEP) }
    }

    suspend fun onVenueEnter(requestIds: List<String>, triggering: RawFix?) {
        if (!guard()) return
        val ids = requestIds.mapNotNull(Fence::venueIdOf)
        val due = transaction {
            val now = now()
            val due = ids.filter { now - (s.enterCheckedAt[it] ?: 0) >= PresenceLimits.ENTER_CHECK_INTERVAL_MS }
            if (due.isEmpty() || s.enterChecks >= PresenceLimits.MAX_ENTER_CHECKS_PER_DAY) return@transaction emptyList()
            s.enterChecks++
            s.enterCheckedAt = s.enterCheckedAt.filterValues { now - it < PresenceLimits.ENTER_CHECK_INTERVAL_MS } +
                due.associateWith { now }
            due
        }
        if (due.isEmpty()) return
        val maxAccuracy = mutex.withLock { store.load() }.policy.maxAccuracyM
        val fix = triggering?.takeIf { meetsPresenceRules(it, maxAccuracy) } ?: fixes.current()
        transaction {
            if (!s.authorized) return@transaction
            val selection = fix?.let { evaluate(it) }
            if (selection is VenueSelection.Inside) {
                val current = s.venueId == selection.venueId &&
                    (s.phase == VisitPhase.CANDIDATE || s.phase == VisitPhase.ACTIVE_PRESENCE)
                if (!current) startCandidate(selection.venueId)
            } else {
                startRecheckSequence(due.filter { it != s.venueId || s.phase != VisitPhase.ACTIVE_PRESENCE })
            }
        }
    }

    suspend fun onVenueExit(requestIds: List<String>, triggering: RawFix?) {
        if (!guard()) return
        val ids = requestIds.mapNotNull(Fence::venueIdOf).toSet()
        transaction {
            s.pending = s.pending - ids
            if (s.venueId in ids) {
                when (s.phase) {
                    VisitPhase.CANDIDATE -> candidateFailed(triggering)
                    VisitPhase.ACTIVE_PRESENCE -> endPresence()
                    else -> Unit
                }
            }
            val noneContains = triggering != null && registeredVenues().none { circleContains(it, triggering) }
            if (s.pending.isEmpty() || noneContains) {
                s.pending = emptySet()
                cancel(PresenceJob.RECHECK)
            }
        }
    }

    // ---- State machine ----------------------------------------------------------------------

    private fun meetsPresenceRules(fix: RawFix, maxAccuracyM: Int): Boolean {
        val accuracy = fix.accuracyMeters ?: return false
        val speed = fix.speedMps
        return now() - fix.timeMillis <= PresenceLimits.MAX_FIX_AGE_MS &&
            accuracy <= maxAccuracyM &&
            (speed == null || speed <= PresenceLimits.MAX_PRESENCE_SPEED_MPS) &&
            !fix.isMock
    }

    private fun Txn.cachedVenues(): List<CachedVenue> =
        s.refreshCells.flatMap(store::venues).distinctBy { it.id }.filter { it.id !in s.removedVenues }

    private fun Txn.registeredVenues(): List<CachedVenue> {
        val registered = s.registered.mapNotNull(Fence::venueIdOf).toSet()
        return cachedVenues().filter { it.id in registered }
    }

    private fun circleContains(venue: CachedVenue, fix: RawFix): Boolean =
        distanceMeters(venue.center, GeoPoint(fix.latitude, fix.longitude)) <= venue.radiusMeters

    /**
     * Polygon check on the device. Only a venue with a registered geofence can be selected, plus
     * [active]: after a regional switch the active venue's geofence may be gone.
     */
    private fun Txn.evaluate(fix: RawFix, active: String? = null): VenueSelection {
        if (!meetsPresenceRules(fix, s.policy.maxAccuracyM)) return VenueSelection.Uncertain
        val position = GeoPoint(fix.latitude, fix.longitude)
        val accuracy = fix.accuracyMeters!!.toDouble()
        val nearby = cachedVenues().filter { distanceMeters(it.center, position) <= it.radiusMeters + accuracy }
        val selection = selectVenue(nearby.map { VenueCandidate(it.id, it.shape) }, position, accuracy)
        val registered = s.registered.mapNotNull(Fence::venueIdOf).toSet()
        val unknown = selection is VenueSelection.Inside && selection.venueId !in registered && selection.venueId != active
        return if (unknown) VenueSelection.Uncertain else selection
    }

    private fun Txn.startCandidate(venueId: String) {
        val venue = cachedVenues().firstOrNull { it.id == venueId } ?: return
        if (s.phase == VisitPhase.ACTIVE_PRESENCE) cancel(PresenceJob.HEARTBEAT)
        s.phase = VisitPhase.CANDIDATE
        s.venueId = venueId
        s.boundaryVersion = venue.version
        s.candidateSince = now()
        s.uncertainRetried = false
        s.pending = s.pending - venueId
        cancel(PresenceJob.RECHECK)
        schedule(PresenceJob.DWELL, s.policy.minDwellSeconds)
    }

    /** CANDIDATE back to OUTSIDE; other pending venues resume their sequence's remaining run times. */
    private fun Txn.candidateFailed(lastFix: RawFix?) {
        s.phase = VisitPhase.OUTSIDE
        s.venueId = null
        cancel(PresenceJob.DWELL)
        if (lastFix == null || registeredVenues().none { it.id in s.pending && circleContains(it, lastFix) }) return
        val times = recheckTimes(s.policy)
        val elapsed = (now() - s.sequenceStart) / 1000
        val next = times.indexOfFirst { it > elapsed }
        if (next < 0) return
        s.sequenceIndex = next
        schedule(PresenceJob.RECHECK, times[next] - elapsed)
    }

    private fun Txn.endPresence() {
        s.phase = VisitPhase.OUTSIDE_OR_UNCERTAIN
        s.venueId = null
        cancel(PresenceJob.HEARTBEAT)
    }

    suspend fun runDwell() {
        if (!guard()) return
        if (mutex.withLock { store.load() }.phase != VisitPhase.CANDIDATE) return
        val fix = fixes.current()
        transaction {
            val venueId = s.venueId
            if (s.phase != VisitPhase.CANDIDATE || venueId == null) return@transaction
            val elapsed = now() - s.candidateSince
            val dwell = s.policy.minDwellSeconds * 1000
            if (elapsed > PresenceLimits.CANDIDATE_TIMEOUT_MS) return@transaction candidateFailed(fix)
            if (elapsed < dwell) return@transaction schedule(PresenceJob.DWELL, (dwell - elapsed + 999) / 1000, JobPolicy.APPEND)
            when (val selection = fix?.let { evaluate(it) } ?: VenueSelection.Uncertain) {
                is VenueSelection.Inside ->
                    if (selection.venueId == venueId) confirm(fix!!) else candidateFailed(fix)
                VenueSelection.Outside -> candidateFailed(fix)
                VenueSelection.Uncertain -> if (s.uncertainRetried) {
                    candidateFailed(fix)
                } else {
                    s.uncertainRetried = true
                    schedule(PresenceJob.DWELL, PresenceLimits.UNCERTAIN_RETRY_S, JobPolicy.APPEND)
                }
            }
        }
    }

    private fun Txn.confirm(fix: RawFix) {
        s.phase = VisitPhase.CONFIRMED_INSIDE
        enqueue(PresenceEventTypeDto.CONFIRMED_PRESENCE, fix)
        s.phase = VisitPhase.ACTIVE_PRESENCE
        schedule(PresenceJob.HEARTBEAT, s.policy.heartbeatSeconds)
    }

    suspend fun runHeartbeat() {
        if (!guard()) return
        if (mutex.withLock { store.load() }.phase != VisitPhase.ACTIVE_PRESENCE) return
        val fix = fixes.current()
        transaction {
            val venueId = s.venueId
            if (s.phase != VisitPhase.ACTIVE_PRESENCE || venueId == null) return@transaction
            val venue = cachedVenues().firstOrNull { it.id == venueId } ?: return@transaction endPresence()
            s.boundaryVersion = venue.version
            val selection = fix?.let { evaluate(it, active = venueId) } ?: VenueSelection.Uncertain
            if (selection is VenueSelection.Inside && selection.venueId == venueId) {
                s.uncertainRetried = false
                enqueue(PresenceEventTypeDto.PRESENCE_HEARTBEAT, fix!!)
                schedule(PresenceJob.HEARTBEAT, s.policy.heartbeatSeconds, JobPolicy.APPEND)
            } else if (selection == VenueSelection.Uncertain && !s.uncertainRetried) {
                s.uncertainRetried = true
                schedule(PresenceJob.HEARTBEAT, PresenceLimits.UNCERTAIN_RETRY_S, JobPolicy.APPEND)
            } else {
                endPresence()
            }
        }
    }

    // ---- Bounded rechecks -------------------------------------------------------------------

    private fun recheckTimes(policy: Policy): List<Long> =
        listOf(maxOf(policy.minDwellSeconds, PresenceLimits.MIN_RECHECK_DELAY_S)) + PresenceLimits.LATER_RECHECKS_S

    private fun Txn.startRecheckSequence(venueIds: List<String>) {
        val now = now()
        val allowed = venueIds.filter { now - (s.sequenceAt[it] ?: 0) >= PresenceLimits.SEQUENCE_INTERVAL_MS }
        if (allowed.isEmpty()) return
        s.sequenceAt = s.sequenceAt.filterValues { now - it < PresenceLimits.SEQUENCE_INTERVAL_MS } + allowed.associateWith { now }
        s.pending = s.pending + allowed
        s.sequenceStart = now
        s.sequenceIndex = 0
        // While a candidate is being checked the sequence waits; it resumes if the candidate fails.
        if (s.phase != VisitPhase.CANDIDATE) schedule(PresenceJob.RECHECK, recheckTimes(s.policy).first())
    }

    suspend fun runRecheck() {
        if (!guard()) return
        val allowed = transaction {
            if (s.pending.isEmpty() || s.recheckFixes >= PresenceLimits.MAX_RECHECK_FIXES_PER_DAY) return@transaction false
            s.recheckFixes++
            true
        }
        if (!allowed) return
        val fix = fixes.current()
        transaction {
            if (s.pending.isEmpty() || s.phase == VisitPhase.CANDIDATE) return@transaction
            val selection = fix?.let { evaluate(it) }
            if (selection is VenueSelection.Inside &&
                !(s.phase == VisitPhase.ACTIVE_PRESENCE && s.venueId == selection.venueId)
            ) {
                startCandidate(selection.venueId)
                return@transaction
            }
            val times = recheckTimes(s.policy)
            val elapsed = (now() - s.sequenceStart) / 1000
            var next = s.sequenceIndex + 1
            while (next < times.size && times[next] <= elapsed) next++
            if (next >= times.size) {
                s.pending = emptySet()
            } else {
                s.sequenceIndex = next
                schedule(PresenceJob.RECHECK, times[next] - elapsed, JobPolicy.APPEND)
            }
        }
    }

    // ---- Regional monitoring ----------------------------------------------------------------

    /** Regional exit procedure (contract §10), also used on start, after boot and for deferred downloads. */
    suspend fun runRegion(job: PresenceJob) {
        if (!guard()) return
        val server = authorization.current()
        if (server?.authorized == false) return withdraw()
        server?.let { transaction { if (s.authorized) adopt(it.generation) } }
        val fix = fixes.current()?.takeIf {
            now() - it.timeMillis <= PresenceLimits.MAX_FIX_AGE_MS && !it.isMock &&
                (it.accuracyMeters ?: Float.MAX_VALUE) <= PresenceLimits.REGION_ACCURACY_M
        }
        // A job rescheduling its own unique name must append, not replace (cancel) itself.
        fun policyFor(next: PresenceJob) = if (next == job) JobPolicy.APPEND else JobPolicy.REPLACE
        if (fix == null) {
            transaction {
                s.coverageUnavailable = true
                val delay = PresenceLimits.NO_FIX_RETRY_S.getOrNull(s.noFixRetries) ?: return@transaction
                s.noFixRetries++
                schedule(PresenceJob.REGION_RECHECK, delay, policyFor(PresenceJob.REGION_RECHECK))
            }
            return
        }
        val position = GeoPoint(fix.latitude, fix.longitude)
        val fast = transaction {
            if (!s.authorized) return@transaction true
            s.noFixRetries = 0
            if ((fix.speedMps ?: 0f) > PresenceLimits.FAST_SPEED_MPS && s.fastRechecks < PresenceLimits.MAX_FAST_RECHECKS) {
                s.fastRechecks++
                removeFences(s.registered.filter { Fence.venueIdOf(it) != null })
                addRegion(position, PresenceLimits.REGION_RADIUS_M)
                schedule(PresenceJob.REGION_RECHECK, PresenceLimits.FAST_RECHECK_S, policyFor(PresenceJob.REGION_RECHECK))
                true
            } else {
                s.fastRechecks = 0
                s.refreshCells = GridCells.cellsWithin(
                    position,
                    PresenceLimits.REGION_RADIUS_M + PresenceLimits.CELL_MARGIN_M,
                    PresenceLimits.MAX_CELLS_PER_REFRESH,
                )
                register(position)
                false
            }
        }
        if (fast) return
        downloads.withLock { download(position, job) }
    }

    private suspend fun Txn.removeFences(ids: List<String>): Boolean {
        if (ids.isEmpty()) return true
        if (!geofencing.remove(ids)) return false
        s.registered = s.registered - ids.toSet()
        return true
    }

    private suspend fun Txn.addRegion(position: GeoPoint, radius: Double) {
        if (geofencing.addRegion(Fence(Fence.REGION_ID, position.lat, position.lon, radius.toFloat()))) {
            s.registered = s.registered + Fence.REGION_ID
        } else {
            s.coverageUnavailable = true
        }
    }

    /** Nearest venues by distance to the circle edge. Diffed, removals first, so the total stays bounded. */
    private suspend fun Txn.register(position: GeoPoint) {
        val usable = s.refreshCells.filter { isUsable(it) }
        val ranked = usable.flatMap(store::venues).distinctBy { it.id }.filter { it.id !in s.removedVenues }
            .map { venue ->
                val center = distanceMeters(position, venue.center)
                Triple(venue, maxOf(0.0, center - venue.radiusMeters), center)
            }
            .sortedWith(compareBy({ it.second }, { it.third }, { it.first.id }))
        val slots = minOf(PresenceLimits.VENUE_SLOTS, PresenceLimits.MAX_VENUE_GEOFENCES)
        val desired = ranked.take(slots).associate { (venue, _, _) -> Fence.venueRequestId(venue.id, venue.version) to venue }
        val radius = if (ranked.size > slots) {
            ranked[slots - 1].second.coerceIn(PresenceLimits.MIN_REGION_RADIUS_M, PresenceLimits.REGION_RADIUS_M)
        } else {
            PresenceLimits.REGION_RADIUS_M
        }
        val registeredVenueIds = s.registered.filter { Fence.venueIdOf(it) != null }
        if (!removeFences(registeredVenueIds.filter { it !in desired })) {
            s.coverageUnavailable = true
            return
        }
        val added = desired.filterKeys { it !in s.registered }
        if (added.isNotEmpty()) {
            val fences = added.map { (id, venue) -> Fence(id, venue.center.lat, venue.center.lon, venue.radiusMeters.toFloat()) }
            if (geofencing.addVenues(fences)) s.registered = s.registered + added.keys else s.coverageUnavailable = true
        }
        addRegion(position, radius)
        s.pending = s.pending.intersect(desired.values.map { it.id }.toSet())
        // An eligibility change removed the active venue from every cached cell.
        if (s.phase == VisitPhase.ACTIVE_PRESENCE && cachedVenues().none { it.id == s.venueId } &&
            s.refreshCells.all { isUsable(it) }
        ) {
            endPresence()
        }
    }

    private fun Txn.isUsable(cell: String): Boolean =
        s.cells[cell]?.let { now() - it.fetchedAt <= PresenceLimits.CELL_MAX_AGE_MS } ?: false

    private class Download(val cells: List<Pair<String, String?>>, val budget: Int)

    private suspend fun download(position: GeoPoint, job: PresenceJob) {
        val plan = transaction {
            val now = now()
            val needed = s.refreshCells.filter { cell ->
                val meta = s.cells[cell]
                meta == null || now - meta.fetchedAt > PresenceLimits.CELL_REVALIDATE_MS
            }
            if (needed.isEmpty()) {
                s.coverageUnavailable = false
                return@transaction null
            }
            val cooldownUntil = if (GridCells.cellId(position) !in s.cells) 0 else s.lastDownloadAt + PresenceLimits.DOWNLOAD_COOLDOWN_MS
            var allowedAt = maxOf(cooldownUntil, s.downloadNotBefore)
            val budget = PresenceLimits.MAX_CELL_REQUESTS_PER_DAY - s.cellRequests
            if (budget <= 0) allowedAt = maxOf(allowedAt, (s.day + 1) * 86_400_000L)
            if (allowedAt > now) {
                deferDownload(job, (allowedAt - now + 999) / 1000)
                s.coverageUnavailable = needed.any { !isUsable(it) }
                return@transaction null
            }
            s.lastDownloadAt = now
            Download(needed.map { it to s.cells[it]?.etag }, budget)
        } ?: return

        for ((cell, etag) in plan.cells.take(plan.budget)) {
            val stillWanted = transaction {
                if (s.authorized) s.cellRequests++
                s.authorized
            }
            if (!stillWanted) return
            val response = try {
                boundaries.getGeofenceCell(cell, etag)
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (_: Exception) {
                null
            }
            val body = response?.body()
            if (response != null && response.code() == 429) {
                transaction {
                    val seconds = retryAfterSeconds(response.headers(), clock.now()) ?: 3600
                    s.downloadNotBefore = now() + seconds * 1000
                    deferDownload(job, seconds)
                }
                break
            }
            if (response == null || (response.code() != 304 && (!response.isSuccessful || body == null))) {
                // One retry by the deferred job; a failure of that job ends the cycle.
                if (job != PresenceJob.CELLS) transaction { deferDownload(job, CELL_RETRY_DELAY_S) }
                break
            }
            val fromNetwork = response.raw().cacheResponse == null
            transaction {
                if (!s.authorized) return@transaction
                applyDateOffset(response.headers(), fromNetwork)
                if (response.code() == 304) {
                    s.cells[cell]?.let { s.cells = s.cells + (cell to it.copy(fetchedAt = now())) }
                } else {
                    storeCell(cell, body!!, response.headers()["ETag"])
                }
            }
        }
        transaction {
            if (!s.authorized) return@transaction
            evictCells()
            register(position)
            s.coverageUnavailable = s.refreshCells.any { !isUsable(it) }
        }
    }

    private fun Txn.deferDownload(job: PresenceJob, delaySeconds: Long) {
        schedule(PresenceJob.CELLS, delaySeconds, if (job == PresenceJob.CELLS) JobPolicy.APPEND else JobPolicy.KEEP)
    }

    private fun Txn.storeCell(cell: String, body: GeofenceCellResponseDto, etag: String?) {
        store.writeCell(cell, body)
        s.cells = s.cells + (cell to CellMeta(etag, now(), body.venues.size))
        s.removedVenues = s.removedVenues - body.venues.map { it.venueId }.toSet()
        val p = body.policy
        s.policy = Policy(
            minDwellSeconds = p.minDwellSeconds.toLong(),
            heartbeatSeconds = p.heartbeatIntervalSeconds.toLong(),
            freshSeconds = p.freshWindowSeconds.toLong(),
            graceSeconds = p.expiryGraceSeconds.toLong(),
            queueExpirySeconds = p.queueExpirySeconds.toLong(),
            bucketSeconds = p.observationBucketSeconds.coerceAtLeast(1).toLong(),
            maxAccuracyM = p.maxAccuracyM,
        )
    }

    /** Keeps at most [PresenceLimits.MAX_CACHED_VENUES], evicting the oldest cells outside the refresh set. */
    private fun Txn.evictCells() {
        var total = s.cells.values.sumOf { it.venues }
        val expired = now() - PresenceLimits.CELL_MAX_AGE_MS
        for ((cell, meta) in s.cells.entries.sortedBy { it.value.fetchedAt }) {
            if (cell in s.refreshCells) continue
            if (total <= PresenceLimits.MAX_CACHED_VENUES && meta.fetchedAt >= expired) continue
            store.deleteCell(cell)
            s.cells = s.cells - cell
            total -= meta.venues
        }
    }

    // ---- Clock ------------------------------------------------------------------------------

    /**
     * `server_time` from a presence response always wins. Until there is one, a `Date` header may
     * be used, but only from a network response without `Age` (finding 18).
     */
    private fun Txn.applyDateOffset(headers: Headers, fromNetwork: Boolean) {
        if (s.offsetFromServerTime || !fromNetwork || headers["Age"] != null) return
        val date = headers["Date"] ?: return
        val server = runCatching { ZonedDateTime.parse(date, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant() }.getOrNull()
            ?: return
        s.offsetMillis = server.toEpochMilli() - now()
    }

    private fun Txn.serverNow(): Long = now() + (s.offsetMillis ?: 0)

    // ---- Queue and upload -------------------------------------------------------------------

    private fun Txn.enqueue(type: PresenceEventTypeDto, fix: RawFix) {
        val venueId = s.venueId ?: return
        val version = s.boundaryVersion ?: return
        val bucket = s.policy.bucketSeconds
        val window = serverNow() / 1000 / bucket * bucket
        val band = if (fix.accuracyMeters!! <= PresenceLimits.HIGH_ACCURACY_M) PresenceAccuracyBandDto.HIGH else PresenceAccuracyBandDto.MEDIUM
        val event = QueuedEvent(eventIds(), venueId, version, type.wire, window, band.wire, s.consentGeneration)
        s.queue = (s.queue.filter { it.venueId != venueId } + event).takeLast(PresenceLimits.MAX_QUEUE)
        s.lastConfirmedAt = now()
        schedule(PresenceJob.UPLOAD, policy = JobPolicy.APPEND)
    }

    private fun Txn.dropExpired() {
        val now = serverNow() / 1000
        s.queue = s.queue.filter { now <= it.observationWindowSeconds + s.policy.bucketSeconds + s.policy.queueExpirySeconds }
    }

    private fun Txn.isCurrent(venueId: String): Boolean =
        s.venueId == venueId && (s.phase == VisitPhase.CANDIDATE || s.phase == VisitPhase.ACTIVE_PRESENCE)

    private fun Txn.leaveCurrent(venueId: String) {
        if (!isCurrent(venueId)) return
        if (s.phase == VisitPhase.CANDIDATE) candidateFailed(null) else endPresence()
    }

    /** Sends queued events. Returns true when some remain and the job should retry with backoff. */
    suspend fun runUpload(): Boolean {
        if (!guard()) return false
        while (true) {
            var wait = false
            val event = transaction {
                dropExpired()
                wait = now() < s.uploadNotBefore
                if (wait) null else s.queue.firstOrNull()
            }
            if (event == null) return wait && mutex.withLock { store.load() }.queue.isNotEmpty()
            val response = try {
                crowds.submitPresenceEvent(event.toDto())
            } catch (cancellation: CancellationException) {
                throw cancellation
            } catch (_: Exception) {
                return true
            }
            val code = response.code()
            if (code == 401) return true
            if (code == 403) {
                withdraw()
                return false
            }
            if (code == 429 || code >= 500) {
                transaction { retryAfterSeconds(response.headers(), clock.now())?.let { s.uploadNotBefore = now() + it * 1000 } }
                return true
            }
            transaction {
                if (!s.authorized) return@transaction
                s.queue = s.queue.filter { it.eventId != event.eventId }
                val body = response.body()
                if (response.isSuccessful && body != null) {
                    runCatching { OffsetDateTime.parse(body.serverTime).toInstant() }.getOrNull()?.let {
                        s.offsetMillis = it.toEpochMilli() - now()
                        s.offsetFromServerTime = true
                    }
                    adopt(body.consentGeneration)
                    if (body.status == PresenceResultStatusDto.SUPERSEDED) leaveCurrent(event.venueId)
                    return@transaction
                }
                when (val error = errorFrom(response)) {
                    RovaError.NotFound -> removeVenue(event.venueId)
                    is RovaError.Validation -> when (error.code) {
                        "boundary_version_mismatch" -> revalidate(store, event.venueId)
                        "venue_not_eligible" -> removeVenue(event.venueId)
                        "observation_time_invalid" -> {
                            s.offsetMillis = null
                            s.offsetFromServerTime = false
                            s.refreshCells.firstOrNull { it in s.cells }?.let { markStale(it) }
                            schedule(PresenceJob.CELLS, policy = JobPolicy.KEEP)
                        }
                        else -> s.rejectedEvents++
                    }
                    else -> s.rejectedEvents++
                }
            }
        }
    }

    private fun Txn.markStale(cell: String) {
        // Due for revalidation, but still usable until the server answers.
        val due = now() - PresenceLimits.CELL_REVALIDATE_MS - 1
        s.cells[cell]?.let { s.cells = s.cells + (cell to it.copy(fetchedAt = minOf(it.fetchedAt, due))) }
    }

    /** Refetches the venue's cell, within the download budget. */
    private fun Txn.revalidate(store: PresenceStore, venueId: String) {
        s.refreshCells.filter { cell -> store.venues(cell).any { it.id == venueId } }.forEach { markStale(it) }
        schedule(PresenceJob.CELLS, policy = JobPolicy.KEEP)
    }

    private suspend fun Txn.removeVenue(venueId: String) {
        leaveCurrent(venueId)
        s.removedVenues = s.removedVenues + venueId
        s.pending = s.pending - venueId
        removeFences(s.registered.filter { Fence.venueIdOf(it) == venueId })
    }

    private fun QueuedEvent.toDto() = PresenceEventInDto(
        venueId = venueId,
        eventId = eventId,
        boundaryVersion = boundaryVersion,
        eventType = PresenceEventTypeDto.entries.first { it.wire == eventType },
        observationWindow = Instant.ofEpochSecond(observationWindowSeconds).toString(),
        accuracyBand = PresenceAccuracyBandDto.entries.first { it.wire == accuracyBand },
        consentGeneration = consentGeneration,
    )

    private companion object {
        const val CELL_RETRY_DELAY_S = 30L
    }
}
