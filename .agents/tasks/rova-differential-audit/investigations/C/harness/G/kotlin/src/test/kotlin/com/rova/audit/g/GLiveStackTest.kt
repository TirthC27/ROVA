package com.rova.audit.g

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.CrowdCondition
import com.rova.core.model.displayState
import com.rova.core.network.ApiBaseUrl
import com.rova.core.network.RovaJson
import com.rova.core.network.auth.AuthTokenSource
import com.rova.core.network.call.RovaRetrofit
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.CommunitySortDto
import com.rova.core.network.dto.RefreshRequestDto
import com.rova.core.network.dto.SearchTypeDto
import com.rova.core.network.http.RovaHttpClients
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.service.AuthService
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.FootprintsService
import com.rova.core.network.service.ProfileService
import com.rova.core.network.service.WishlistService
import com.rova.core.network.testing.TestApi
import kotlinx.coroutines.runBlocking
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import org.junit.Assume.assumeTrue
import org.junit.Test
import retrofit2.converter.kotlinx.serialization.asConverterFactory
import java.io.File
import java.time.Instant
import java.util.concurrent.atomic.AtomicInteger

/**
 * Agent G audit harness (not application code). The production Android network stack (RovaHttpClients interceptors,
 * TokenRefreshAuthenticator, Retrofit services, RovaJson, safeApiCall error mapping and the domain mappers) talks to
 * the audited FastAPI app over real HTTP on 127.0.0.1. Results go to `rova.audit.out/g_live_stack_<label>.json`.
 * Tokens are read from a /tmp file and never written out.
 */
class GLiveStackTest {
    private val out = mutableMapOf<String, JsonElement>()
    private val sessionFile: File? = System.getProperty("rova.g.session")?.takeIf { it.isNotBlank() }?.let(::File)?.takeIf { it.isFile }

    private fun session(): JsonObject = RovaJson.instance.parseToJsonElement(sessionFile!!.readText()).jsonObject
    private fun JsonObject.s(k: String): String = this[k]!!.jsonPrimitive.content

    /** Token source backed by the real `/auth/refresh` on the auth client, as DefaultSessionRepository does. */
    class RealTokenSource(var token: String?, var refresh: String?, private val auth: () -> AuthService) : AuthTokenSource {
        val refreshCount = AtomicInteger()
        val revokeCount = AtomicInteger()
        override suspend fun accessToken(): String? = token
        override suspend fun refreshAccessToken(staleToken: String?): String? {
            refreshCount.incrementAndGet()
            val r = auth().refreshSession(RefreshRequestDto(refresh ?: return null))
            if (!r.isSuccessful) return null
            val pair = r.body()!!
            token = pair.accessToken
            refresh = pair.refreshToken
            return token
        }
        override suspend fun onSessionRevoked() {
            revokeCount.incrementAndGet()
            token = null
        }
    }

    private fun crowd(c: CrowdCondition?, now: Instant): JsonElement = if (c == null) JsonPrimitive("null") else buildJsonObject {
        put("classification", c.classification.name)
        put("level", c.level.name)
        put("basis", c.basis?.name ?: "")
        put("source", c.source?.name ?: "")
        put("reason", c.unavailableReason ?: "")
        put("displayNow", c.displayState(now).toString())
        put("displayAfterValidUntil", c.validUntil?.let { c.displayState(it.plusSeconds(1)).toString() } ?: "n/a")
    }

    private fun result(r: DataResult<*>): String = when (r) {
        is DataResult.Success -> "Success"
        is DataResult.Failure -> "Failure(${r.error::class.simpleName}: ${r.error.toString().replace(Regex("requestId=[0-9a-f]{32}"), "requestId=<id>").take(160)})"
    }

