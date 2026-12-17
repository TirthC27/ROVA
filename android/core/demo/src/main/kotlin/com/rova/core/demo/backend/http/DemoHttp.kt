package com.rova.core.demo.backend.http

import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.backend.wire.ErrorResponse
import com.rova.core.demo.backend.wire.FieldError
import kotlinx.serialization.KSerializer
import kotlinx.serialization.json.JsonElement
import okhttp3.HttpUrl
import java.io.InputStream

/** A request to the in-app demo backend, decoupled from OkHttp so handlers stay testable. */
class DemoRequest(
    val method: String,
    val url: HttpUrl,
    private val headers: Map<String, List<String>>,
    val body: ByteArray?,
) {
    /** Decoded path segments, e.g. ["api", "v1", "destinations", "<id>"]. */
    val segments: List<String> = url.pathSegments.filter { it.isNotEmpty() }
    val path: String = "/" + segments.joinToString("/")

    fun header(name: String): String? = headers.entries.firstOrNull { it.key.equals(name, ignoreCase = true) }?.value?.firstOrNull()

    fun query(name: String): String? = url.queryParameter(name)

    fun queryAll(name: String): List<String> = url.queryParameterValues(name).filterNotNull()

    fun hasQuery(name: String): Boolean = url.queryParameterNames.contains(name)
}

/** A response body: in-memory bytes or a stream of known length (asset and map file downloads). */
sealed interface DemoBody {
    val contentType: String
    val length: Long

    class Bytes(val bytes: ByteArray, override val contentType: String) : DemoBody {
        override val length: Long get() = bytes.size.toLong()
    }

    class Stream(override val contentType: String, override val length: Long, val open: () -> InputStream) : DemoBody
}

class DemoResponse(
    val status: Int,
    val body: DemoBody?,
    val headers: List<Pair<String, String>> = emptyList(),
) {
    fun withHeader(name: String, value: String): DemoResponse = DemoResponse(status, body, headers + (name to value))

    companion object {
        const val JSON = "application/json"

        fun <T> json(status: Int, serializer: KSerializer<T>, value: T, headers: List<Pair<String, String>> = emptyList()): DemoResponse =
            DemoResponse(status, DemoBody.Bytes(DemoJson.encodeToString(serializer, value).toByteArray(Charsets.UTF_8), JSON), headers)

        fun jsonElement(status: Int, element: JsonElement, headers: List<Pair<String, String>> = emptyList()): DemoResponse =
            DemoResponse(status, DemoBody.Bytes(DemoJson.encodeToString(JsonElement.serializer(), element).toByteArray(Charsets.UTF_8), JSON), headers)

        fun rawJson(status: Int, json: String, headers: List<Pair<String, String>> = emptyList()): DemoResponse =
            DemoResponse(status, DemoBody.Bytes(json.toByteArray(Charsets.UTF_8), JSON), headers)

        fun noContent(): DemoResponse = DemoResponse(204, null)
    }
}

/** Contract error (`{code, message, request_id, field_errors}`), thrown by handlers. */
class ApiException(
    val status: Int,
    val code: String,
    override val message: String,
    val fieldErrors: List<FieldError>? = null,
    val headers: List<Pair<String, String>> = emptyList(),
) : RuntimeException(message) {
    fun toResponse(requestId: String): DemoResponse =
        DemoResponse.json(status, ErrorResponse.serializer(), ErrorResponse(code, message, requestId, fieldErrors), headers)

    companion object {
        fun notFound(what: String = "resource") = ApiException(404, "not_found", "The requested $what was not found.")
        fun unauthorized(code: String = "unauthorized", message: String = "Authentication required.") =
            ApiException(401, code, message, headers = listOf("WWW-Authenticate" to "Bearer"))
        fun forbidden(code: String, message: String) = ApiException(403, code, message)
        fun plusRequired() = ApiException(403, "plus_required", "This feature requires an active ROVA Plus entitlement.")
        fun conflict(code: String, message: String) = ApiException(409, code, message)
        fun unprocessable(code: String, message: String, fields: List<FieldError>? = null) = ApiException(422, code, message, fields)
        fun validation(fields: List<FieldError>, message: String = "Request validation failed.") =
            ApiException(422, "validation_failed", message, fields)
        fun badRequest(code: String, message: String) = ApiException(400, code, message)
        fun consentRequired(message: String) = forbidden("consent_required", message)
    }
}
