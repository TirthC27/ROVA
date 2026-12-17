package com.rova.core.network.http

/** Header names used by the ROVA API contract. */
object RovaHeaders {
    const val AUTHORIZATION = "Authorization"
    const val IDEMPOTENCY_KEY = "Idempotency-Key"
    const val REQUEST_ID = "X-Request-Id"
    const val RETRY_AFTER = "Retry-After"
    const val USER_AGENT = "User-Agent"
    const val ACCEPT = "Accept"

    fun bearer(token: String): String = "Bearer $token"
}
