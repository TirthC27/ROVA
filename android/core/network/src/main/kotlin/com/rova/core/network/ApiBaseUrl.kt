package com.rova.core.network

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.AppMode
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.DemoEnvironment
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/**
 * Resolves the Retrofit base URL: the host root (`scheme://host[:port]/`). Service paths are
 * absolute (`/api/v1/...`), exactly as written in the contract.
 *
 * - DEMO mode always uses [DemoEnvironment.BASE_URL] (`https://demo.rova.invalid/`), answered by
 *   the in-app demo backend (ADR-A013). A configured live URL is never used in DEMO.
 * - LIVE mode uses `AppConfig.apiBaseUrl`. A trailing `/api/v1` is tolerated and removed.
 *
 * Returns null, which the client reports as `RovaError.NotConfigured("api")` without sending a
 * request, when:
 * - no base URL is configured (there is no production default),
 * - the URL is not a valid http(s) URL, or has a query, fragment, user info or another path,
 * - the URL uses cleartext `http` outside a DEBUG build.
 */
object ApiBaseUrl {
    const val API_PREFIX = "/api/v1"

    fun resolve(config: AppConfig): HttpUrl? =
        if (config.mode == AppMode.DEMO) {
            DemoEnvironment.BASE_URL.toHttpUrlOrNull()
        } else {
            resolve(config.apiBaseUrl, config.environment)
        }

    fun resolve(rawBaseUrl: String?, environment: BuildEnvironment): HttpUrl? {
        val trimmed = rawBaseUrl?.trim()
        if (trimmed.isNullOrEmpty()) return null
        val parsed = trimmed.toHttpUrlOrNull() ?: return null
        if (!parsed.isHttps && environment != BuildEnvironment.DEBUG) return null
        if (parsed.query != null || parsed.fragment != null || parsed.username.isNotEmpty() || parsed.password.isNotEmpty()) {
            return null
        }
        val path = parsed.encodedPath.trimEnd('/')
        if (path.isNotEmpty() && path != API_PREFIX) return null
        return parsed.newBuilder().encodedPath("/").build()
    }
}
