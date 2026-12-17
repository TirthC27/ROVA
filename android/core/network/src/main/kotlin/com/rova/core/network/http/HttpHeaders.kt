package com.rova.core.network.http

/** Header names used by the ROVA API contract (docs/backend/API_ROUTES.md, Conventions). */
object RovaHeaders {
    const val AUTHORIZATION = "Authorization"

    /** 8-128 ASCII characters; sent on the operations the contract declares it for. */
    const val IDEMPOTENCY_KEY = "Idempotency-Key"

    /** `true` when the server replayed a stored response for a repeated Idempotency-Key. */
    const val IDEMPOTENT_REPLAYED = "Idempotent-Replayed"

    /** 8-64 characters. Sent by the client and echoed by the server (header and error body). */
    const val REQUEST_ID = "X-Request-ID"
    const val RETRY_AFTER = "Retry-After"
    const val USER_AGENT = "User-Agent"
    const val ACCEPT = "Accept"
    const val RANGE = "Range"

    fun bearer(token: String): String = "Bearer $token"
}
