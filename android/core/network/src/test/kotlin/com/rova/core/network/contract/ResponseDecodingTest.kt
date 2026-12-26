package com.rova.core.network.contract

import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdLevel
import com.rova.core.network.RovaJson
import com.rova.core.network.call.ContractMappingException
import com.rova.core.network.call.toPage
import com.rova.core.network.dto.AlertSubscriptionDto
import com.rova.core.network.dto.ApplicationDto
import com.rova.core.network.dto.CommunityFootprintPageDto
import com.rova.core.network.dto.CommunitySummaryDto
import com.rova.core.network.dto.ConditionsResponseDto
import com.rova.core.network.dto.ContactInfoDto
import com.rova.core.network.dto.CreatorMeDto
import com.rova.core.network.dto.CrowdConditionDto
import com.rova.core.network.dto.CrowdStatusDto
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
import com.rova.core.network.mapper.toContribution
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
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDomainOrNull
import com.rova.core.network.mapper.toHiddenGem
import com.rova.core.network.mapper.toWallet
import com.rova.core.network.mapper.withAttributions
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.jsonObject
import kotlinx.serialization.serializer
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import java.lang.reflect.Type

/**
 * Decodes response bodies into the DTOs and maps them to the domain:
 * - every `example`/`examples` the contract contains (0.2.0 contains none; new ones are picked up),
 * - a FULL and a MINIMAL schema-generated instance for every app-facing JSON response,
 * - a FULL and a MINIMAL instance of every request schema (round trip through the request DTO).
 */
@OptIn(ExperimentalSerializationApi::class)
class ResponseDecodingTest {
    private val contract = ContractDocument.instance
    private val samples = SchemaSamples(contract)
    private val json = RovaJson.instance

    @Test
    fun everyContractExampleDecodes() {
        val problems = mutableListOf<String>()
        var decoded = 0
        ServiceMethod.all.forEach { sm ->
            val op = contract.operation(sm.httpMethod, sm.path) ?: return@forEach
            val media = contract.successResponse(op)?.second?.let { contract.jsonContent(it) } ?: return@forEach
            examplesOf(media).forEach { example ->
                runCatching { decode(sm.responseType, toJson(example)) }
                    .onSuccess { decoded++ }
                    .onFailure { problems += "$sm example: ${it.message}" }
            }
        }
        // Schema-level examples of DTO schemas are decoded too.
        contract.schemas.forEach { (name, schema) ->
            examplesOf(schema).forEach { example ->
                val type = SCHEMA_DTOS[name] ?: return@forEach
                runCatching { decode(type, toJson(example)) }.onSuccess { decoded++ }.onFailure { problems += "$name example: ${it.message}" }
            }
        }
        println("Contract ${contract.version}: decoded $decoded response example(s).")
        assertTrue(problems.joinToString("\n"), problems.isEmpty())
    }

    @Test
    fun everyResponseSchemaDecodesAndMaps() {
        val problems = mutableListOf<String>()
        val refusedMinimal = mutableListOf<String>()
        var count = 0
        var jsonOperations = 0
        ServiceMethod.all.forEach { sm ->
            val op = contract.operation(sm.httpMethod, sm.path) ?: return@forEach
            val media = contract.successResponse(op)?.second?.let { contract.jsonContent(it) } ?: return@forEach
            jsonOperations++
            val schema = media.node("schema")
            SchemaSamples.Mode.entries.forEach { mode ->
                val sample = samples.sample(schema, mode)
                val dto = runCatching { decode(sm.responseType, sample) }
                    .onFailure { problems += "$sm $mode: decoding failed: ${it::class.simpleName}: ${it.message}" }
                    .getOrNull() ?: return@forEach
                count++
                runCatching { mapToDomain(dto) }.onFailure { failure ->
                    // A MINIMAL sample may be schema-valid but unusable (e.g. a manifest with no files);
                    // the mapper must then refuse it explicitly, never crash differently.
                    val refused = failure is ContractMappingException && mode == SchemaSamples.Mode.MINIMAL
                    if (refused) refusedMinimal += "$sm: ${failure.message}" else problems += "$sm $mode: mapping failed: $failure"
                }
            }
        }
        println("Decoded $count generated responses; mappers refused ${refusedMinimal.size} minimal sample(s): $refusedMinimal")
        assertTrue("Response decoding problems:\n" + problems.joinToString("\n"), problems.isEmpty())
        assertEquals("JSON response operations in 0.9.0", 65, jsonOperations)
        assertEquals("decoded responses (2 per JSON response operation)", 2 * jsonOperations, count)
    }

