package com.rova.core.data.discovery

import com.rova.core.model.ExploreFeed
import com.rova.core.model.Freshness
import com.rova.core.network.mapper.AreaQuery
import java.time.Instant
import javax.inject.Inject
import javax.inject.Singleton

/**
 * In-memory explore feeds for device-location areas (P1-03), keyed by the 3-decimal rounded fix
 * ([AreaQuery.withPlace]). The persisted `explore/device` copy stays failure-only; this memo lets a
 * second screen reuse a feed while its server-given validity lasts. At most [MAX_ENTRIES] entries,
 * never persisted, cleared on sign-out and after a preference sync.
 *
 * A [generation] is captured before each request; [put] is ignored when [clear] ran in between, so a
 * response that started under one account is never stored after sign-out.
 */
@Singleton
internal class DeviceAreaMemo @Inject constructor() {
    data class Entry(
        val feed: ExploreFeed,
        val freshness: Freshness,
        /** The earlier of the envelope validity and the earliest usable embedded crowd `valid_until`. */
        val effectiveValidUntil: Instant,
        /** Device time when the feed was stored. */
        val storedAt: Instant,
    )

    private val lock = Any()
    private var generation = 0L
    private val entries = object : LinkedHashMap<AreaQuery, Entry>(8, 0.75f, true) {
        override fun removeEldestEntry(eldest: MutableMap.MutableEntry<AreaQuery, Entry>?): Boolean = size > MAX_ENTRIES
    }

    fun generation(): Long = synchronized(lock) { generation }

    /** Stores [entry] unless [clear] ran since [generation] was read. Returns whether it was stored. */
    fun put(query: AreaQuery, entry: Entry, generation: Long): Boolean = synchronized(lock) {
        if (generation != this.generation) return false
        entries[query] = entry
        true
    }

    /** The entry for [query] while [now] is before its effective validity, otherwise null. */
    fun get(query: AreaQuery, now: Instant): Entry? = synchronized(lock) {
        entries[query]?.takeIf { now.isBefore(it.effectiveValidUntil) }
    }

    fun clear() = synchronized(lock) {
        generation++
        entries.clear()
    }

    private companion object {
        const val MAX_ENTRIES = 4
    }
}
