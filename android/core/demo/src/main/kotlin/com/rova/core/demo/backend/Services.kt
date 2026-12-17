package com.rova.core.demo.backend

import com.rova.core.demo.backend.http.Route

/** Services shared by the domain handlers. */
class Services(val ctx: DemoContext) {
    val auth = AuthService(ctx)
    val views = Views(ctx)
    val commerce = CommerceService(ctx)
    val idempotency = Idempotency(ctx)
}

/** One handler per contract domain; each contributes its routes to the router. */
interface DomainHandler {
    fun routes(): List<Route>
}
