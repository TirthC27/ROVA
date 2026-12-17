package com.rova.core.network.auth

import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.Response

/**
 * Adds `Authorization: Bearer <access token>` when [AuthTokenSource] has a token.
 *
 * Requests that already carry an Authorization header are left unchanged. Public endpoints
 * also receive the token when one exists, so the server can personalise them (for example
 * `is_wishlisted`). The token value is never logged.
 */
class AuthInterceptor(private val tokenSource: AuthTokenSource) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request()
        if (request.header(RovaHeaders.AUTHORIZATION) != null) return chain.proceed(request)
        val token = runBlocking { tokenSource.accessToken() }
        if (token.isNullOrBlank()) return chain.proceed(request)
        return chain.proceed(
            request.newBuilder().header(RovaHeaders.AUTHORIZATION, RovaHeaders.bearer(token)).build(),
        )
    }
}
