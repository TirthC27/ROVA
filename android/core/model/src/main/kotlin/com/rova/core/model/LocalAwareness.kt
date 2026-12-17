package com.rova.core.model

import java.time.Instant

/** Server-defined category. The client never invents a taxonomy. */
data class InsightCategory(val id: String, val label: String)

data class InsightSource(val name: String, val url: String?)

/** A source-backed, geographically relevant Local Awareness item. Not "Local Experiences". */
data class LocalAwarenessInsight(
    val id: EntityId,
    val regionId: EntityId,
    val regionName: String?,
    val category: InsightCategory,
    val title: String,
    val summary: String?,
    val body: String?,
    val photo: Photo?,
    val source: InsightSource?,
    val publishedAt: Instant?,
    val asOf: Instant?,
    /** Critical safety information is always available to free users. */
    val isCriticalSafety: Boolean,
)

/**
 * Server-enforced quota for free users (pending Kiro Cloud confirmation, see
 * docs/android/research/LOCAL_AWARENESS_REQUIREMENTS.md). The client only displays it.
 */
data class InsightQuota(val limit: Int, val remaining: Int, val resetsAt: Instant?)

data class LocalAwarenessFeed(
    val regionId: EntityId?,
    val regionName: String?,
    val categories: List<InsightCategory>,
    val items: List<LocalAwarenessInsight>,
    /** Null when the user has unlimited access (Plus) or the server does not report a quota. */
    val quota: InsightQuota?,
    /** Server says whether this user may manually refresh the feed. */
    val canRefresh: Boolean,
    val nextCursor: String?,
    /** False when no authorized content sources are configured for the region. */
    val sourcesAvailable: Boolean,
)
