package com.rova.audit.e

import com.rova.core.model.CrowdCondition
import com.rova.core.model.displayState
import com.rova.core.network.RovaJson
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.errorFrom
import com.rova.core.network.call.toPage
import com.rova.core.network.contract.ServiceMethod
import com.rova.core.network.dto.AlertSubscriptionDto
import com.rova.core.network.dto.ApplicationDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.CommunitySummaryDto
import com.rova.core.network.dto.ConditionsResponseDto
import com.rova.core.network.dto.ContactInfoDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.DataExportDto
import com.rova.core.network.dto.DeleteAccountResultDto
import com.rova.core.network.dto.DestinationBoundaryDto
import com.rova.core.network.dto.DestinationDetailDto
import com.rova.core.network.dto.DestinationPageDto
import com.rova.core.network.dto.EntitlementsResponseDto
import com.rova.core.network.dto.ExploreResponseDto
import com.rova.core.network.dto.FootprintDto
import com.rova.core.network.dto.FootprintPageDto
import com.rova.core.network.dto.HeatmapResponseDto
import com.rova.core.network.dto.JwksDto
import com.rova.core.network.dto.LocalAwarenessFeedDto
import com.rova.core.network.dto.LocalAwarenessItemDto
import com.rova.core.network.dto.LocalAwarenessVotesDto
import com.rova.core.network.dto.MapRegionDetailDto
import com.rova.core.network.dto.MeDto
import com.rova.core.network.dto.NotificationPageDto
import com.rova.core.network.dto.NotificationPrefsDto
import com.rova.core.network.dto.PackageManifestDto
import com.rova.core.network.dto.PlansResponseDto
import com.rova.core.network.dto.PredictionResponseDto
import com.rova.core.network.dto.PreferencesDto
import com.rova.core.network.dto.QuietNearbyResponseDto
import com.rova.core.network.dto.ReactionCountsDto
import com.rova.core.network.dto.ReferralAppliedDto
import com.rova.core.network.dto.ReferralStatsDto
import com.rova.core.network.dto.RegionPageDto
import com.rova.core.network.dto.RewardsDto
import com.rova.core.network.dto.SearchResponseDto
import com.rova.core.network.dto.SignInResponseDto
import com.rova.core.network.dto.SupportCreatedDto
import com.rova.core.network.dto.TerrainManifestResponseDto
import com.rova.core.network.dto.TokenPairDto
import com.rova.core.network.dto.VerifyPurchaseResponseDto
import com.rova.core.network.dto.WishlistEntryDto
import com.rova.core.network.dto.WishlistPageDto
import com.rova.core.network.mapper.toContribution
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toHiddenGem
import com.rova.core.network.mapper.toWallet
import com.rova.core.network.mapper.withAttributions
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.int
import kotlinx.serialization.json.jsonArray
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.json.jsonPrimitive
import kotlinx.serialization.json.put
import kotlinx.serialization.serializer
import okhttp3.Protocol
import okhttp3.Request
import okhttp3.ResponseBody.Companion.toResponseBody
import org.junit.Assume.assumeTrue
import org.junit.Test
import retrofit2.Response
import java.time.Instant
import okhttp3.MediaType.Companion.toMediaType

/**
 * Real compatibility test (spec section 15): payloads produced by the actual backend models and FastAPI serializer
 * (TMP/E/backend_captures.json) are parsed with the actual Android DTOs and RovaJson configuration, then the
 * production mappers run. Error bodies go through the production `errorFrom` mapping.
 */
class BackendPayloadDecodeTest {
    private val json = RovaJson.instance
    private val isoLike = Regex("^\\d{4}-\\d{2}-\\d{2}T\\d{2}:\\d{2}")

    @Test
    fun decodeEveryCapturedBackendResponse() {
        val files = AuditSupport.captureFiles
        assumeTrue("no captures file", files.isNotEmpty())
        // Investigation C: the same Android DTOs (main 63bcb0e) decode the captures of every backend ref.
        files.forEach { (label, file) -> decodeCaptures(label, file) }
    }

