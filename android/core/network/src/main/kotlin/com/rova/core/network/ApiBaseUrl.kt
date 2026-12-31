package com.rova.core.network

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BuildEnvironment
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/**
 * Resolves the Retrofit base URL: the host root (`scheme://host[:port]/`). Service paths are
 * absolute (`/api/v1/...`), exactly as written in the contract.
 *
 * - DEMO and LIVE both use `AppConfig.apiBaseUrl`. In DEMO that is Kiro Cloud's demo backend
 *   (`rova.api.baseUrl.demo`, default `http://127.0.0.1:8000`, ADR-A415); the in-app demo backend
 *   on `https://demo.rova.invalid/` was retired, so DEMO must never resolve to that host.
 * - A trailing `/api/v1` is tolerated and removed.
 *
 * Returns null, which the client reports as `RovaError.NotConfigured("api")` without sending a
 * request, when:
 * - no base URL is configured (there is no production default),
 * - the URL is not a valid http(s) URL, or has a query, fragment, user info or another path,
 * - the URL uses cleartext `http` outside a DEBUG or PERF build (PERF is the DEMO-only local
 *   performance build; the platform network security config still limits cleartext to the
 *   configured demo host).
 */
object ApiBaseUrl {
    const val API_PREFIX = "/api/v1"

    fun resolve(config: AppConfig): HttpUrl? = resolve(config.apiBaseUrl, config.environment)

    fun resolve(rawBaseUrl: String?, environment: BuildEnvironment): HttpUrl? {
        val trimmed = rawBaseUrl?.trim()
        if (trimmed.isNullOrEmpty()) return null
        val parsed = trimmed.toHttpUrlOrNull() ?: return null
        if (!parsed.isHttps && environment != BuildEnvironment.DEBUG && environment != BuildEnvironment.PERF) return null
        if (parsed.query != null || parsed.fragment != null || parsed.username.isNotEmpty() || parsed.password.isNotEmpty()) {
            return null
        }
        val path = parsed.encodedPath.trimEnd('/')
        if (path.isNotEmpty() && path != API_PREFIX) return null
        return parsed.newBuilder().encodedPath("/").build()
    }
}
