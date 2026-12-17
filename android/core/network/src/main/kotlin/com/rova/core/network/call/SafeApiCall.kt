package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.Freshness
import com.rova.core.network.RovaJson
import com.rova.core.network.dto.ErrorDto
import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.json.Json
import okhttp3.Headers
import retrofit2.HttpException
import retrofit2.Response
import java.io.IOException
import java.time.Duration
import java.time.Instant
import java.time.ZonedDateTime
import java.time.format.DateTimeFormatter

/**
 * Executes one Retrofit call and maps it to [DataResult]. Never throws for expected failures.
 *
 * | Outcome | Result |
 * |---|---|
 * | API not configured | `NotConfigured("api")`, no request made |
 * | `IOException` (no connectivity, timeout, reset) | `Offline` |
 * | 401 (after the single refresh attempt) | `SessionExpired` |
 * | 403 | `Forbidden(code, message)` |
 * | 404 | `NotFound` |
 * | 400, 409, 422 | `Validation(message, fieldErrors)` |
 * | 429 | `RateLimited(Retry-After seconds)` |
 * | 5xx and other statuses | `Server(status, code, message, requestId)` |
 * | Undecodable body or unmappable value | `Unknown(cause)` |
 *
 * [transform] runs inside the same guard, so a mapping failure becomes `Unknown` instead of a
 * crash. Freshness comes from the response DTO when it implements [FreshnessDto].
 */
suspend fun <D, T> safeApiCall(
    call: suspend () -> Response<D>,
    transform: (D) -> T,
): DataResult<T> = guarded {
    val response = call()
    if (!response.isSuccessful) return@guarded DataResult.Failure(errorFrom(response))
    val body = response.body()
        ?: return@guarded DataResult.Failure(
            RovaError.Unknown(ContractMappingException("Empty body for HTTP ${response.code()}")),
        )
    DataResult.Success(transform(body), (body as? FreshnessDto)?.toFreshness() ?: Freshness.Unknown)
}

/** [safeApiCall] that returns the decoded DTO unchanged. */
suspend fun <D> safeApiCall(call: suspend () -> Response<D>): DataResult<D> = safeApiCall(call) { it }

/** For operations that answer 204 No Content (or whose body the caller does not need). */
suspend fun safeApiCallNoContent(call: suspend () -> Response<*>): DataResult<Unit> = guarded {
    val response = call()
    if (response.isSuccessful) DataResult.Success(Unit) else DataResult.Failure(errorFrom(response))
}

private suspend fun <T> guarded(block: suspend () -> DataResult<T>): DataResult<T> = try {
    block()
} catch (cancellation: CancellationException) {
    throw cancellation
} catch (_: ApiNotConfiguredException) {
    DataResult.Failure(RovaError.NotConfigured(NOT_CONFIGURED_API))
} catch (_: IOException) {
    DataResult.Failure(RovaError.Offline)
} catch (http: HttpException) {
    DataResult.Failure(http.response()?.let { errorFrom(it) } ?: RovaError.Server(http.code(), null, null, null))
} catch (other: Exception) {
    DataResult.Failure(RovaError.Unknown(other))
}

/** Feature name reported by `RovaError.NotConfigured` when the API base URL is missing. */
const val NOT_CONFIGURED_API = "api"

/** Maps an unsuccessful response and its standard error body to [RovaError]. */
fun errorFrom(response: Response<*>, json: Json = RovaJson.instance, now: Instant = Instant.now()): RovaError {
    val error = parseError(response, json)
    val requestId = error?.requestId ?: response.headers()[RovaHeaders.REQUEST_ID]
    return when (val status = response.code()) {
        401 -> RovaError.SessionExpired
        403 -> RovaError.Forbidden(error?.code, error?.message)
        404 -> RovaError.NotFound
        400, 409, 422 -> RovaError.Validation(
            message = error?.message,
            fieldErrors = error?.fieldErrors.orEmpty()
                .groupBy({ it.field }, { it.message })
                .mapValues { (_, messages) -> messages.first() },
        )
        429 -> RovaError.RateLimited(retryAfterSeconds(response.headers(), now))
        else -> RovaError.Server(status, error?.code, error?.message, requestId)
    }
}

private fun parseError(response: Response<*>, json: Json): ErrorDto? {
    val text = try {
        response.errorBody()?.use { it.string() }
    } catch (_: IOException) {
        null
    }
    if (text.isNullOrBlank()) return null
    return runCatching { json.decodeFromString(ErrorDto.serializer(), text) }.getOrNull()
}

/** `Retry-After` as delta-seconds or an HTTP date; null when absent or invalid. */
fun retryAfterSeconds(headers: Headers, now: Instant = Instant.now()): Long? {
    val value = headers[RovaHeaders.RETRY_AFTER]?.trim() ?: return null
    value.toLongOrNull()?.let { return it.coerceAtLeast(0) }
    return runCatching {
        val date = ZonedDateTime.parse(value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant()
        Duration.between(now, date).seconds.coerceAtLeast(0)
    }.getOrNull()
}