    /**
     * Investigation C (Baseline B): the bytes and headers a backend ref really sent (gzip, ETag, Cache-Control, 304;
     * test_c_wire_capture.py) are served by MockWebServer to the production OkHttp stack (TestApi = RovaHttpClients
     * base + api clients), which negotiates gzip itself; the body the app sees is decoded with RovaJson and the
     * production mappers. The detail operation also goes through the real Retrofit ExploreService and safeApiCall.
     */
    @Test
    fun replayWireCapturesThroughProductionOkHttp() {
        val files = AuditSupport.wireFiles
        assumeTrue("no wire captures", files.isNotEmpty())
        files.forEach { (label, file) -> replayWire(label, file) }
    }

    private fun replayWire(label: String, file: java.io.File) {
        val root = json.parseToJsonElement(file.readText()).jsonObject
        val capturedAt = Instant.parse(root["capturedAtUtc"]!!.jsonPrimitive.content.replace("+00:00", "Z"))
        val byKey = ServiceMethod.all.associateBy { "${it.httpMethod.uppercase()} ${it.path}" }
        val results = root["captures"]!!.jsonArray.map { it.jsonObject }.map { cap ->
            val op = cap["op"]!!.jsonPrimitive.content
            val status = cap["status"]!!.jsonPrimitive.int
            val headers = cap["headers"]!!.jsonObject
            val raw = java.util.Base64.getDecoder().decode(cap["rawBodyBase64"]!!.jsonPrimitive.content)
            val sm = byKey[op]
            val server = mockwebserver3.MockWebServer()
            server.start()
            try {
                fun enqueue() {
                    val hb = okhttp3.Headers.Builder()
                    headers.forEach { (k, v) -> if (k != "content-length") hb.add(k, v.jsonPrimitive.content) }
                    server.enqueue(
                        mockwebserver3.MockResponse.Builder().code(status).headers(hb.build())
                            .body(okio.Buffer().write(raw)).build(),
                    )
                }
                enqueue()
                val api = com.rova.core.network.testing.TestApi(
                    server.url("/").toString(),
                    com.rova.core.network.testing.FakeTokenSource(initialToken = "AUDIT_ACCESS_TOKEN"),
                )
                val path = op.substringAfter(' ').replace("{destination_id}", AuditSupport.Ids.D1)
                val resp = api.api.newCall(Request.Builder().url(server.url(path)).build()).execute()
                val recorded = server.takeRequest()
                val text = resp.body.string()
                buildJsonObject {
                    put("label", label)
                    put("op", op)
                    put("note", cap["note"]?.jsonPrimitive?.contentOrNull.orEmpty())
                    put("status", status)
                    put("requestAcceptEncoding", recorded.headers["Accept-Encoding"] ?: "")
                    put("wireContentEncoding", headers["content-encoding"]?.jsonPrimitive?.content ?: "")
                    put("wireEtag", headers["etag"]?.jsonPrimitive?.content ?: "")
                    put("wireCacheControl", headers["cache-control"]?.jsonPrimitive?.content ?: "")
                    put("contentEncodingSeenByApp", resp.header("Content-Encoding") ?: "")
                    put("wireBytes", raw.size)
                    put("bodyCharsSeenByApp", text.length)
                    when {
                        sm == null -> put("outcome", "NO_ANDROID_OPERATION")
                        status in 200..299 -> decodeSuccess(this, sm, status, json.parseToJsonElement(text), capturedAt)
                        else -> {
                            put("outcome", "NON_2XX")
                            val error = errorFrom(Response.error<Any>(text.toResponseBody("application/json".toMediaType()), resp), json, capturedAt)
                            put("rovaError", error.toString().replace(Regex("requestId=[0-9a-f]{32}"), "requestId=<id>"))
                        }
                    }
                    if (op == "GET /api/v1/destinations/{destination_id}") {
                        enqueue()
                        val viaRetrofit = kotlinx.coroutines.runBlocking {
                            com.rova.core.network.call.safeApiCall({
                                api.service<com.rova.core.network.service.ExploreService>().getDestination(AuditSupport.Ids.D1)
                            }) { it.toDomain() }
                        }
                        put("productionRetrofitSafeApiCall", viaRetrofit.toString().take(160).replace(Regex("requestId=[0-9a-f]{32}"), "requestId=<id>"))
                    }
                }
            } finally {
                server.close()
            }
        }
        AuditSupport.write("wire_replay_$label.json", JsonArray(results))
    }

