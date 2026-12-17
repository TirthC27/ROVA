package com.rova.core.network.http

import okhttp3.Interceptor
import okhttp3.Response
import java.util.UUID

/**
 * Ensures every mutation (POST, PUT, PATCH, DELETE) carries an `Idempotency-Key`.
 *
 * Install it as an application interceptor. It runs once per logical call, before OkHttp's
 * own retries (connection failure recovery and the 401 [okhttp3.Authenticator] retry), so
 * those retries reuse the same key. Callers that retry a mutation later (for example from a
 * pending-mutation queue) pass the original key through the service method's
 * `Idempotency-Key` parameter; an explicit key is never replaced.
 */
class IdempotencyKeyInterceptor(
    private val newKey: () -> String = { UUID.randomUUID().toString() },
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (request.method !in MUTATING_METHODS || request.header(RovaHeaders.IDEMPOTENCY_KEY) != null) {
            return chain.proceed(request)
        }
        return chain.proceed(request.newBuilder().header(RovaHeaders.IDEMPOTENCY_KEY, newKey()).build())
    }

    companion object {
        val MUTATING_METHODS = setOf("POST", "PUT", "PATCH", "DELETE")

        /** A new key for one logical mutation. Store it with a queued mutation to reuse it on retry. */
        fun newKey(): String = UUID.randomUUID().toString()
    }
}
