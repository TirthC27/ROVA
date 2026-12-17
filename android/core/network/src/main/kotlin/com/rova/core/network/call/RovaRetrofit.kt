package com.rova.core.network.call

import com.rova.core.network.dto.WireEnum
import okhttp3.Call
import okhttp3.HttpUrl
import retrofit2.Converter
import retrofit2.Retrofit
import java.lang.reflect.InvocationHandler
import java.lang.reflect.Proxy
import java.lang.reflect.Type

/** Thrown, before any request is made, when the API base URL is not configured. */
class ApiNotConfiguredException : IllegalStateException("API base URL is not configured")

/**
 * Holds the Retrofit instance for one OkHttp client, or none when the API is not configured.
 *
 * [baseUrl] is the host root (`https://host/`): service paths are absolute (`/api/v1/...`),
 * exactly as in the contract. [create] always returns a usable service. Without a base URL it
 * returns a proxy whose every method throws [ApiNotConfiguredException] without touching the
 * network; [safeApiCall] maps that to `RovaError.NotConfigured("api")`. No placeholder host is ever used.
 */
class RovaRetrofit(
    val baseUrl: HttpUrl?,
    callFactory: () -> Call.Factory,
    converterFactory: Converter.Factory,
) {
    val retrofit: Retrofit? = baseUrl?.let { url ->
        val lazyFactory by lazy(callFactory)
        Retrofit.Builder()
            .baseUrl(url)
            .callFactory { request -> lazyFactory.newCall(request) }
            .addConverterFactory(WireEnumQueryConverterFactory)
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

/** Sends [WireEnum] path and query parameters as their contract value instead of the Kotlin name. */
object WireEnumQueryConverterFactory : Converter.Factory() {
    override fun stringConverter(
        type: Type,
        annotations: Array<out Annotation>,
        retrofit: Retrofit,
    ): Converter<*, String>? {
        val raw = type as? Class<*> ?: return null
        if (!WireEnum::class.java.isAssignableFrom(raw)) return null
        return Converter<Any, String> { value -> (value as WireEnum).wire.also { require(!it.startsWith('\u0000')) { "UNKNOWN cannot be sent" } } }
    }
}