    private fun decodeCaptures(label: String, file: java.io.File) {
        val root = json.parseToJsonElement(file.readText()).jsonObject
        val capturedAt = Instant.parse(root["capturedAtUtc"]!!.jsonPrimitive.content.replace("+00:00", "Z"))
        val byKey = ServiceMethod.all.associateBy { "${it.httpMethod.uppercase()} ${it.path}" }
        val results = root["captures"]!!.jsonArray.map { it.jsonObject }.map { cap ->
            val op = cap["op"]!!.jsonPrimitive.content
            val status = cap["status"]!!.jsonPrimitive.int
            val note = cap["note"]?.jsonPrimitive?.contentOrNull.orEmpty()
            val body = cap["response"]
            val headers = cap["headers"]?.jsonObject.orEmpty()
            val sm = byKey[op]
            buildJsonObject {
                put("op", op)
                put("note", note)
                put("status", status)
                put("androidOperation", sm?.name ?: "")
                when {
                    sm == null -> put("outcome", "NO_ANDROID_OPERATION")
                    status in 200..299 -> decodeSuccess(this, sm, status, body, capturedAt)
                    status == 304 -> put("outcome", "NOT_MODIFIED_HANDLED_BY_CONSUMER")
                    else -> {
                        val text = if (body == null || body is JsonNull) "" else body.toString()
                        val raw = okhttp3.Response.Builder()
                            .request(Request.Builder().url("http://test$op".substringAfter(" ").let { "http://test/" }).build())
                            .protocol(Protocol.HTTP_1_1).code(status).message("audit")
                            .apply { headers.forEach { (k, v) -> header(k, v.jsonPrimitive.content) } }
                            .build()
                        val resp = Response.error<Any>(text.toResponseBody("application/json".toMediaType()), raw)
                        val error = errorFrom(resp, json, capturedAt)
                        put("outcome", "ERROR_MAPPED")
                        put("rovaError", error.toString().replace(Regex("requestId=[0-9a-f]{32}"), "requestId=<id>"))
                        put("errorType", error::class.simpleName ?: "")
                    }
                }
            }
        }
        AuditSupport.write("decode_results_$label.json", JsonArray(results))
    }

    private fun decodeSuccess(
        out: kotlinx.serialization.json.JsonObjectBuilder,
        sm: ServiceMethod,
        status: Int,
        body: JsonElement?,
        now: Instant,
    ) {
        val type = sm.responseType
        if (type.typeName == "kotlin.Unit") {
            out.put("outcome", if (body == null || body is JsonNull) "NO_CONTENT_OK" else "UNIT_BUT_BODY_PRESENT")
            return
        }
        if (type.typeName == "okhttp3.ResponseBody") {
            out.put("outcome", "BINARY_OK")
            return
        }
        if (body == null || body is JsonNull || (body is JsonPrimitive && body.isString)) {
            out.put("outcome", "EXPECTED_JSON_BUT_NONE")
            out.put("detail", body?.toString() ?: "null")
            return
        }
        val badTimestamps = mutableListOf<String>()
        val urls = mutableListOf<String>()
        walk(body, "$") { path, value ->
            if (isoLike.containsMatchIn(value) && Timestamps.parseOrNull(value) == null) badTimestamps += "$path=$value"
            if (path.endsWith("url") || path.endsWith("_url") || path.endsWith(".url")) urls += "$path=${value.take(80)}"
        }
        out.put("unparseableTimestamps", JsonArray(badTimestamps.map(::JsonPrimitive)))
        out.put("urlSamples", JsonArray(urls.take(6).map(::JsonPrimitive)))
        val dto = runCatching { json.decodeFromJsonElement(serializer(type), body) }
        if (dto.isFailure) {
            out.put("outcome", "DECODE_FAILED")
            out.put("detail", "${dto.exceptionOrNull()!!::class.simpleName}: ${dto.exceptionOrNull()!!.message?.take(400)}")
            return
        }
        val mapped = runCatching { mapToDomain(dto.getOrNull(), now) }
        if (mapped.isFailure) {
            val e = mapped.exceptionOrNull()!!
            out.put("outcome", if (e is ContractMappingException) "MAPPER_REFUSED" else "MAPPING_FAILED")
            out.put("detail", "${e::class.simpleName}: ${e.message?.take(400)}")
            return
        }
        out.put("outcome", "DECODED_AND_MAPPED")
        out.put("domainSummary", mapped.getOrNull() ?: JsonNull)
    }

