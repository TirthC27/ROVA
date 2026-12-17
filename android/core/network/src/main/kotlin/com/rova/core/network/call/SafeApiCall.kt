package com.rova.core.network.call

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.Freshness
import com.rova.core.network.RovaJson
import com.rova.core.network.dto.ErrorResponseDto
import com.rova.core.network.dto.HttpValidationErrorDto
import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.CancellationException
import kotlinx.serialization.json.Json
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonObject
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
 * | API base URL not configured | `NotConfigured("api")`, no request is made |
 * | `IOException` (no connectivity, timeout, reset) | `Offline` |
 * | 400, 409, 422 | `Validation(message, fieldErrors, code, requestId, httpStatus)` |
 * | 401 `invalid_id_token` / `id_token_expired` / `id_token_replayed` (sign-in) | `Forbidden(code, message, requestId)` |
 * | other 401 (after the single refresh attempt) | `SessionExpired` |
 * | 403 | `Forbidden(code, message, requestId)` (`plus_required`, `consent_required`, ...) |
 * | 404 | `NotFound` |
 * | 429 | `RateLimited(Retry-After seconds)` |
 * | 503 `<dependency>_not_configured` | `NotConfigured("<dependency>")`, e.g. `google_sign_in`, `billing` |
 * | 503 `creator_terms_not_published` | `NotConfigured("creator_terms")` |
 * | 5xx and any other status | `Server(status, code, message, requestId)` |
 * | Undecodable body or unmappable value | `Unknown(cause)` |
 *
 * [transform] runs inside the same guard, so a mapping failure becomes `Unknown` instead of a
 * crash. Freshness comes from the response DTO when it implements [FreshnessCarrier].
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
    DataResult.Success(transform(body), (body as? FreshnessCarrier)?.freshness?.toDomain() ?: Freshness.Unknown)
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

/** Contract error codes the client treats specially. */
object ApiErrorCodes {
    const val VALIDATION_FAILED = "validation_failed"
    const val LOCATION_REQUIRED = "location_required"
    const val TOKEN_EXPIRED = "token_expired"
    const val SESSION_REVOKED = "session_revoked"
    const val PLUS_REQUIRED = "plus_required"
    const val CONSENT_REQUIRED = "consent_required"
    const val CREATOR_TERMS_NOT_PUBLISHED = "creator_terms_not_published"
    const val NOT_CONFIGURED_SUFFIX = "_not_configured"

    /** Google ID token rejected at sign-in: not a session problem. */
    val SIGN_IN_TOKEN_CODES = setOf("invalid_id_token", "id_token_expired", "id_token_replayed")
}

/** The error body as the client understands it: the envelope, or FastAPI's `detail` list. */
private data class ParsedError(
    val code: String?,
    val message: String?,
    val requestId: String?,
    val fieldErrors: Map<String, String>,
)

/** Maps an unsuccessful response and its standard error body to [RovaError]. */
fun errorFrom(response: Response<*>, json: Json = RovaJson.instance, now: Instant = Instant.now()): RovaError {
    val error = parseError(response, json)
    val requestId = error?.requestId ?: response.headers()[RovaHeaders.REQUEST_ID]
    val code = error?.code
    val message = error?.message
    return when (val status = response.code()) {
        400, 409, 422 -> RovaError.Validation(
            message = message,
            fieldErrors = error?.fieldErrors.orEmpty(),
            code = code,
            requestId = requestId,
            httpStatus = status,
        )
        401 -> if (code in ApiErrorCodes.SIGN_IN_TOKEN_CODES) {
            RovaError.Forbidden(code, message, requestId)
        } else {
            RovaError.SessionExpired
        }
        403 -> RovaError.Forbidden(code, message, requestId)
        404 -> RovaError.NotFound
        429 -> RovaError.RateLimited(retryAfterSeconds(response.headers(), now))
        503 -> notConfiguredDependency(code)?.let(RovaError::NotConfigured)
            ?: RovaError.Server(status, code, message, requestId)
        else -> RovaError.Server(status, code, message, requestId)
    }
}

/** `google_sign_in_not_configured` -> `google_sign_in`; `creator_terms_not_published` -> `creator_terms`. */
fun notConfiguredDependency(code: String?): String? = when {
    code == null -> null
    code == ApiErrorCodes.CREATOR_TERMS_NOT_PUBLISHED -> "creator_terms"
    code.endsWith(ApiErrorCodes.NOT_CONFIGURED_SUFFIX) && code.length > ApiErrorCodes.NOT_CONFIGURED_SUFFIX.length ->
        code.removeSuffix(ApiErrorCodes.NOT_CONFIGURED_SUFFIX)
    else -> null
}

private fun parseError(response: Response<*>, json: Json): ParsedError? {
    val text = try {
        response.errorBody()?.use { it.string() }
    } catch (_: IOException) {
        null
    }
    if (text.isNullOrBlank()) return null
    runCatching { json.decodeFromString(ErrorResponseDto.serializer(), text) }.getOrNull()?.let { envelope ->
        return ParsedError(
            code = envelope.code,
            message = envelope.message,
            requestId = envelope.requestId.takeIf { it.isNotBlank() },
            fieldErrors = envelope.fieldErrors.orEmpty()
                .groupBy({ it.field }, { it.message })
                .mapValues { (_, messages) -> messages.first() },
        )
    }
    val isFastApiValidation = runCatching { json.parseToJsonElement(text).jsonObject.containsKey("detail") }
        .getOrDefault(false)
    if (!isFastApiValidation) return null
    val validation = runCatching { json.decodeFromString(HttpValidationErrorDto.serializer(), text) }.getOrNull()
        ?: return null
    return ParsedError(
        code = ApiErrorCodes.VALIDATION_FAILED,
        message = validation.detail.firstOrNull()?.msg,
        requestId = null,
        fieldErrors = validation.detail
            .groupBy(
                { detail ->
                    val parts = detail.loc.mapNotNull { it.contentOrNull }
                    (if (parts.firstOrNull() in LOCATION_PREFIXES) parts.drop(1) else parts).joinToString(".")
                },
                { it.msg },
            )
            .mapValues { (_, messages) -> messages.first() },
    )
}

/** FastAPI `loc` prefixes that name the request part rather than the field. */
private val LOCATION_PREFIXES = setOf("body", "query", "path", "header")

/** `Retry-After` as delta-seconds or an HTTP date; null when absent or invalid. */
fun retryAfterSeconds(headers: Headers, now: Instant = Instant.now()): Long? {
    val value = headers[RovaHeaders.RETRY_AFTER]?.trim() ?: return null
    value.toLongOrNull()?.let { return it.coerceAtLeast(0) }
    return runCatching {
        val date = ZonedDateTime.parse(value, DateTimeFormatter.RFC_1123_DATE_TIME).toInstant()
        Duration.between(now, date).seconds.coerceAtLeast(0)
    }.getOrNull()
}