    @Test
    fun everyRequestSchemaRoundTripsThroughItsDto() {
        val problems = mutableListOf<String>()
        ServiceMethod.all.forEach { sm ->
            val op = contract.operation(sm.httpMethod, sm.path) ?: return@forEach
            val bodyType = sm.bodyType ?: return@forEach
            val schemaName = contract.schemaRefName(contract.requestBodyMedia(op)) ?: return@forEach
            val schema = contract.schemas.getValue(schemaName)
            val properties = schema.properties().keys
            val required = schema.strings("required").toSet()
            SchemaSamples.Mode.entries.forEach { mode ->
                runCatching {
                    val serializer = serializer(bodyType)
                    val dto = json.decodeFromJsonElement(serializer, samples.sample(schema, mode))
                    val encoded = json.encodeToJsonElement(serializer, dto).jsonObject
                    (encoded.keys - properties).forEach { problems += "$sm $mode: sends unknown property '$it'" }
                    (required - encoded.keys).forEach { problems += "$sm $mode: does not send required '$it'" }
                    if (json.decodeFromJsonElement(serializer, encoded) != dto) problems += "$sm $mode: round trip changed the DTO"
                }.onFailure { problems += "$sm $mode: ${it::class.simpleName}: ${it.message}" }
            }
        }
        assertTrue("Request DTO problems:\n" + problems.joinToString("\n"), problems.isEmpty())
    }

    @Test
    fun unknownEnumValuesDecodeSafely() {
        val body = """
            {"destination_id":"d1","status":"surging","level":"extreme","basis":"satellite","estimated_visitors":null,
             "confidence":"certain","reason":null,"as_of":null,"valid_until":null}
        """.trimIndent()
        val dto = json.decodeFromString(CrowdConditionDto.serializer(), body)
        assertEquals(CrowdStatusDto.UNKNOWN, dto.status)
        val domain = dto.toDomain()
        assertEquals(CrowdClassification.UNAVAILABLE, domain.classification)
        assertEquals(CrowdLevel.UNKNOWN, domain.level)
        assertNull(domain.confidence)
        assertNull(domain.occupancyPercent)
    }

    @Test
    fun unknownPropertiesAreIgnored() {
        val body = """{"code":"x","min_dwell_seconds":240,"heartbeat_interval_seconds":1800,"fresh_window_seconds":1800,
            "expiry_grace_seconds":900,"queue_expiry_seconds":1800,"observation_bucket_seconds":300,"max_accuracy_m":50}"""
        val expected = com.rova.core.network.dto.PresencePolicyDto(240, 1800, 1800, 900, 1800, 300, 50)
        assertEquals(expected, json.decodeFromString(com.rova.core.network.dto.PresencePolicyDto.serializer(), body))
    }

    private fun decode(type: Type, element: JsonElement): Any? = json.decodeFromJsonElement(serializer(type), element)

    private fun examplesOf(node: Node): List<Any?> {
        val list = mutableListOf<Any?>()
        if (node.containsKey("example")) list += node["example"]
        (node["examples"] as? Map<*, *>)?.values?.forEach { (it as? Map<*, *>)?.get("value")?.let(list::add) }
        (node["examples"] as? List<*>)?.let(list::addAll)
        return list
    }

    private fun toJson(value: Any?): JsonElement = json.parseToJsonElement(toJsonText(value))

    /** YAML-parsed example (maps, lists, scalars) to JSON text. */
    private fun toJsonText(value: Any?): String = when (value) {
        null -> "null"
        is String -> JsonPrimitive(value).toString()
        is Number, is Boolean -> value.toString()
        is Map<*, *> -> value.entries.joinToString(",", "{", "}") { (k, v) -> "${toJsonText(k.toString())}:${toJsonText(v)}" }
        is List<*> -> value.joinToString(",", "[", "]") { toJsonText(it) }
        else -> toJsonText(value.toString())
    }

