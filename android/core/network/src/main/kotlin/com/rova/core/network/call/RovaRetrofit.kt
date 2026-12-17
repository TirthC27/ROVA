package com.rova.core.network.call

import okhttp3.Call
import okhttp3.HttpUrl
import retrofit2.Retrofit
import java.lang.reflect.InvocationHandler
import java.lang.reflect.Proxy

/** Thrown, before any request is made, when the API base URL is not configured. */
class ApiNotConfiguredException : IllegalStateException("API base URL is not configured")

/**
 * Holds the Retrofit instance for one OkHttp client, or none when the API is not configured.
 *
 * [create] always returns a usable service. Without a base URL it returns a proxy whose every
 * method throws [ApiNotConfiguredException] without touching the network; [safeApiCall] maps that
 * to `RovaError.NotConfigured("api")`. No placeholder host is ever used.
 */
class RovaRetrofit(
    val baseUrl: HttpUrl?,
    callFactory: () -> Call.Factory,
    converterFactory: retrofit2.Converter.Factory,
) {
    val retrofit: Retrofit? = baseUrl?.let { url ->
        val lazyFactory by lazy(callFactory)
        Retrofit.Builder()
            .baseUrl(url)
            .callFactory { request -> lazyFactory.newCall(request) }
            .addConverterFactory(converterFactory)
            .build()
    }

    val isConfigured: Boolean get() = retrofit != null

    fun <T : Any> create(service: Class<T>): T = retrofit?.create(service) ?: notConfigured(service)

    inline fun <reified T : Any> create(): T = create(T::class.java)

    private fun <T : Any> notConfigured(service: Class<T>): T {
        val handler = InvocationHandler { proxy, method, args ->
            when (method.name) {
                "toString" -> "NotConfigured(${service.simpleName})"
                "hashCode" -> System.identityHashCode(proxy)
                "equals" -> proxy === args?.firstOrNull()
                else -> throw ApiNotConfiguredException()
            }
        }
        val proxy: Any = Proxy.newProxyInstance(service.classLoader, arrayOf(service), handler)
        return service.cast(proxy)!!
    }
}
