package com.rova.core.network.http

import okhttp3.HttpUrl
import okhttp3.Interceptor
import okhttp3.Response
import java.io.IOException
import java.util.concurrent.TimeUnit

/**
 * Debug-only HTTP logger that cannot leak secrets or personal data.
 *
 * It logs the method, host, path, status, duration and a short allowlist of headers. It never logs:
 * - request or response bodies (tokens, emails, coordinates and purchase tokens live there),
 * - `Authorization`, cookies or any header outside [LOGGED_HEADERS],
 * - query values outside [LOGGED_QUERY_KEYS]: `lat`, `lon`, `bbox`, search text `q`, `cursor`,
 *   signed URL parameters and every other value print as `<redacted>`,
 * - signed download tokens in paths (`/api/v1/maps/files/{token}`).
 *
 * `RovaHttpClients.base` installs it as a network interceptor in DEBUG builds only.
 */
class RedactingHttpLogger(private val sink: (String) -> Unit) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        val started = System.nanoTime()
        val line = StringBuilder("--> ").append(request.method).append(' ').append(redact(request.url))
        appendHeaders(line, request.headers.names()) { request.header(it) }
        request.body?.let { body -> line.append(" body=").append(body.contentLengthOrUnknown()).append(" bytes") }
        sink(line.toString())
        val response = try {
            chain.proceed(request)
        } catch (e: IOException) {
            sink("<-- FAILED ${request.method} ${redact(request.url)} ${e.javaClass.simpleName}")
            throw e
        }
        val tookMs = TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - started)
        val out = StringBuilder("<-- ").append(response.code).append(' ')
            .append(request.method).append(' ').append(redact(request.url))
            .append(" (").append(tookMs).append(" ms)")
        appendHeaders(out, response.headers.names()) { response.header(it) }
        sink(out.toString())
        return response
    }

    private inline fun appendHeaders(target: StringBuilder, names: Set<String>, value: (String) -> String?) {
        names.filter { name -> LOGGED_HEADERS.any { it.equals(name, ignoreCase = true) } }
            .sorted()
            .forEach { name -> target.append(' ').append(name).append('=').append(value(name)) }
    }

    private fun okhttp3.RequestBody.contentLengthOrUnknown(): String =
        runCatching { contentLength() }.getOrDefault(-1L).let { if (it < 0) "?" else it.toString() }

    companion object {
        /** Headers that never contain secrets or personal data. */
        val LOGGED_HEADERS = setOf(
            "Content-Type", "Content-Length", "Content-Range", RovaHeaders.RETRY_AFTER, RovaHeaders.REQUEST_ID,
            RovaHeaders.IDEMPOTENCY_KEY, RovaHeaders.IDEMPOTENT_REPLAYED,
        )

        /** Query parameters whose values are not personal data. Everything else is redacted. */
        val LOGGED_QUERY_KEYS = setOf("limit", "market", "day", "type", "sort", "unread_only", "category", "radius_m")

        private const val SIGNED_FILE_PATH = "/api/v1/maps/files/"
        const val REDACTED = "<redacted>"

        /** Host, path and query, with secrets and non-allowlisted query values replaced by [REDACTED]. */
        fun redact(url: HttpUrl): String {
            val path = url.encodedPath.let { path ->
                if (path.startsWith(SIGNED_FILE_PATH)) SIGNED_FILE_PATH + REDACTED else path
            }
            val query = (0 until url.querySize).joinToString("&") { index ->
                val name = url.queryParameterName(index)
                val value = url.queryParameterValue(index)
                val shown = if (name in LOGGED_QUERY_KEYS && value != null) value else REDACTED
                "$name=$shown"
            }
            val hostAndPath = url.host + path
            return if (query.isEmpty()) hostAndPath else "$hostAndPath?$query"
        }
    }
}
