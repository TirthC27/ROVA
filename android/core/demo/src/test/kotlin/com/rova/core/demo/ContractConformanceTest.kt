package com.rova.core.demo

import com.rova.core.demo.DemoTestEnv.Companion.AGONDA
import com.rova.core.demo.DemoTestEnv.Companion.CANACONA
import com.rova.core.demo.DemoTestEnv.Companion.COLA
import com.rova.core.demo.DemoTestEnv.Companion.CREATOR
import com.rova.core.demo.DemoTestEnv.Companion.FREE
import com.rova.core.demo.DemoTestEnv.Companion.NETRAVALI
import com.rova.core.demo.DemoTestEnv.Companion.PALOLEM
import com.rova.core.demo.DemoTestEnv.Companion.PLUS
import com.rova.core.demo.DemoTestEnv.Companion.SOUTH_GOA_REGION
import com.rova.core.demo.accounts.DemoAccounts
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.billing.SimulatedBillingChannel
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Assert.fail
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.time.Duration

/**
 * Contract conformance of the demo backend (ADR-A401, ADR-A408):
 *  1. every app-facing operation of contracts/openapi.yaml has a demo handler, and the demo
 *     backend serves no /api/v1 operation outside the contract;
 *  2. representative requests for every operation (success, auth, pagination, errors, Plus
 *     gating) return a documented status whose body validates against the operation's response
 *     schema (JSON Schema 2020-12, `#/components/schemas` refs resolved in the contract).
 */
@RunWith(RobolectricTestRunner::class)
class ContractConformanceTest {
    private val env = DemoTestEnv()
    private val covered = mutableSetOf<String>()
    private val failures = mutableListOf<String>()

    /** Undocumented statuses that the backend also returns (generic HTTP/range semantics). */
    private val genericStatuses = setOf(400, 405, 416)

    @After
    fun tearDown() = env.close()

    @Test
    fun everyAppFacingOperationHasADemoHandler() {
        val implemented = env.backend.router.operations().toSet()
        val contract = ContractSchemas.appFacing.map { it.method to it.path }.toSet()
        val missing = contract - implemented
        assertTrue("App-facing operations without a demo handler: $missing", missing.isEmpty())
        val extra = implemented.filter { it.second.startsWith("/api/v1/") }.toSet() - contract
        assertTrue("Demo /api/v1 operations that are not in the contract: $extra", extra.isEmpty())
        assertEquals("0.2.0", ContractSchemas.contract.path("info").path("version").asText())
    }

    /** Guards against a validator that silently accepts everything. */
    @Test
    fun schemaValidationRejectsNonConformingBodies() {
        val path = "/api/v1/destinations/{destination_id}"
        val body = env.call("GET", "/api/v1/destinations/$PALOLEM").body
        assertTrue(ContractSchemas.validate("GET", path, 200, body).isEmpty())
        val json = DemoJson.parseToJsonElement(body).jsonObject
        fun mutated(transform: (MutableMap<String, kotlinx.serialization.json.JsonElement>) -> Unit): String {
            val m = json.toMutableMap()
            transform(m)
            return kotlinx.serialization.json.JsonObject(m).toString()
        }
        // Nested $ref (related[] -> DestinationSummary) missing a required property.
        val related = json["related"]!!.jsonArray
        val brokenRelated = kotlinx.serialization.json.JsonArray(listOf(kotlinx.serialization.json.JsonObject(related[0].jsonObject - "category_label")) + related.drop(1))
        assertTrue(ContractSchemas.validate("GET", path, 200, mutated { it["related"] = brokenRelated }).isNotEmpty())
        // Format assertion (uuid) and enum.
        assertTrue(ContractSchemas.validate("GET", path, 200, mutated { it["id"] = kotlinx.serialization.json.JsonPrimitive("palolem") }).isNotEmpty())
        val crowd = json["crowd"]!!.jsonObject.toMutableMap().apply { put("status", kotlinx.serialization.json.JsonPrimitive("busy")) }
        assertTrue(ContractSchemas.validate("GET", path, 200, mutated { it["crowd"] = kotlinx.serialization.json.JsonObject(crowd) }).isNotEmpty())
        // Explicit nullability: a required nullable field may not be omitted.
        assertTrue(ContractSchemas.validate("GET", path, 200, mutated { it.remove("in_wishlist") }).isNotEmpty())
        assertTrue(ContractSchemas.validate("GET", "/api/v1/me", 401, """{"code":"unauthorized","message":"x"}""").isNotEmpty())
    }

