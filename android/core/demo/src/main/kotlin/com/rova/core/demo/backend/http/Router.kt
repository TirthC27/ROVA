package com.rova.core.demo.backend.http

/** A handled contract operation, e.g. `GET /api/v1/destinations/{destination_id}`. */
data class Route(
    val method: String,
    val template: String,
    val operationId: String,
    val handler: (Call) -> DemoResponse,
) {
    private val parts = template.trim('/').split('/')

    fun match(method: String, segments: List<String>): Map<String, String>? {
        if (!this.method.equals(method, ignoreCase = true) || segments.size != parts.size) return null
        val params = mutableMapOf<String, String>()
        parts.forEachIndexed { i, p ->
            if (p.startsWith("{") && p.endsWith("}")) {
                params[p.substring(1, p.length - 1)] = segments[i]
            } else if (p != segments[i]) {
                return null
            }
        }
        return params
    }

    fun matchesPath(segments: List<String>): Boolean = segments.size == parts.size &&
        parts.indices.all { i -> parts[i].startsWith("{") || parts[i] == segments[i] }
}

/** Per-request context handed to handlers. */
class Call(
    val request: DemoRequest,
    val pathParams: Map<String, String>,
    val requestId: String,
) {
    fun path(name: String): String = pathParams.getValue(name)
}

/** Ordered route table. Literal routes are declared before parameterised ones that overlap. */
class Router(val routes: List<Route>) {
    sealed interface Resolution {
        data class Found(val route: Route, val params: Map<String, String>) : Resolution
        data object MethodNotAllowed : Resolution
        data object NotFound : Resolution
    }

    fun resolve(method: String, segments: List<String>): Resolution {
        for (route in routes) {
            route.match(method, segments)?.let { return Resolution.Found(route, it) }
        }
        return if (routes.any { it.matchesPath(segments) }) Resolution.MethodNotAllowed else Resolution.NotFound
    }

    /** Every implemented operation as (METHOD, path template); used by the conformance test. */
    fun operations(): List<Pair<String, String>> = routes.map { it.method.uppercase() to it.template }
}
