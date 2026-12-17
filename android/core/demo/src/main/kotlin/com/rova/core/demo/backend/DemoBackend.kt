package com.rova.core.demo.backend

import android.util.Log
import com.rova.core.demo.backend.handlers.AuthHandler
import com.rova.core.demo.backend.handlers.BillingHandler
import com.rova.core.demo.backend.handlers.CreatorsHandler
import com.rova.core.demo.backend.handlers.CrowdsHandler
import com.rova.core.demo.backend.handlers.DemoAssetsHandler
import com.rova.core.demo.backend.handlers.ExploreHandler
import com.rova.core.demo.backend.handlers.LocalAwarenessHandler
import com.rova.core.demo.backend.handlers.MapsHandler
import com.rova.core.demo.backend.handlers.NotificationsHandler
import com.rova.core.demo.backend.handlers.ProfileHandler
import com.rova.core.demo.backend.handlers.SupportHandler
import com.rova.core.demo.backend.handlers.WishlistFootprintsHandler
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.DemoRequest
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.http.Router
import java.util.UUID

/**
 * The in-app demo backend: a router over one handler per contract domain (ADR-A401). It answers
 * every app-facing operation of contracts/openapi.yaml 0.2.0 from the seeded demo database.
 * Internal admin, billing webhooks and ingestion endpoints are deliberately absent.
 */
class DemoBackend(val ctx: DemoContext) {
    val services = Services(ctx)

    val router = Router(
        listOf(
            AuthHandler(services),
            ProfileHandler(services),
            ExploreHandler(services),
            LocalAwarenessHandler(services),
            CrowdsHandler(services),
            MapsHandler(services),
            WishlistFootprintsHandler(services),
            NotificationsHandler(services),
            SupportHandler(services),
            BillingHandler(services),
            CreatorsHandler(services),
            DemoAssetsHandler(services),
        ).flatMap { it.routes() },
    )

    fun handle(req: DemoRequest): DemoResponse {
        val requestId = req.header(REQUEST_ID)?.takeIf { it.length in 8..64 } ?: "demo-${UUID.randomUUID()}"
        val head = req.method.equals("HEAD", ignoreCase = true)
        val method = if (head) "GET" else req.method.uppercase()
        val response = try {
            ctx.ensureSeeded()
            when (val r = router.resolve(method, req.segments)) {
                is Router.Resolution.Found -> {
                    val call = Call(req, r.params, requestId)
                    if (isStreaming(req)) r.route.handler(call) else synchronized(ctx.lock) { r.route.handler(call) }
                }
                Router.Resolution.MethodNotAllowed -> ApiException(405, "method_not_allowed", "Method Not Allowed").toResponse(requestId)
                Router.Resolution.NotFound -> ApiException(404, "not_found", "Not Found").toResponse(requestId)
            }
        } catch (e: ApiException) {
            e.toResponse(requestId)
        } catch (e: Exception) {
            Log.e(TAG, "Demo backend error for ${req.method} ${req.path}", e)
            ApiException(500, "internal_error", "An unexpected error occurred.").toResponse(requestId)
        }
        val withId = response.withHeader(REQUEST_ID, requestId)
        if (!head) return withId
        val length = withId.body?.length ?: 0
        return DemoResponse(withId.status, null, withId.headers + ("Content-Length" to length.toString()) + ("Content-Type" to (withId.body?.contentType ?: DemoResponse.JSON)))
    }

    private fun isStreaming(req: DemoRequest): Boolean =
        req.path.startsWith("/demo-assets/") || req.path.startsWith("/api/v1/maps/files/")

    companion object {
        const val TAG = "RovaDemoBackend"
        const val REQUEST_ID = "X-Request-ID"
    }
}
