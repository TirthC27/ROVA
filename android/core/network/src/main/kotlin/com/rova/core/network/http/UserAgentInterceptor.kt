package com.rova.core.network.http

import okhttp3.Interceptor
import okhttp3.Response

/**
 * Sets `User-Agent: ROVA-Android/<versionName> (Android <release>)` and `Accept: application/json`.
 * No device model or other identifying detail is sent.
 */
class UserAgentInterceptor(appVersion: String, osRelease: String?) : Interceptor {
    val userAgent: String = userAgent(appVersion, osRelease)

    override fun intercept(chain: Interceptor.Chain): Response {
        val request = chain.request().newBuilder()
            .header(RovaHeaders.USER_AGENT, userAgent)
            .apply {
                if (chain.request().header(RovaHeaders.ACCEPT) == null) header(RovaHeaders.ACCEPT, "application/json")
            }
            .build()
        return chain.proceed(request)
    }

    companion object {
        fun userAgent(appVersion: String, osRelease: String?): String {
            val version = appVersion.sanitize().ifEmpty { "unknown" }
            val os = osRelease?.sanitize().orEmpty().ifEmpty { "unknown" }
            return "ROVA-Android/$version (Android $os)"
        }

        /** Header values must be printable ASCII; anything else is dropped. */
        private fun String.sanitize(): String =
            filter { it in ' '..'~' && it != '(' && it != ')' }.trim().take(40)
    }
}
