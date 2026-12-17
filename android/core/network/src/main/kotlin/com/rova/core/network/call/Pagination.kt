package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.model.Freshness
import com.rova.core.model.Page

/** DTOs of cursor-paginated responses (`items` plus nullable `next_cursor`). */
interface CursorPageDto<T> {
    val items: List<T>
    val nextCursor: String?
}

/**
 * Maps a page DTO to the domain [Page]. Items that [transform] maps to null (for example an
 * unknown enum value the app cannot show) are dropped instead of failing the page.
 */
inline fun <D, T : Any> CursorPageDto<D>.toPage(transform: (D) -> T?): Page<T> =
    Page(items = items.mapNotNull(transform), nextCursor = nextCursor?.takeIf { it.isNotBlank() })

/** Query values for the contract's `cursor` and `limit` parameters. */
object PageRequest {
    const val DEFAULT_LIMIT = 20
    const val MAX_LIMIT = 50

    fun limit(requested: Int?): Int? = requested?.coerceIn(1, MAX_LIMIT)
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
