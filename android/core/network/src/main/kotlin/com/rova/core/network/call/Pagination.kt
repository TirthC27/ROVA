package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.model.Freshness
import com.rova.core.model.Page

/**
 * DTOs of cursor-paginated responses (`items` plus nullable `next_cursor`). Cursors are opaque:
 * pass `next_cursor` back as `cursor` unchanged and never parse it.
 */
interface CursorPageDto<T> {
    val items: List<T>
    val nextCursor: String?
}

/**
 * Maps a page DTO to the domain [Page]. Items that [transform] maps to null (for example an
 * unknown enum value the app cannot show) are dropped instead of failing the page. A blank
 * `next_cursor` is treated as the end of the list.
 */
inline fun <D, T : Any> CursorPageDto<D>.toPage(transform: (D) -> T?): Page<T> =
    Page(items = items.mapNotNull(transform), nextCursor = nextCursor?.takeIf { it.isNotBlank() })

/** `limit` bounds per operation, from the contract parameter schemas. */
object PageLimits {
    /** /explore, /destinations, /search, /local-awareness, hidden gems, /maps/regions. */
    const val DISCOVERY_MAX = 50

    /** /footprints, /footprints/community, /notifications, /creators/referrals, /creators/rewards. */
    const val ACCOUNT_MAX = 100

    /** /quiet-nearby. */
    const val QUIET_NEARBY_MAX = 30

    /** Clamps a requested page size into `1..max`; null keeps the server default. */
    fun clamp(requested: Int?, max: Int): Int? = requested?.coerceIn(1, max)
}

/**
 * Follows `next_cursor` until the last page, at most [maxPages] pages. Stops on the first
 * failure and returns it. A cursor that repeats is treated as the end of the list, so a server
 * bug cannot cause an endless loop. Freshness is taken from the first page.
 */
suspend fun <T> collectAllPages(
    maxPages: Int = 20,
    fetch: suspend (cursor: String?) -> DataResult<Page<T>>,
): DataResult<List<T>> {
    require(maxPages >= 1) { "maxPages must be at least 1" }
    val items = mutableListOf<T>()
    val seen = mutableSetOf<String>()
    var cursor: String? = null
    var freshness: Freshness = Freshness.Unknown
    for (pageIndex in 0 until maxPages) {
        when (val result = fetch(cursor)) {
            is DataResult.Failure -> return result
            is DataResult.Success -> {
                if (pageIndex == 0) freshness = result.freshness
                items += result.data.items
                val next = result.data.nextCursor ?: return DataResult.Success(items, freshness)
                if (!seen.add(next)) return DataResult.Success(items, freshness)
                cursor = next
            }
        }
    }
    return DataResult.Success(items, freshness)
}