    private fun walk(e: JsonElement, path: String, visit: (String, String) -> Unit) {
        when (e) {
            is JsonObject -> e.forEach { (k, v) -> walk(v, "$path.$k", visit) }
            is JsonArray -> e.forEachIndexed { i, v -> walk(v, "$path[$i]", visit) }
            is JsonPrimitive -> if (e.isString) visit(path, e.content)
            JsonNull -> Unit
        }
    }

    private fun crowd(c0: CrowdCondition?, now: Instant): JsonElement = if (c0 == null) JsonPrimitive("domain crowd null") else buildJsonObject {
        val c: CrowdCondition = c0
        put("destinationId", c.destinationId ?: "")
        put("classification", c.classification.name)
        put("level", c.level.name)
        put("basis", c.basis?.name ?: "")
        put("source", c.source?.name ?: "")
        put("reason", c.unavailableReason ?: "")
        put("estimatedVisitors", c.estimatedVisitors?.toString() ?: "")
        put("relativeBusyness", c.relativeBusyness?.toString() ?: "")
        put("typical", c.typical?.let { "${it.level}/${it.relativeBusyness}" } ?: "")
        put("validUntil", c.validUntil?.toString() ?: "")
        put("displayState", c.displayState(now).toString())
        put("displayStateAfterValidUntil", c.validUntil?.let { c.displayState(it.plusSeconds(1)).toString() } ?: "n/a (valid_until null)")
        put("displayStateTwoHoursLater", c.displayState(now.plusSeconds(7200)).toString())
    }

