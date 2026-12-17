package com.rova.core.network.http

import okhttp3.Interceptor
import okhttp3.Response
import java.util.concurrent.atomic.AtomicReference
import javax.inject.Inject
import javax.inject.Singleton

/**
 * Remembers the most recent server `X-Request-Id`, so support and diagnostics screens can show
 * it without logging request contents. Error results carry their own request ID
 * (`RovaError.Server.requestId`).
 */
@Singleton
class RequestIdTracker @Inject constructor() {
    private val last = AtomicReference<String?>(null)

    val lastRequestId: String? get() = last.get()

    internal fun record(requestId: String?) {
        if (!requestId.isNullOrBlank()) last.set(requestId)
    }
}

/** Captures `X-Request-Id` from every response into [RequestIdTracker]. */
class RequestIdInterceptor(private val tracker: RequestIdTracker) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val response = chain.proceed(chain.request())
        tracker.record(response.header(RovaHeaders.REQUEST_ID))
        return response
    }
}
