package com.rova.core.network.http

import okhttp3.Interceptor
import okhttp3.Request
import okhttp3.Response
import retrofit2.Invocation
import java.util.UUID

/**
 * Marks a Retrofit service method whose contract operation declares the `Idempotency-Key`
 * header (POST /local-awareness, /footprints, /support, /billing/verify, /creators/applications).
 */
@Target(AnnotationTarget.FUNCTION)
@Retention(AnnotationRetention.RUNTIME)
annotation class Idempotent

/**
 * Ensures every [Idempotent] call carries an `Idempotency-Key`.
 *
 * It is an application interceptor, so it runs once per logical call, before OkHttp's own
 * retries (connection failure recovery and the 401 authenticator retry) and before the
 * [AuthInterceptor][com.rova.core.network.auth.AuthInterceptor] retry: every retry reuses the
 * same key. Callers that retry a mutation later (for example from a pending-mutation queue)
 * pass the original key through the service method's `Idempotency-Key` parameter; an explicit
 * key is never replaced. Operations the contract does not mark idempotent get no key.
 */
class IdempotencyKeyInterceptor(
    private val newKey: () -> String = { UUID.randomUUID().toString() },
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (!request.isIdempotentCall() || request.header(RovaHeaders.IDEMPOTENCY_KEY) != null) {
            return chain.proceed(request)
        }
        return chain.proceed(request.newBuilder().header(RovaHeaders.IDEMPOTENCY_KEY, newKey()).build())
    }

    private fun Request.isIdempotentCall(): Boolean =
        tag(Invocation::class.java)?.method()?.isAnnotationPresent(Idempotent::class.java) == true ||
            tag(IdempotentTag::class.java) != null

    /** Tag for requests built without Retrofit that need a key (for example in tests). */
    data object IdempotentTag

    companion object {
        /** A new key (UUID, 36 ASCII characters) for one logical mutation. */
        fun newKey(): String = UUID.randomUUID().toString()
    }
}