    /** Runs the production mapper (same dispatch as the repository's ResponseDecodingTest) and summarises it. */
    private fun mapToDomain(dto: Any?, now: Instant): JsonElement {
        fun s(v: Any?) = JsonPrimitive(v?.let { it::class.simpleName } ?: "null")
        return when (dto) {
            is SignInResponseDto -> s(dto.user.toDomain())
            is TokenPairDto, is Unit, null -> s(dto)
            is MeDto -> s(dto.toDomain())
            is PreferencesDto -> s(dto.toDomain())
            is DataExportDto -> s(dto.toDomain())
            is DeleteAccountResultDto -> s(dto.toDomain())
            is ExploreResponseDto -> {
                val f = dto.toDomain()
                buildJsonObject {
                    put("sections", f.sections.size)
                    put("items", f.sections.sumOf { it.items.size })
                    put("availability", JsonArray(f.sections.map { JsonPrimitive("${it.key}:${it.availability.status}:${it.availability.reason}") }))
                    put("hiddenGemsAccess", f.hiddenGemsAccess.name)
                    put("crowd", JsonArray(f.sections.flatMap { it.items }.map { crowd(it.crowd, now) }))
                }
            }
            is DestinationPageDto -> {
                val page = dto.toPage { it.toDomain() }.withAttributions(dto.attributions)
                dto.items.map { it.toHiddenGem() }
                buildJsonObject {
                    put("items", page.items.size)
                    put("nextCursor", page.nextCursor != null)
                    put("photos", page.items.count { it.coverPhoto != null })
                    put("crowd", JsonArray(page.items.map { crowd(it.crowd, now) }))
                }
            }
            is DestinationDetailDto -> {
                val d = dto.toDomain()
                buildJsonObject {
                    put("photos", d.photos.size)
                    put("openingHoursVerified", d.openingHours?.verified ?: false)
                    put("openNow", d.openingHours?.openNow?.toString() ?: "null")
                    put("isWishlisted", d.isWishlisted)
                    put("navigation", d.navigation != null)
                    put("crowd", crowd(d.crowd, now))
                }
            }
            is SearchResponseDto -> {
                val p = dto.toPage { it.toDomainOrNull() }.withAttributions(dto.attributions)
                buildJsonObject { put("items", p.items.size); put("dropped", dto.items.size - p.items.size) }
            }
            is DestinationBoundaryDto -> { dto.attribution.toDomain(); s(dto.boundary.type.toDomain()) }
            is LocalAwarenessFeedDto -> { val f = dto.toDomain(); buildJsonObject { put("items", dto.items.size); put("mapped", f::class.simpleName) } }
            is LocalAwarenessItemDto -> s(dto.toDomainOrNull())
            is LocalAwarenessVotesDto -> s(dto.toDomain())
            is ConditionsResponseDto -> {
                val m = dto.toDomain(dto.items.map { it.destinationId })
                JsonArray(m.values.map { crowd(it, now) })
            }
            is HeatmapResponseDto -> buildJsonObject { put("cells", dto.toDomain().size); put("providerCells", dto.providerCells.size) }
            is PredictionResponseDto -> { val f = dto.toDomain(); buildJsonObject { put("available", f.available); put("windows", f.windows.size); put("reason", f.unavailableReason ?: "") } }
            is QuietNearbyResponseDto -> {
                val r = dto.toDomain()
                buildJsonObject {
                    put("availability", r.availability.name)
                    put("alternatives", r.alternatives.size)
                    put("alternativesWithPhotoUrl", dto.alternatives.count { it.primaryPhotoUrl != null })
                    put("alternativesWithCreditedPhoto", r.alternatives.count { it.destination.coverPhoto?.let { p -> p.credit != null || !p.attribution.isNullOrBlank() } == true })
                    put("verification", JsonArray(r.alternatives.map { JsonPrimitive(it.verification.name) }))
                    put("originCrowd", r.originCrowd?.let { crowd(it, now) } ?: JsonNull)
                    put("alternativeCrowd", JsonArray(r.alternatives.map { crowd(it.destination.crowd, now) }))
                }
            }
            is AlertSubscriptionDto -> s(dto.toDomainOrNull())
            is RegionPageDto -> s(dto.toPage { it.toDomain() })
            is MapRegionDetailDto -> s(dto.toDomain())
            is PackageManifestDto -> s(dto.toDomain())
            is TerrainManifestResponseDto -> s(dto.toDomain())
            is WishlistPageDto -> { val w = dto.toDomain(); buildJsonObject { put("items", dto.items.size); put("tombstones", dto.items.count { !it.saved }); put("mapped", w::class.simpleName) } }
            is WishlistEntryDto -> s(dto.toDomain())
            is FootprintDto -> s(dto.toDomain())
            is FootprintPageDto -> s(dto.toPage { it.toDomain() })
            is CommunityFootprintPageDto -> s(dto.toPage { it.toDomain() })
            is CommunitySummaryDto -> s(dto.toDomain())
            is ReactionCountsDto -> s(dto.toDomain())
            is NotificationPageDto -> s(dto.toPage { it.toDomain() })
            is NotificationPrefsDto -> s(dto.toDomain())
            is ContactInfoDto -> s(dto.toDomain())
            is SupportCreatedDto -> s(dto.toDomain())
            is PlansResponseDto -> s(dto.toDomainOrNull())
            is EntitlementsResponseDto -> s(dto.toDomain())
            is JwksDto -> s(dto.toDomain())
            is com.rova.core.network.dto.EnvironmentInfoDto -> s(dto.toDomain())
            is com.rova.core.network.dto.MediaOutDto -> s(dto.toDomain())
            is VerifyPurchaseResponseDto -> s(dto.toDomain())
            is CreatorMeDto -> s(dto.toDomain())
            is ApplicationDto -> s(dto.toDomain())
            is ReferralAppliedDto -> s(dto.toDomain())
            is ReferralStatsDto -> s(dto.toDomain())
            is com.rova.core.network.dto.LocationAuthorizationDto -> s(dto.toContribution())
            is com.rova.core.network.dto.RewardCatalogueDto -> buildJsonObject { put("items", dto.items.size); put("history", dto.history.size) }
            is RewardsDto -> { dto.toDomain(); s(dto.toWallet()) }
            is com.rova.core.network.dto.GeofenceCellResponseDto -> JsonPrimitive("cell=${dto.cell.isNotBlank()}")
            is com.rova.core.network.dto.PresenceEventResultDto -> JsonPrimitive("serverTime=${dto.serverTime.isNotBlank()}")
            is com.rova.core.network.dto.CommunityPresenceDto -> s(dto.toDomainOrNull())
            is com.rova.core.network.dto.TypicalWeekResponseDto -> buildJsonObject { put("status", dto.status.name); put("days", dto.days.size) }
            is List<*> -> JsonArray(dto.map { mapToDomain(it, now) })
            else -> error("No mapper exercised for ${dto::class.simpleName}")
        }
    }
}
