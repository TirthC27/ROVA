package com.rova.core.network

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BuildEnvironment
import okhttp3.HttpUrl
import okhttp3.HttpUrl.Companion.toHttpUrlOrNull

/**
 * Resolves the Retrofit base URL `{AppConfig.apiBaseUrl}/api/v1/`.
 *
 * Returns null, which the client reports as `RovaError.NotConfigured("api")`, when:
 * - no base URL is configured (there is no production default), or
 * - the URL is not a valid http(s) URL, or
 * - the URL uses cleartext `http` outside a DEBUG build. Cleartext is only for debug dev hosts;
 *   which hosts the platform allows is decided by the network security config (Lane J).
 *
 * The configured value may already end in `/api/v1`; the suffix is not duplicated.
 */
object ApiBaseUrl {
    const val API_PATH = "api/v1"

    fun resolve(config: AppConfig): HttpUrl? = resolve(config.apiBaseUrl, config.environment)

    fun resolve(rawBaseUrl: String?, environment: BuildEnvironment): HttpUrl? {
        val trimmed = rawBaseUrl?.trim()?.trimEnd('/')
        if (trimmed.isNullOrEmpty()) return null
        val parsed = trimmed.toHttpUrlOrNull() ?: return null
        if (!parsed.isHttps && environment != BuildEnvironment.DEBUG) return null
        if (parsed.query != null || parsed.fragment != null || parsed.username.isNotEmpty()) return null
        val withApiPath = if (trimmed.endsWith("/$API_PATH")) "$trimmed/" else "$trimmed/$API_PATH/"
        return withApiPath.toHttpUrlOrNull()
    }
}
