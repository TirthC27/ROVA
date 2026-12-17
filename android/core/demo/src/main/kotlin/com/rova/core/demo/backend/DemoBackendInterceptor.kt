package com.rova.core.demo.backend

import com.rova.core.common.config.DemoEnvironment
import com.rova.core.demo.backend.http.DemoBody
import com.rova.core.demo.backend.http.DemoRequest
import okhttp3.Headers
import okhttp3.HttpUrl.Companion.toHttpUrl
import okhttp3.Interceptor
import okhttp3.MediaType
import okhttp3.MediaType.Companion.toMediaTypeOrNull
import okhttp3.Protocol
import okhttp3.Response
import okhttp3.ResponseBody
import okhttp3.ResponseBody.Companion.toResponseBody
import okio.Buffer
import okio.BufferedSource
import okio.buffer
import okio.source
import javax.inject.Inject
import javax.inject.Provider
import javax.inject.Singleton

/**
 * Latency simulation for the demo backend: a deterministic 80-250 ms per API operation
 * (derived from method + path), so loading states are visible. Static demo assets and map file
 * downloads are served without added latency. Tests disable it.
 */
data class DemoBackendConfig(
    val latencyEnabled: Boolean = true,
    val minLatencyMs: Long = 80,
    val maxLatencyMs: Long = 250,
) {
    fun latencyFor(method: String, path: String): Long {
        if (!latencyEnabled || !path.startsWith("/api/v1/") || path.startsWith("/api/v1/maps/files/")) return 0
        val span = (maxLatencyMs - minLatencyMs + 1).coerceAtLeast(1)
        return minLatencyMs + Math.floorMod("$method $path".hashCode().toLong(), span)
    }
}

/**
 * OkHttp application interceptor that answers every request to the reserved demo host
 * `demo.rova.invalid` (from [DemoEnvironment.BASE_URL]) in-process, without touching the
 * network (ADR-A013, ADR-A401). Requests to any other host pass through unchanged, so a
 * configured dev map server (`rova.demo.mapServerUrl`) is reached over the real network.
 */
@Singleton
class DemoBackendInterceptor @Inject constructor(
    private val backend: Provider<DemoBackend>,
    private val config: DemoBackendConfig,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (request.url.host != HOST) return chain.proceed(request)
        val bytes = request.body?.let { body ->
            Buffer().also { body.writeTo(it) }.readByteArray()
        }
        val demoRequest = DemoRequest(request.method, request.url, request.headers.toMultimap(), bytes)
        val delay = config.latencyFor(request.method, demoRequest.path)
        if (delay > 0) Thread.sleep(delay)
        val res = backend.get().handle(demoRequest)
        val headers = Headers.Builder().apply {
            res.headers.forEach { (k, v) -> add(k, v) }
            res.body?.let {
                set("Content-Type", it.contentType)
                set("Content-Length", it.length.toString())
            }
        }.build()
        val body: ResponseBody = when (val b = res.body) {
            null -> ByteArray(0).toResponseBody(null)
            is DemoBody.Bytes -> b.bytes.toResponseBody(b.contentType.toMediaTypeOrNull())
            is DemoBody.Stream -> StreamBody(b)
        }
        return Response.Builder()
            .request(request)
            .protocol(Protocol.HTTP_1_1)
            .code(res.status)
            .message(reason(res.status))
            .headers(headers)
            .body(body)
            .build()
    }

    private class StreamBody(private val body: DemoBody.Stream) : ResponseBody() {
        private val source: BufferedSource by lazy { body.open().source().buffer() }
        override fun contentType(): MediaType? = body.contentType.toMediaTypeOrNull()
        override fun contentLength(): Long = body.length
        override fun source(): BufferedSource = source
    }

    companion object {
        val HOST: String = DemoEnvironment.BASE_URL.toHttpUrl().host

        fun reason(code: Int): String = when (code) {
            200 -> "OK"
            201 -> "Created"
            204 -> "No Content"
            206 -> "Partial Content"
            400 -> "Bad Request"
            401 -> "Unauthorized"
            403 -> "Forbidden"
            404 -> "Not Found"
            405 -> "Method Not Allowed"
            409 -> "Conflict"
            416 -> "Range Not Satisfiable"
            422 -> "Unprocessable Entity"
            429 -> "Too Many Requests"
            500 -> "Internal Server Error"
            503 -> "Service Unavailable"
            else -> "HTTP $code"
        }
    }
}
