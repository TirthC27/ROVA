package com.rova.core.network.http

import okhttp3.Interceptor
import okhttp3.Response
import java.util.UUID
import java.util.concurrent.atomic.AtomicReference
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Remembers the most recent request ID, so support and diagnostics screens can show it without
 * logging request contents. Error results also carry their own request ID
 * (`RovaError.Server/Validation/Forbidden.requestId`, from the error body's `request_id`).
 */
@Singleton
class RequestIdTracker @Inject constructor() {
    private val last = AtomicReference<String?>(null)

    val lastRequestId: String? get() = last.get()

    internal fun record(requestId: String?) {
        if (!requestId.isNullOrBlank()) last.set(requestId)
    }
}

/**
 * Request IDs as the API conventions specify: the client sends `X-Request-ID` (a UUID, within
 * the 8-64 character limit) unless the request already has one, and the server echoes it in the
 * response header and the error body. The echoed value (or the sent one) is recorded in
 * [RequestIdTracker]. Application interceptor: retries of one call share its request ID.
 */
class RequestIdInterceptor(
    private val tracker: RequestIdTracker,
    private val newId: () -> String = { UUID.randomUUID().toString() },
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val request = if (original.header(RovaHeaders.REQUEST_ID).isNullOrBlank()) {
            original.newBuilder().header(RovaHeaders.REQUEST_ID, newId()).build()
        } else {
            original
        }
        val response = chain.proceed(request)
        tracker.record(response.header(RovaHeaders.REQUEST_ID) ?: request.header(RovaHeaders.REQUEST_ID))
        return response
    }
}