    private fun expect(
        method: String,
        template: String,
        path: String,
        status: Int,
        token: String? = null,
        body: String? = null,
        headers: Map<String, String> = emptyMap(),
        code: String? = null,
    ): Res {
        val r = env.call(method, path, token, body, headers)
        val label = "$method $path"
        if (r.code != status) {
            failures += "$label: expected $status, got ${r.code} ${r.body.take(300)}"
            return r
        }
        if (code != null && r.errorCode != code) failures += "$label: expected error code $code, got ${r.errorCode}"
        when {
            ContractSchemas.responseDocumented(method, template, status) -> {
                if (ContractSchemas.hasJsonBody(method, template, status)) {
                    val errors = ContractSchemas.validate(method, template, status, r.body)
                    if (errors.isNotEmpty()) failures += "$label -> $status violates the contract schema: ${errors.take(5)} body=${r.body.take(400)}"
                } else if (status == 204 && r.body.isNotEmpty()) {
                    failures += "$label: 204 with a body"
                }
            }
            status in genericStatuses -> {
                val errors = ContractSchemas.validate("GET", "/api/v1/me", 401, r.body)
                if (errors.isNotEmpty()) failures += "$label -> $status is not an ErrorResponse: $errors"
            }
            else -> failures += "$label: status $status is not documented in the contract"
        }
        if (status in 200..299) covered += "$method $template"
        return r
    }

