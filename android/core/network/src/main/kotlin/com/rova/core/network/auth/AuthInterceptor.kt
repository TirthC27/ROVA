package com.rova.core.network.auth

import com.rova.core.network.http.RovaHeaders
import kotlinx.coroutines.runBlocking
import okhttp3.Interceptor
import okhttp3.Response

/**
 * Adds `Authorization: Bearer <access token>` when [AuthTokenSource] has a token.
 *
 * - Requests that already carry an Authorization header are left unchanged.
 * - Public endpoints also receive the token when one exists, so the server can personalise them
 *   (`public+` access: wishlist flags, my votes, theme).
 * - A 401 that no network produced (`networkResponse == null`, for example from the DEMO backend
 *   interceptor that runs after this one) never reaches OkHttp's [okhttp3.Authenticator], so this
 *   interceptor applies the same single-flight rules through [TokenRefreshCoordinator]. Network
 *   401s are left to [TokenRefreshAuthenticator].
 *
 * The token value is never logged.
 */
class AuthInterceptor(
    private val tokenSource: AuthTokenSource,
    private val coordinator: TokenRefreshCoordinator,
) : Interceptor {

    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        if (original.tag(AccountBound::class.java) != null) return chain.proceed(original)
        val request = if (original.header(RovaHeaders.AUTHORIZATION) != null) {
            original
        } else {
            val token = runBlocking { tokenSource.accessToken() }
            if (token.isNullOrBlank()) {
                original
            } else {
                original.newBuilder().header(RovaHeaders.AUTHORIZATION, RovaHeaders.bearer(token)).build()
            }
        }
        val response = chain.proceed(request)
        if (response.code != HTTP_UNAUTHORIZED || response.networkResponse != null) return response
        val staleToken = TokenRefreshCoordinator.bearerToken(request) ?: return response

        val newToken = coordinator.tokenForRetry(staleToken, TokenRefreshCoordinator.errorCode(response), isRetry = false)
            ?: return response
        response.close()
        val retried = chain.proceed(
            request.newBuilder().header(RovaHeaders.AUTHORIZATION, RovaHeaders.bearer(newToken)).build(),
        )
        if (retried.code == HTTP_UNAUTHORIZED && retried.networkResponse == null) {
            coordinator.tokenForRetry(newToken, TokenRefreshCoordinator.errorCode(retried), isRetry = true)
        }
        return retried
    }

    private companion object {
        const val HTTP_UNAUTHORIZED = 401
    }
}