    /** Runs the production mapper for each response DTO; throws if mapping fails. */
    private fun mapToDomain(dto: Any?) {
        when (dto) {
            is SignInResponseDto -> dto.user.toDomain()
            is TokenPairDto, is Unit, null -> Unit
            is MeDto -> dto.toDomain()
            is PreferencesDto -> dto.toDomain()
            is DataExportDto -> dto.toDomain()
            is DeleteAccountResultDto -> dto.toDomain()
            is ExploreResponseDto -> dto.toDomain()
            is DestinationPageDto -> {
                dto.toPage { it.toDomain() }.withAttributions(dto.attributions)
                dto.items.map { it.toHiddenGem() }
            }
            is DestinationDetailDto -> dto.toDomain()
            is SearchResponseDto -> dto.toPage { it.toDomainOrNull() }.withAttributions(dto.attributions)
            // No domain model or screen uses boundaries yet (0.5.0); check the fields a consumer must read.
            is DestinationBoundaryDto -> {
                dto.attribution.toDomain()
                dto.boundary.type.toDomain()
            }
            is LocalAwarenessFeedDto -> dto.toDomain()
            is LocalAwarenessItemDto -> dto.toDomainOrNull()
            is LocalAwarenessVotesDto -> dto.toDomain()
            is ConditionsResponseDto -> dto.toDomain(listOf("requested-id"))
            is HeatmapResponseDto -> dto.toDomain()
            is PredictionResponseDto -> dto.toDomain()
            is QuietNearbyResponseDto -> dto.toDomain()
            is AlertSubscriptionDto -> dto.toDomainOrNull()
            is RegionPageDto -> dto.toPage { it.toDomain() }
            is MapRegionDetailDto -> dto.toDomain()
            is PackageManifestDto -> dto.toDomain()
            is TerrainManifestResponseDto -> dto.toDomain()
            is WishlistPageDto -> dto.toDomain()
            is WishlistEntryDto -> dto.toDomain()
            is FootprintDto -> dto.toDomain()
            is FootprintPageDto -> dto.toPage { it.toDomain() }
            is CommunityFootprintPageDto -> dto.toPage { it.toDomain() }
            is CommunitySummaryDto -> dto.toDomain()
            is ReactionCountsDto -> dto.toDomain()
            is NotificationPageDto -> dto.toPage { it.toDomain() }
            is NotificationPrefsDto -> dto.toDomain()
            is ContactInfoDto -> dto.toDomain()
            is SupportCreatedDto -> dto.toDomain()
            is PlansResponseDto -> dto.toDomainOrNull()
            is EntitlementsResponseDto -> dto.toDomain()
            is JwksDto -> dto.toDomain()
            is com.rova.core.network.dto.EnvironmentInfoDto -> dto.toDomain()
            is com.rova.core.network.dto.MediaOutDto -> dto.toDomain()
            is VerifyPurchaseResponseDto -> dto.toDomain()
            is CreatorMeDto -> dto.toDomain()
            is ApplicationDto -> dto.toDomain()
            is ReferralAppliedDto -> dto.toDomain()
            is ReferralStatsDto -> dto.toDomain()
            is com.rova.core.network.dto.LocationAuthorizationDto -> dto.toContribution()
            is com.rova.core.network.dto.RewardCatalogueDto -> {
                check(dto.items.all { it.code.isNotBlank() && it.title.isNotBlank() })
                check(dto.history.all { it.id.isNotBlank() && it.status.isNotBlank() })
            }
            is RewardsDto -> {
                dto.toDomain()
                dto.toWallet()
            }
            // Venue presence DTOs are consumed directly by :core:data; there is no domain mapper.
            is com.rova.core.network.dto.GeofenceCellResponseDto -> check(dto.cell.isNotBlank())
            is com.rova.core.network.dto.PresenceEventResultDto -> check(dto.serverTime.isNotBlank())
            is com.rova.core.network.dto.CommunityPresenceDto -> check(dto.destinationId.isNotBlank())
            // BestTime typical week: no domain mapper until a screen uses it.
            is com.rova.core.network.dto.TypicalWeekResponseDto -> check(dto.destinationId.isNotBlank())
            is List<*> -> dto.forEach(::mapToDomain)
            else -> error("No mapper exercised for ${dto::class.simpleName}")
        }
    }

    private companion object {
        val SCHEMA_DTOS: Map<String, Type> = mapOf(
            "CrowdCondition" to CrowdConditionDto::class.java,
            "DestinationSummary" to com.rova.core.network.dto.DestinationSummaryDto::class.java,
        )
    }
}