    @Test
    fun everyAppFacingOperationConformsToTheContract() {
        val e = env
        // --- auth -------------------------------------------------------------------------------
        expect("POST", "/api/v1/auth/google", "/api/v1/auth/google", 401, body = """{"id_token":"eyJhbGciOiJSUzI1NiJ9.not-a-demo-token"}""", code = "invalid_id_token")
        expect("POST", "/api/v1/auth/google", "/api/v1/auth/google", 422, body = """{"device_label":"x"}""", code = "validation_failed")
        val signIn = expect("POST", "/api/v1/auth/google", "/api/v1/auth/google", 200, body = """{"id_token":"${DemoAccounts.idTokenFor(FREE)}"}""")
        val free = signIn.str("access_token")
        val freeRefresh = signIn.str("refresh_token")
        val plus = e.signIn(PLUS)
        val creator = e.signIn(CREATOR)
        val rotated = expect("POST", "/api/v1/auth/refresh", "/api/v1/auth/refresh", 200, body = """{"refresh_token":"$freeRefresh"}""")
        val free2 = rotated.str("access_token")
        expect("POST", "/api/v1/auth/refresh", "/api/v1/auth/refresh", 401, body = """{"refresh_token":"$freeRefresh"}""", code = "refresh_token_reused")
        expect("GET", "/api/v1/me", "/api/v1/me", 401, token = free2, code = "session_revoked")
        expect("POST", "/api/v1/auth/refresh", "/api/v1/auth/refresh", 401, body = """{"refresh_token":"demo-rt.unknown-token-value"}""", code = "invalid_refresh_token")
        val freeToken = e.signIn(FREE)
        expect("GET", "/api/v1/me", "/api/v1/me", 401, code = "unauthorized")
        expect("GET", "/api/v1/me", "/api/v1/me", 401, token = "demo-at.not-issued", code = "invalid_token")
        val throwaway = e.signIn(FREE)
        expect("POST", "/api/v1/auth/logout", "/api/v1/auth/logout", 204, token = throwaway)
        expect("GET", "/api/v1/me", "/api/v1/me", 401, token = throwaway, code = "session_revoked")
        assertTrue(free.isNotEmpty())

        // --- profile ----------------------------------------------------------------------------
        val me = expect("GET", "/api/v1/me", "/api/v1/me", 200, token = freeToken)
        assertEquals("Asha Naik", me.str("display_name"))
        expect("PATCH", "/api/v1/me", "/api/v1/me", 200, token = freeToken, body = """{"display_name":"Asha N.","onboarding_completed":true}""")
        expect("PATCH", "/api/v1/me", "/api/v1/me", 422, token = freeToken, body = """{"display_name":""}""", code = "validation_failed")
        expect("GET", "/api/v1/me/preferences", "/api/v1/me/preferences", 200, token = freeToken)
        expect("PATCH", "/api/v1/me/preferences", "/api/v1/me/preferences", 200, token = freeToken, body = """{"appearance":"dark","travel_theme":"beach"}""")
        expect("PATCH", "/api/v1/me/preferences", "/api/v1/me/preferences", 422, token = freeToken, body = """{"appearance":"neon"}""")
        expect("PUT", "/api/v1/me/consents/{purpose}", "/api/v1/me/consents/location_contribution", 200, token = freeToken, body = """{"granted":true,"policy_version":"demo-privacy-2026-12"}""")
        expect("PUT", "/api/v1/me/consents/{purpose}", "/api/v1/me/consents/marketing", 422, token = freeToken, body = """{"granted":true,"policy_version":"v1"}""")
        expect("GET", "/api/v1/me/export", "/api/v1/me/export", 200, token = freeToken)

        // --- explore ----------------------------------------------------------------------------
        val noLocation = expect("GET", "/api/v1/explore", "/api/v1/explore", 200)
        assertEquals("location_not_provided", noLocation.json["sections"]!!.jsonArray[0].jsonObject["availability"]!!.jsonObject["reason"]!!.jsonPrimitive.content)
        val explore = expect("GET", "/api/v1/explore", "/api/v1/explore?lat=15.0089&lon=74.0228", 200, token = freeToken)
        assertEquals("plus_required", explore.str("hidden_gems"))
        expect("GET", "/api/v1/explore", "/api/v1/explore?place_id=$CANACONA", 200, token = plus)
        expect("GET", "/api/v1/explore", "/api/v1/explore?place_id=00000000-0000-4000-8000-000000000000", 404, code = "not_found")
        expect("GET", "/api/v1/explore", "/api/v1/explore?lat=15.0", 422, code = "location_required")
        expect("GET", "/api/v1/explore/hidden-gems", "/api/v1/explore/hidden-gems?lat=15.0&lon=74.0", 401, code = "unauthorized")
        expect("GET", "/api/v1/explore/hidden-gems", "/api/v1/explore/hidden-gems?lat=15.0&lon=74.0", 403, token = freeToken, code = "plus_required")
        val gems = expect("GET", "/api/v1/explore/hidden-gems", "/api/v1/explore/hidden-gems?lat=15.0089&lon=74.0228&limit=2", 200, token = plus)
        val gemsCursor = gems.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/explore/hidden-gems", "/api/v1/explore/hidden-gems?lat=15.0089&lon=74.0228&limit=2&cursor=$gemsCursor", 200, token = plus)
        expect("GET", "/api/v1/explore/hidden-gems", "/api/v1/explore/hidden-gems", 422, token = plus, code = "location_required")
        val page1 = expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=15.0089&lon=74.0228&radius_m=20000&limit=3", 200)
        val cursor = page1.json["next_cursor"]!!.jsonPrimitive.content
        val page2 = expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=15.0089&lon=74.0228&radius_m=20000&limit=3&cursor=$cursor", 200)
        val ids1 = page1.json["items"]!!.jsonArray.map { it.jsonObject["id"]!!.jsonPrimitive.content }
        val ids2 = page2.json["items"]!!.jsonArray.map { it.jsonObject["id"]!!.jsonPrimitive.content }
        assertTrue("cursor pages must not overlap", ids1.intersect(ids2.toSet()).isEmpty())
        expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=15.0089&lon=74.0228&category=beach&category=fort", 200)
        expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=15.0&lon=74.0&category=volcano", 422, code = "validation_failed")
        expect("GET", "/api/v1/destinations", "/api/v1/destinations", 422, code = "location_required")
        expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=15.0&lon=74.0&cursor=%%%", 400, code = "invalid_cursor")
        expect("GET", "/api/v1/destinations", "/api/v1/destinations?lat=95&lon=74.0", 422, code = "validation_failed")
        val detail = expect("GET", "/api/v1/destinations/{destination_id}", "/api/v1/destinations/$COLA", 200, token = freeToken)
        assertEquals("true", detail.json["in_wishlist"]!!.jsonPrimitive.content)
        expect("GET", "/api/v1/destinations/{destination_id}", "/api/v1/destinations/$PALOLEM", 200)
        expect("GET", "/api/v1/destinations/{destination_id}", "/api/v1/destinations/not-a-uuid", 422, code = "validation_failed")
        expect("GET", "/api/v1/destinations/{destination_id}", "/api/v1/destinations/00000000-0000-4000-8000-000000000000", 404, code = "not_found")
        val search = expect("GET", "/api/v1/search", "/api/v1/search?q=palolem&lat=15.0&lon=74.0", 200)
        assertEquals(PALOLEM, search.json["items"]!!.jsonArray[0].jsonObject["destination"]!!.jsonObject["id"]!!.jsonPrimitive.content)
        expect("GET", "/api/v1/search", "/api/v1/search?q=goa&type=place", 200)
        val beaches = expect("GET", "/api/v1/search", "/api/v1/search?q=beach&limit=5", 200)
        val searchCursor = beaches.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/search", "/api/v1/search?q=beach&limit=5&cursor=$searchCursor", 200)
        expect("GET", "/api/v1/search", "/api/v1/search?q=a", 422, code = "validation_failed")

        // --- local awareness --------------------------------------------------------------------
        val feed = expect("GET", "/api/v1/local-awareness", "/api/v1/local-awareness?lat=15.0089&lon=74.0228&radius_m=10000&limit=3", 200, token = freeToken)
        assertEquals("community_reports", feed.str("coverage"))
        val laCursor = feed.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/local-awareness", "/api/v1/local-awareness?lat=15.0089&lon=74.0228&radius_m=10000&limit=3&cursor=$laCursor", 200)
        expect("GET", "/api/v1/local-awareness", "/api/v1/local-awareness?place_id=$CANACONA&category=food&category=transport", 200)
        expect("GET", "/api/v1/local-awareness", "/api/v1/local-awareness?lat=15.0&lon=74.0&category=nightlife", 422, code = "unknown_category")
        expect("GET", "/api/v1/local-awareness", "/api/v1/local-awareness", 422, code = "location_required")
        val tipBody = """{"category":"food","title":"Lunch near the bus stand","body":"Small thali places near the bus stand serve lunch until 3 pm.","location_label":"Chaudi, Canacona","lat":15.011,"lon":74.037,"current_lat":15.0089,"current_lon":74.0228,"current_accuracy_m":15,"place_id":"$CANACONA"}"""
        val created = expect("POST", "/api/v1/local-awareness", "/api/v1/local-awareness", 201, token = freeToken, body = tipBody, headers = mapOf("Idempotency-Key" to "demo-la-key-0001"))
        val replay = expect("POST", "/api/v1/local-awareness", "/api/v1/local-awareness", 201, token = freeToken, body = tipBody, headers = mapOf("Idempotency-Key" to "demo-la-key-0001"))
        assertEquals("true", replay.headers["Idempotent-Replayed"])
        assertEquals(created.str("id"), replay.str("id"))
        expect("POST", "/api/v1/local-awareness", "/api/v1/local-awareness", 422, token = freeToken, body = tipBody.replace("Lunch near", "Dinner near"), headers = mapOf("Idempotency-Key" to "demo-la-key-0001"), code = "idempotency_key_reused")
        expect("POST", "/api/v1/local-awareness", "/api/v1/local-awareness", 422, token = freeToken, body = tipBody.replace("\"current_lat\":15.0089", "\"current_lat\":15.5"), code = "location_not_verified")
        expect("POST", "/api/v1/local-awareness", "/api/v1/local-awareness", 422, token = freeToken, body = """{"category":"food"}""", code = "validation_failed")
        val myTip = created.str("id")
        val otherTip = "1a000000-0000-4000-8000-000000000001"
        expect("PUT", "/api/v1/local-awareness/{report_id}/vote", "/api/v1/local-awareness/$otherTip/vote", 200, token = freeToken, body = """{"value":1}""")
        expect("PUT", "/api/v1/local-awareness/{report_id}/vote", "/api/v1/local-awareness/$myTip/vote", 403, token = freeToken, body = """{"value":1}""", code = "cannot_vote_own")
        expect("PUT", "/api/v1/local-awareness/{report_id}/vote", "/api/v1/local-awareness/$otherTip/vote", 422, token = freeToken, body = """{"value":2}""")
        expect("DELETE", "/api/v1/local-awareness/{report_id}/vote", "/api/v1/local-awareness/$otherTip/vote", 200, token = freeToken)
        expect("POST", "/api/v1/local-awareness/{report_id}/flags", "/api/v1/local-awareness/$otherTip/flags", 204, token = freeToken, body = """{"reason":"outdated"}""")
        expect("DELETE", "/api/v1/local-awareness/{report_id}", "/api/v1/local-awareness/$otherTip", 404, token = freeToken, code = "not_found")
        expect("DELETE", "/api/v1/local-awareness/{report_id}", "/api/v1/local-awareness/$myTip", 204, token = freeToken)

        // --- crowds -----------------------------------------------------------------------------
        val now = e.clock.instant().toString()
        e.call("PUT", "/api/v1/me/consents/location_contribution", freeToken, """{"granted":false,"policy_version":"demo-privacy-2026-12"}""")
        expect("POST", "/api/v1/crowds/observations", "/api/v1/crowds/observations", 403, token = freeToken, body = """{"observations":[{"lat":15.0089,"lon":74.0228,"accuracy_m":20,"observed_at":"$now"}]}""", code = "consent_required")
        val obs = expect("POST", "/api/v1/crowds/observations", "/api/v1/crowds/observations", 200, token = plus, body = """{"observations":[{"lat":15.0089,"lon":74.0228,"accuracy_m":20,"observed_at":"$now"},{"lat":10.0,"lon":70.0,"accuracy_m":20,"observed_at":"$now"}]}""")
        assertEquals(1, obs.json["accepted"]!!.jsonPrimitive.content.toInt())
        expect("GET", "/api/v1/crowds/conditions", "/api/v1/crowds/conditions?destination_id=$PALOLEM&destination_id=$COLA&destination_id=$NETRAVALI", 200)
        expect("GET", "/api/v1/crowds/conditions", "/api/v1/crowds/conditions?bbox=73.85,14.85,74.25,15.35", 200)
        expect("GET", "/api/v1/crowds/conditions", "/api/v1/crowds/conditions", 422, code = "validation_failed")
        expect("GET", "/api/v1/crowds/conditions", "/api/v1/crowds/conditions?bbox=70,10,80,20", 422, code = "validation_failed")
        expect("GET", "/api/v1/crowds/heatmap", "/api/v1/crowds/heatmap?bbox=73.85,14.85,74.25,15.35", 200)
        expect("GET", "/api/v1/crowds/heatmap", "/api/v1/crowds/heatmap", 422)
        expect("GET", "/api/v1/crowds/predictions", "/api/v1/crowds/predictions?destination_id=$PALOLEM", 401, code = "unauthorized")
        expect("GET", "/api/v1/crowds/predictions", "/api/v1/crowds/predictions?destination_id=$PALOLEM", 403, token = freeToken, code = "plus_required")
        val prediction = expect("GET", "/api/v1/crowds/predictions", "/api/v1/crowds/predictions?destination_id=$PALOLEM&day=tomorrow", 200, token = plus)
        assertEquals("predicted", prediction.str("status"))
        assertNotNull(prediction.json["best_time"]!!.jsonObject["start"])
        val unavailable = expect("GET", "/api/v1/crowds/predictions", "/api/v1/crowds/predictions?destination_id=$NETRAVALI", 200, token = creator)
        assertEquals("unavailable", unavailable.str("status"))
        expect("GET", "/api/v1/crowds/predictions", "/api/v1/crowds/predictions?destination_id=$PALOLEM&day=yesterday", 422, token = plus)
        expect("GET", "/api/v1/quiet-nearby", "/api/v1/quiet-nearby?destination_id=$PALOLEM", 200, token = freeToken)
        expect("GET", "/api/v1/quiet-nearby", "/api/v1/quiet-nearby?lat=15.55&lon=73.76&radius_m=8000", 200)
        expect("GET", "/api/v1/quiet-nearby", "/api/v1/quiet-nearby", 422, code = "location_required")
        expect("GET", "/api/v1/crowd-alerts", "/api/v1/crowd-alerts", 200, token = plus)
        val alert = expect("POST", "/api/v1/crowd-alerts", "/api/v1/crowd-alerts", 201, token = plus, body = """{"destination_id":"$COLA","trigger_level":"low"}""")
        expect("POST", "/api/v1/crowd-alerts", "/api/v1/crowd-alerts", 422, token = plus, body = """{"destination_id":"$COLA","trigger_level":"medium"}""")
        expect("DELETE", "/api/v1/crowd-alerts/{alert_id}", "/api/v1/crowd-alerts/${alert.str("id")}", 204, token = plus)
        expect("DELETE", "/api/v1/crowd-alerts/{alert_id}", "/api/v1/crowd-alerts/a1e70000-0000-4000-8000-000000000001", 404, token = plus, code = "not_found")

        // --- offline maps -----------------------------------------------------------------------
        expect("GET", "/api/v1/maps/regions", "/api/v1/maps/regions", 200)
        expect("GET", "/api/v1/maps/regions", "/api/v1/maps/regions?q=goa&limit=1", 200)
        expect("GET", "/api/v1/maps/regions", "/api/v1/maps/regions?bbox=73.9,15.5,74.0,15.6", 200)
        expect("GET", "/api/v1/maps/regions", "/api/v1/maps/regions?q=g", 422)
        expect("GET", "/api/v1/maps/regions/{region_id}", "/api/v1/maps/regions/$SOUTH_GOA_REGION", 200)
        expect("GET", "/api/v1/maps/regions/{region_id}", "/api/v1/maps/regions/00000000-0000-4000-8000-000000000000", 404)
        expect("GET", "/api/v1/maps/regions/{region_id}/manifest", "/api/v1/maps/regions/$SOUTH_GOA_REGION/manifest", 401, code = "unauthorized")
        val manifest = expect("GET", "/api/v1/maps/regions/{region_id}/manifest", "/api/v1/maps/regions/$SOUTH_GOA_REGION/manifest", 200, token = freeToken)
        assertEquals("Protomaps © OpenStreetMap contributors (ODbL)", manifest.json["attribution"]!!.jsonObject["text"]!!.jsonPrimitive.content)
        expect("GET", "/api/v1/maps/terrain/manifest", "/api/v1/maps/terrain/manifest?region_id=$SOUTH_GOA_REGION", 403, token = freeToken, code = "plus_required")
        val terrain = expect("GET", "/api/v1/maps/terrain/manifest", "/api/v1/maps/terrain/manifest?region_id=$SOUTH_GOA_REGION", 200, token = plus)
        assertEquals("unavailable", terrain.str("availability"))
        val fileUrl = manifest.json["assets"]!!.jsonArray[0].jsonObject["url"]!!.jsonPrimitive.content
        val filePath = fileUrl.removePrefix("https://demo.rova.invalid")
        val full = e.call("GET", filePath)
        assertEquals(200, full.code)
        covered += "GET /api/v1/maps/files/{token}"
        val partial = e.call("GET", filePath, headers = mapOf("Range" to "bytes=0-126"))
        assertEquals(206, partial.code)
        expect("GET", "/api/v1/maps/files/{token}", "/api/v1/maps/files/bm90LWEtdG9rZW4", 403, code = "invalid_download_token")

        // --- wishlist / footprints ----------------------------------------------------------------
        val wl = expect("GET", "/api/v1/wishlist", "/api/v1/wishlist?limit=1", 200, token = freeToken)
        val wlCursor = wl.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/wishlist", "/api/v1/wishlist?limit=1&cursor=$wlCursor", 200, token = freeToken)
        val since = expect("GET", "/api/v1/wishlist", "/api/v1/wishlist?since=2026-01-01T00:00:00Z", 200, token = freeToken)
        assertTrue("since includes tombstones", since.json["items"]!!.jsonArray.any { it.jsonObject["saved"]!!.jsonPrimitive.content == "false" })
        expect("GET", "/api/v1/wishlist", "/api/v1/wishlist?since=yesterday", 422, token = freeToken)
        expect("PUT", "/api/v1/wishlist/{destination_id}", "/api/v1/wishlist/$AGONDA", 200, token = freeToken)
        expect("PUT", "/api/v1/wishlist/{destination_id}", "/api/v1/wishlist/00000000-0000-4000-8000-000000000000", 404, token = freeToken)
        expect("DELETE", "/api/v1/wishlist/{destination_id}", "/api/v1/wishlist/$AGONDA", 204, token = freeToken)
        val fpBody = """{"destination_id":"$PALOLEM","current_lat":15.0089,"current_lon":74.0228,"accuracy_m":12,"observed_at":"$now","experience_tags":["peaceful"],"review":"Early swim.","share_with_community":true}"""
        val fp = expect("POST", "/api/v1/footprints", "/api/v1/footprints", 201, token = creator, body = fpBody, headers = mapOf("Idempotency-Key" to "demo-fp-key-0001"))
        expect("POST", "/api/v1/footprints", "/api/v1/footprints", 201, token = creator, body = fpBody, headers = mapOf("Idempotency-Key" to "demo-fp-key-0001"))
        expect("POST", "/api/v1/footprints", "/api/v1/footprints", 422, token = creator, body = fpBody.replace("\"destination_id\":\"$PALOLEM\"", "\"destination_id\":\"$COLA\""), code = "location_not_verified")
        expect("POST", "/api/v1/footprints", "/api/v1/footprints", 422, token = creator, body = """{"destination_id":"$PALOLEM"}""", code = "validation_failed")
        expect("GET", "/api/v1/footprints", "/api/v1/footprints?limit=2", 200, token = creator)
        val fpId = fp.str("id")
        expect("PATCH", "/api/v1/footprints/{footprint_id}", "/api/v1/footprints/$fpId", 200, token = creator, body = """{"review":null,"experience_tags":["peaceful","beautiful_views"]}""")
        expect("PATCH", "/api/v1/footprints/{footprint_id}", "/api/v1/footprints/$fpId", 404, token = plus, body = """{"review":"x"}""")
        val community = expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community?lat=15.0089&lon=74.0228&limit=4", 200, token = plus)
        val communityCursor = community.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community?lat=15.0089&lon=74.0228&limit=4&cursor=$communityCursor", 200)
        expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community?lat=15.0089&lon=74.0228&sort=nearby", 200)
        expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community?place_id=$CANACONA&sort=discoveries", 200)
        expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community?destination_id=$COLA", 200)
        expect("GET", "/api/v1/footprints/community", "/api/v1/footprints/community", 422, code = "location_required")
        val summary = expect("GET", "/api/v1/footprints/community/summary", "/api/v1/footprints/community/summary?destination_id=$PALOLEM", 200)
        assertEquals("false", summary.json["suppressed"]!!.jsonPrimitive.content)
        expect("GET", "/api/v1/footprints/community/summary", "/api/v1/footprints/community/summary?destination_id=$NETRAVALI", 200)
        val othersFootprint = "f0070000-0000-4000-8000-000000000001"
        expect("PUT", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "/api/v1/footprints/$othersFootprint/reactions/helpful", 200, token = plus)
        expect("PUT", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "/api/v1/footprints/$fpId/reactions/helpful", 403, token = creator, code = "cannot_react_own")
        expect("PUT", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "/api/v1/footprints/$othersFootprint/reactions/love", 422, token = plus)
        expect("DELETE", "/api/v1/footprints/{footprint_id}/reactions/{kind}", "/api/v1/footprints/$othersFootprint/reactions/helpful", 200, token = plus)
        expect("DELETE", "/api/v1/footprints/{footprint_id}", "/api/v1/footprints/$fpId", 204, token = creator)

        // --- notifications ----------------------------------------------------------------------
        val inbox = expect("GET", "/api/v1/notifications", "/api/v1/notifications?limit=2", 200, token = plus)
        val inboxCursor = inbox.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/notifications", "/api/v1/notifications?limit=2&cursor=$inboxCursor", 200, token = plus)
        expect("GET", "/api/v1/notifications", "/api/v1/notifications?unread_only=true", 200, token = plus)
        expect("POST", "/api/v1/notifications/{notification_id}/read", "/api/v1/notifications/5e000000-0000-4000-8000-000000000202/read", 204, token = plus)
        expect("POST", "/api/v1/notifications/{notification_id}/read", "/api/v1/notifications/5e000000-0000-4000-8000-000000000101/read", 404, token = plus)
        expect("POST", "/api/v1/notifications/read-all", "/api/v1/notifications/read-all", 204, token = plus)
        expect("GET", "/api/v1/notifications/preferences", "/api/v1/notifications/preferences", 200, token = plus)
        expect("PATCH", "/api/v1/notifications/preferences", "/api/v1/notifications/preferences", 200, token = plus, body = """{"quiet_hours_start":"22:30","quiet_hours_end":null}""")
        expect("PATCH", "/api/v1/notifications/preferences", "/api/v1/notifications/preferences", 422, token = plus, body = """{"quiet_hours_start":"25:00"}""")
        val pushToken = "fcm-demo-token-0123456789abcdef"
        expect("PUT", "/api/v1/devices/push-token", "/api/v1/devices/push-token", 204, token = plus, body = """{"token":"$pushToken","platform":"android"}""")
        expect("PUT", "/api/v1/devices/push-token", "/api/v1/devices/push-token", 422, token = plus, body = """{"token":"short"}""")
        expect("DELETE", "/api/v1/devices/push-token", "/api/v1/devices/push-token", 204, token = plus, body = """{"token":"$pushToken"}""")

        // --- support ----------------------------------------------------------------------------
        expect("GET", "/api/v1/support/contact", "/api/v1/support/contact", 200)
        expect("POST", "/api/v1/support", "/api/v1/support", 201, body = """{"category":"maps","subject":"Offline map","message":"The South Goa package downloaded fine.","contact_email":"tester@demo.rova.invalid"}""", headers = mapOf("Idempotency-Key" to "demo-support-0001"))
        expect("POST", "/api/v1/support", "/api/v1/support", 422, body = """{"category":"maps","subject":"Offline map","message":"No email given here."}""")

        // --- subscriptions ----------------------------------------------------------------------
        val plansIn = expect("GET", "/api/v1/plans", "/api/v1/plans", 200, token = freeToken)
        assertEquals("IN", plansIn.str("market"))
        expect("GET", "/api/v1/plans", "/api/v1/plans?market=INTL", 200)
        expect("GET", "/api/v1/plans", "/api/v1/plans?market=EU", 422)
        expect("GET", "/api/v1/entitlements", "/api/v1/entitlements", 401, code = "unauthorized")
        expect("GET", "/api/v1/entitlements", "/api/v1/entitlements", 200, token = freeToken)
        expect("GET", "/api/v1/entitlements", "/api/v1/entitlements", 200, token = plus)
        expect("GET", "/api/v1/entitlements/keys", "/api/v1/entitlements/keys", 200)
        val channel = SimulatedBillingChannel(e.ctx)
        val sub = channel.record("demo_rova_plus_monthly_in", 1)
        val verify = expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 200, token = freeToken, body = """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"${sub.purchaseToken}"}""", headers = mapOf("Idempotency-Key" to "demo-verify-0001"))
        assertEquals("granted", verify.str("result"))
        expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 409, token = plus, body = """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"${sub.purchaseToken}"}""", code = "purchase_belongs_to_another_account")
        expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 422, token = freeToken, body = """{"provider":"google_play","kind":"subscription","product_id":"not_a_product","purchase_token":"demo-purchase-x0000000"}""", code = "unknown_product")
        expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 422, token = freeToken, body = """{"provider":"google_play","kind":"trip_pass","product_id":"demo_rova_plus_monthly_in","purchase_token":"demo-purchase-x0000000"}""", code = "product_kind_mismatch")
        expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 422, token = freeToken, body = """{"provider":"google_play","kind":"subscription","product_id":"demo_rova_plus_monthly_in","purchase_token":"demo-purchase-never-recorded"}""", code = "purchase_not_found")
        val shortPass = channel.record("demo_rova_trip_pass_in_day", 2)
        expect("POST", "/api/v1/billing/verify", "/api/v1/billing/verify", 422, token = plus, body = """{"provider":"google_play","kind":"trip_pass","product_id":"demo_rova_trip_pass_in_day","purchase_token":"${shortPass.purchaseToken}"}""", code = "trip_pass_duration_invalid")

        // --- creators ---------------------------------------------------------------------------
        val freeCreatorMe = expect("GET", "/api/v1/creators/me", "/api/v1/creators/me", 200, token = freeToken)
        assertEquals("pending", freeCreatorMe.str("application_status"))
        val creatorMe = expect("GET", "/api/v1/creators/me", "/api/v1/creators/me", 200, token = creator)
        assertEquals("ROVA-MEERA", creatorMe.json["creator"]!!.jsonObject["referral_code"]!!.jsonPrimitive.content)
        val appBody = """{"full_name":"Rohan Mehta","contact_email":"rohan.mehta@demo.rova.invalid","instagram_handle":"@Rohan.On.Roads.Demo","audience_range":"1k_10k","accepted_terms_version":"demo-terms-2026-12"}"""
        expect("POST", "/api/v1/creators/applications", "/api/v1/creators/applications", 422, token = plus, body = appBody.replace("demo-terms-2026-12", "old-terms"), code = "terms_version_mismatch")
        expect("POST", "/api/v1/creators/applications", "/api/v1/creators/applications", 422, token = plus, body = appBody.replace("\"instagram_handle\":\"@Rohan.On.Roads.Demo\",", ""), code = "validation_failed")
        val application = expect("POST", "/api/v1/creators/applications", "/api/v1/creators/applications", 201, token = plus, body = appBody, headers = mapOf("Idempotency-Key" to "demo-apply-0001"))
        assertEquals("rohan.on.roads.demo", application.str("instagram_handle"))
        expect("POST", "/api/v1/creators/applications", "/api/v1/creators/applications", 409, token = freeToken, body = appBody, code = "application_exists")
        expect("GET", "/api/v1/creators/applications", "/api/v1/creators/applications", 200, token = plus)
        expect("POST", "/api/v1/creators/applications/{application_id}/withdraw", "/api/v1/creators/applications/a9900000-0000-4000-8000-000000000101/withdraw", 200, token = freeToken)
        expect("POST", "/api/v1/creators/applications/{application_id}/withdraw", "/api/v1/creators/applications/a9900000-0000-4000-8000-000000000101/withdraw", 409, token = freeToken, code = "application_not_pending")
        expect("POST", "/api/v1/creators/applications/{application_id}/withdraw", "/api/v1/creators/applications/a9900000-0000-4000-8000-000000000301/withdraw", 404, token = freeToken)
        val referralUser = e.signIn(FREE)
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 422, token = creator, body = """{"code":"ROVA-MEERA"}""", code = "self_referral")
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 404, token = plus, body = """{"code":"ROVA-NOBODY"}""", code = "invalid_referral_code")
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 422, token = plus, body = """{"code":"ROVA-MEERA"}""", code = "referral_window_closed")
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 422, token = referralUser, body = """{"code":"ROVA-MEERA"}""", code = "already_subscribed")
        expect("GET", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 403, token = plus, code = "not_a_creator")
        val referrals = expect("GET", "/api/v1/creators/referrals", "/api/v1/creators/referrals?limit=10", 200, token = creator)
        val refCursor = referrals.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/creators/referrals", "/api/v1/creators/referrals?limit=10&cursor=$refCursor", 200, token = creator)
        val rewards = expect("GET", "/api/v1/creators/rewards", "/api/v1/creators/rewards?limit=5", 200, token = creator)
        val rewardsCursor = rewards.json["next_cursor"]!!.jsonPrimitive.content
        expect("GET", "/api/v1/creators/rewards", "/api/v1/creators/rewards?limit=5&cursor=$rewardsCursor", 200, token = creator)
        expect("GET", "/api/v1/creators/rewards", "/api/v1/creators/rewards", 200, token = plus)

        // --- account deletion (last: it removes the free traveller) ------------------------------
        expect("POST", "/api/v1/me/delete", "/api/v1/me/delete", 422, token = freeToken, body = """{"confirm":"yes"}""")
        val deleted = expect("POST", "/api/v1/me/delete", "/api/v1/me/delete", 200, token = freeToken, body = """{"confirm":"DELETE"}""")
        assertTrue("renewing subscription notice expected", deleted.json["subscription_notice"] is kotlinx.serialization.json.JsonPrimitive && deleted.json["subscription_notice"]!!.jsonPrimitive.isString)
        expect("GET", "/api/v1/me", "/api/v1/me", 401, token = freeToken, code = "session_revoked")
        val again = expect("POST", "/api/v1/auth/google", "/api/v1/auth/google", 200, body = """{"id_token":"${DemoAccounts.idTokenFor(FREE)}"}""")
        assertEquals("true", again.json["is_new_user"]!!.jsonPrimitive.content)
        assertEquals("true", again.json["user"]!!.jsonObject["setup_required"]!!.jsonPrimitive.content)
        // A brand-new account inside the referral window, before any purchase, can use a code once.
        val newcomer = again.str("access_token")
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 201, token = newcomer, body = """{"code":"rova-meera"}""")
        expect("POST", "/api/v1/creators/referrals", "/api/v1/creators/referrals", 409, token = newcomer, body = """{"code":"ROVA-MEERA"}""", code = "referral_already_applied")

        // --- token expiry (last: moves the clock) -------------------------------------------------
        e.clock.advance(Duration.ofMinutes(16))
        expect("GET", "/api/v1/me", "/api/v1/me", 401, token = creator, code = "token_expired")

        // --- routing ----------------------------------------------------------------------------
        val unknown = e.call("GET", "/api/v1/nowhere")
        assertEquals(404, unknown.code)
        assertEquals("not_found", unknown.errorCode)
        assertTrue(DemoJson.parseToJsonElement(unknown.body).jsonObject.containsKey("request_id"))
        val wrongMethod = e.call("DELETE", "/api/v1/plans")
        assertEquals(405, wrongMethod.code)

        if (failures.isNotEmpty()) fail("Contract conformance failures (${failures.size}):\n" + failures.joinToString("\n"))
        val notExercised = ContractSchemas.appFacing.map { "${it.method} ${it.path}" }.toSet() - covered
        assertTrue("Operations without a successful conformance request: $notExercised", notExercised.isEmpty())
    }
}