    @Test
    fun liveStackJourneys() = runBlocking {
        assumeTrue("no session file", sessionFile != null)
        val s = session()
        val ids = s["ids"]!!.jsonObject.mapValues { it.value.jsonPrimitive.content }
        val lat = s.s("lat").toDouble()
        val lon = s.s("lon").toDouble()
        val now = Instant.now()

        // S17-22: an expired access token is refreshed once through the real backend and the request retried.
        lateinit var api: TestApi
        val tokens = RealTokenSource(s.s("expired"), s.s("refresh")) {
            RovaRetrofit(ApiBaseUrl.resolve(api.config), { RovaHttpClients.auth(api.base) },
                RovaJson.instance.asConverterFactory(TestApi.JSON)).create<AuthService>()
        }
        api = TestApi(s.s("baseUrl"), tokens)
        val profile = api.service<ProfileService>()
        val me = safeApiCall({ profile.getMe() }) { it.toDomain() }
        out["S17-22.expiredTokenThenRetry"] = buildJsonObject {
            put("result", result(me))
            put("refreshCalls", tokens.refreshCount.get())
            put("revocations", tokens.revokeCount.get())
        }
        // Second call uses the refreshed token without another refresh.
        val me2 = safeApiCall({ profile.getMe() }) { it.toDomain() }
        out["S17-22.followUpCall"] = buildJsonObject { put("result", result(me2)); put("refreshCalls", tokens.refreshCount.get()) }

        // S17-06 / S17-10: explore -> hero -> quiet-nearby(destination_id) mapped exactly as the repositories do.
        val explore = api.service<ExploreService>()
        val feed = safeApiCall({ explore.getExplore(lat = lat, lon = lon) }) { it.toDomain() }
        out["S17-06.explore"] = buildJsonObject {
            put("result", result(feed))
            (feed as? DataResult.Success)?.data?.let { f ->
                put("sections", JsonArray(f.sections.map { JsonPrimitive("${it.key}:${it.items.size}:${it.availability.status}") }))
                put("nearbyFavouriteNames", JsonArray(f.sections.firstOrNull { it.key.name == "NEARBY_FAVOURITES" }?.items.orEmpty().map { JsonPrimitive(it.name) }))
                put("heroDistanceMeters", f.sections.firstOrNull { it.key.name == "NEARBY_FAVOURITES" }?.items?.firstOrNull()?.distanceMeters?.toString() ?: "null")
            }
        }
        val crowdApi = api.service<CrowdService>()
        val qn = safeApiCall({ crowdApi.getQuietNearby(destinationId = ids.getValue("obs"), fetch = "cache") }) { it.toDomain() }
        out["S17-10.quietNearbyDomain"] = buildJsonObject {
            put("result", result(qn))
            (qn as? DataResult.Success)?.data?.let { r ->
                put("availability", r.availability.name)
                put("originCrowd", crowd(r.originCrowd, now))
                put("alternatives", JsonArray(r.alternatives.map { a ->
                    buildJsonObject {
                        put("name", a.destination.name)
                        put("verification", a.verification.name)
                        put("domainDistanceMeters", a.destination.distanceMeters?.toString() ?: "null")
                        put("domainDistanceFromOriginMeters", a.distanceFromOriginMeters?.toString() ?: "null")
                        put("coverPhotoCredited", a.destination.coverPhoto?.let { p -> p.credit != null || !p.attribution.isNullOrBlank() } ?: false)
                        put("reasonCodes", JsonArray(a.reasons.map { JsonPrimitive(it.code.name) }))
                        put("crowd", crowd(a.destination.crowd, now))
                    }
                }))
            }
        }
        // S17-07/08/09: destination detail crowd as DestinationViewModel receives it.
        out["S17-07-09.destinationDetail"] = buildJsonObject {
            for (k in listOf("obs", "btlive", "est", "typ", "stale", "btclosed", "none", "hopen", "notz")) {
                val id = ids[k] ?: continue
                val d = safeApiCall({ explore.getDestination(id) }) { it.toDomain() }
                put(k, buildJsonObject {
                    put("result", result(d))
                    (d as? DataResult.Success)?.data?.let { dd ->
                        put("crowd", crowd(dd.crowd, now))
                        put("openingHoursVerified", dd.openingHours.verified)
                        put("openNow", dd.openingHours.openNow?.toString() ?: "null")
                        put("isWishlisted", dd.isWishlisted)
                        put("photos", dd.photos.size)
                    }
                })
            }
        }
        // S17-11 search mapped with toDomainOrNull (dropped items are counted).
        val search = safeApiCall({ explore.search(q = "AuditG", lat = lat, lon = lon, type = SearchTypeDto.ALL) }) { dto ->
            dto.toPage { it.toDomainOrNull() } to dto.items.size
        }
        out["S17-11.search"] = buildJsonObject {
            put("result", result(search))
            (search as? DataResult.Success)?.data?.let { (page, raw) -> put("raw", raw); put("mapped", page.items.size); put("nextCursor", page.nextCursor != null) }
        }
        // S17-13 wishlist full-sync page as OfflineFirstWishlistRepository.fetchAll requests it.
        val wl = api.service<WishlistService>()
        val page = safeApiCall({ wl.getWishlist(limit = 100) }) { it.toDomain() }
        out["S17-13.wishlistPage"] = buildJsonObject {
            put("result", result(page))
            (page as? DataResult.Success)?.data?.let { p -> put("changes", p.changes.size); put("nextCursor", p.nextCursor != null) }
        }
        // S17-14 community feed.
        val fp = api.service<FootprintsService>()
        val cf = safeApiCall({ fp.getCommunityFootprints(lat = lat, lon = lon, sort = CommunitySortDto.RECENT, limit = 100) }) { dto ->
            dto.toPage { it.toDomain() }
        }
        out["S17-14.community"] = buildJsonObject {
            put("result", result(cf))
            (cf as? DataResult.Success)?.data?.let { p -> put("items", p.items.size) }
        }
        // S17-21: API unreachable (closed port) and the same call against the live server.
        val dead = TestApi("http://127.0.0.1:9/", tokens).service<ExploreService>()
        val offline = safeApiCall({ dead.getExplore(lat = lat, lon = lon) }) { it.toDomain() }
        out["S17-21.connectionRefused"] = JsonPrimitive(result(offline))
        val unconfigured = TestApi(null, tokens).service<ExploreService>()
        out["S17-21.apiNotConfigured"] = JsonPrimitive(result(safeApiCall({ unconfigured.getExplore(lat = lat, lon = lon) }) { it.toDomain() }))
        // S17-22 continued: after logout-like revocation, a 401 maps to SessionExpired.
        val revoked = RealTokenSource("not-a-valid-token", null) { error("no refresh") }
        val revokedApi = TestApi(s.s("baseUrl"), revoked).service<ProfileService>()
        out["S17-22.invalidToken"] = buildJsonObject {
            put("result", result(safeApiCall({ revokedApi.getMe() }) { it.toDomain() }))
            put("revocations", revoked.revokeCount.get())
        }
        write()
    }

    private fun write() {
        val dir = File(System.getProperty("rova.audit.out")).also { it.mkdirs() }
        val label = session()["mode"]?.jsonPrimitive?.content ?: "unknown"
        File(dir, "g_live_stack_$label.json").writeText(
            kotlinx.serialization.json.Json { prettyPrint = true }.encodeToString(JsonObject.serializer(), JsonObject(out)),
        )
        // Fail loudly when a check that Android relies on does not hold (status recorded, not hidden).
        val failures = out.filterValues { it.toString().contains("Failure(Unknown") }
        check(failures.isEmpty()) { "mapping failures: ${failures.keys}" }
    }

    @Suppress("unused")
    private fun RovaError.short(): String = this::class.simpleName ?: "?"
}
