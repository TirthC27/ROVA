package com.rova.core.network.contract

import com.rova.core.network.http.Idempotent
import com.rova.core.network.service.RovaApiServices
import retrofit2.http.Body
import retrofit2.http.DELETE
import retrofit2.http.GET
import retrofit2.http.HTTP
import retrofit2.http.Header
import retrofit2.http.PATCH
import retrofit2.http.POST
import retrofit2.http.PUT
import retrofit2.http.Path
import retrofit2.http.Query
import java.lang.reflect.Method
import java.lang.reflect.Modifier
import java.lang.reflect.ParameterizedType
import java.lang.reflect.Type
import java.lang.reflect.WildcardType

/** A Retrofit service method, read by reflection the way Retrofit reads it. */
data class ServiceMethod(val service: Class<*>, val method: Method) {
    val name: String get() = method.name

    val httpMethod: String
    val path: String
    val hasBodyAnnotation: Boolean

    init {
        val annotations = method.annotations
        val (verb, p) = annotations.firstNotNullOfOrNull { annotation ->
            when (annotation) {
                is GET -> "get" to annotation.value
                is POST -> "post" to annotation.value
                is PUT -> "put" to annotation.value
                is PATCH -> "patch" to annotation.value
                is DELETE -> "delete" to annotation.value
                is HTTP -> annotation.method.lowercase() to annotation.path
                else -> null
            }
        } ?: error("${service.simpleName}.${method.name} has no HTTP annotation")
        httpMethod = verb
        path = p
        hasBodyAnnotation = method.parameterAnnotations.any { params -> params.any { it is Body } }
    }

    val isIdempotent: Boolean get() = method.isAnnotationPresent(Idempotent::class.java)

    private inline fun <reified A : Annotation> paramNames(name: (A) -> String): List<String> =
        method.parameterAnnotations.flatMap { params -> params.filterIsInstance<A>().map(name) }

    val pathParams: List<String> get() = paramNames<Path> { it.value }
    val queryParams: List<String> get() = paramNames<Query> { it.value }
    val headerParams: List<String> get() = paramNames<Header> { it.value }

    /** Java type of the `@Body` parameter. */
    val bodyType: Type?
        get() = method.parameterAnnotations.indexOfFirst { params -> params.any { it is Body } }
            .takeIf { it >= 0 }
            ?.let { method.genericParameterTypes[it] }

    /** `T` of `suspend fun ...: Response<T>`, read from the Continuation parameter. */
    val responseType: Type
        get() {
            val continuation = method.genericParameterTypes.last() as ParameterizedType
            val responseOf = continuation.actualTypeArguments.single().unwrapWildcard() as ParameterizedType
            require((responseOf.rawType as Class<*>).name == "retrofit2.Response") { "$this must return Response<T>" }
            return responseOf.actualTypeArguments.single().unwrapWildcard()
        }

    override fun toString(): String = "${service.simpleName}.$name (${httpMethod.uppercase()} $path)"

    companion object {
        /** Every abstract (Retrofit) method of every service. Kotlin default-argument stubs are skipped. */
        val all: List<ServiceMethod> by lazy {
            RovaApiServices.ALL.flatMap { service ->
                service.declaredMethods
                    .filter { Modifier.isAbstract(it.modifiers) && !it.isSynthetic }
                    .map { ServiceMethod(service, it) }
            }.sortedBy { it.toString() }
        }
    }
}

fun Type.unwrapWildcard(): Type = when (this) {
    is WildcardType -> (lowerBounds.firstOrNull() ?: upperBounds.first()).unwrapWildcard()
    else -> this
}
