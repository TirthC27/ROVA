package com.rova.core.common.result

import com.rova.core.model.Freshness

/**
 * Result of a repository operation. Repositories never throw for expected failures.
 * [Success.freshness] carries server as-of/validity metadata so the UI can show stale states.
 */
sealed interface DataResult<out T> {
    data class Success<T>(val data: T, val freshness: Freshness = Freshness.Unknown) : DataResult<T>
    data class Failure(val error: RovaError) : DataResult<Nothing>
}

inline fun <T, R> DataResult<T>.map(transform: (T) -> R): DataResult<R> = when (this) {
    is DataResult.Success -> DataResult.Success(transform(data), freshness)
    is DataResult.Failure -> this
}

fun <T> DataResult<T>.getOrNull(): T? = (this as? DataResult.Success)?.data

/** Typed failure reasons mapped from the contract's standard error model. */
sealed interface RovaError {
    /** Device has no connectivity, or the request could not reach the server. */
    data object Offline : RovaError

    /** Access token invalid and refresh failed, or the session was revoked server-side. */
    data object SessionExpired : RovaError

    /** Authenticated, but the server denied access (for example, a Plus entitlement is required). */
    data class Forbidden(val code: String?, val message: String?, val requestId: String? = null) : RovaError

    data object NotFound : RovaError

    /**
     * The request was rejected: 400, 409 (state conflict) or 422. [code] is the contract error code
     * (for example `location_not_verified`, `trip_pass_duration_invalid`, `application_exists`).
     */
    data class Validation(
        val message: String?,
        val fieldErrors: Map<String, String> = emptyMap(),
        val code: String? = null,
        val requestId: String? = null,
        val httpStatus: Int? = null,
    ) : RovaError

    /** Rate limited. [retryAfterSeconds] comes from the Retry-After header when present. */
    data class RateLimited(val retryAfterSeconds: Long?) : RovaError

    data class Server(val httpStatus: Int, val code: String?, val message: String?, val requestId: String?) : RovaError

    /** A required external integration (API URL, OAuth client, provider) is not configured. */
    data class NotConfigured(val what: String) : RovaError

    data class Unknown(val cause: Throwable?) : RovaError
}
