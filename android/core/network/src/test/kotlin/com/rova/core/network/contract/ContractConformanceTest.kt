package com.rova.core.network.contract

import com.rova.core.network.contract.DescriptorChecker.Companion.cleanName
import com.rova.core.network.http.RovaHeaders
import com.rova.core.network.service.AuthService
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.descriptors.StructureKind
import kotlinx.serialization.serializer
import okhttp3.ResponseBody
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.lang.reflect.ParameterizedType
import java.lang.reflect.Type

/**
 * Conformance of the hand-written typed client with the pinned contract (ADR-A008, ADR-A203).
 * Every check collects all problems and fails with the full list.
 */
@OptIn(ExperimentalSerializationApi::class)
class ContractConformanceTest {
    private val contract = ContractDocument.instance
    private val methods = ServiceMethod.all

    /** Transport headers the client may send although the operation does not declare them. */
    private val transportHeaders = mapOf(
        "downloadMapFile" to setOf(RovaHeaders.RANGE),
        "setLocationAuthorization" to setOf(RovaHeaders.AUTHORIZATION),
    )

    @Test
    fun pinnedContractIsCanonical060() {
        assertEquals("0.10.0", contract.version)
        assertEquals(contract.version, contract.pinnedVersion)
        assertTrue(contract.sourceFile.path.replace('\\', '/').endsWith("contracts/openapi.yaml"))
    }

    @Test
    fun everyRetrofitMethodExistsInTheContract() {
        val problems = mutableListOf<String>()
        methods.forEach { sm ->
            val op = contract.operation(sm.httpMethod, sm.path)
            if (op == null) {
                problems += "$sm: no ${sm.httpMethod.uppercase()} ${sm.path} in the contract"
                return@forEach
            }
            if (!op.isAppFacing) problems += "$sm: $op is outside the app-facing scope"
            if (sm.name != op.id) problems += "$sm: method name should be the operationId '${op.id}'"

            val params = contract.parameters(op)
            fun names(location: String) = params.filter { it["in"] == location }.map { it["name"].toString() }.toSet()
            val contractPath = names("path")
            val contractQuery = names("query")
            val contractHeaders = names("header")

            if (sm.pathParams.toSet() != contractPath) problems += "$sm: path params ${sm.pathParams} != contract $contractPath"
            (sm.queryParams.toSet() - contractQuery).forEach { problems += "$sm: query '$it' is not in the contract" }
            (contractQuery - sm.queryParams.toSet()).forEach { problems += "$sm: contract query '$it' has no Retrofit parameter" }
            val allowedHeaders = contractHeaders + transportHeaders[sm.name].orEmpty()
            (sm.headerParams.toSet() - allowedHeaders).forEach { problems += "$sm: header '$it' is not declared by the contract" }
            (contractHeaders - sm.headerParams.toSet()).forEach { problems += "$sm: contract header '$it' has no Retrofit parameter" }

            val declaresIdempotency = RovaHeaders.IDEMPOTENCY_KEY in contractHeaders
            if (declaresIdempotency != sm.isIdempotent) {
                problems += "$sm: @Idempotent=${sm.isIdempotent} but the contract declares Idempotency-Key=$declaresIdempotency"
            }
            val onAuthClient = sm.service == AuthService::class.java
            if (onAuthClient && op.usesBearer) problems += "$sm: needs a bearer token but is on the auth client"
            if (!onAuthClient && op.path.startsWith("/api/v1/auth/") && !op.usesBearer) {
                problems += "$sm: public auth operation must use AuthService (no authenticator)"
            }
        }
        val duplicates = methods.groupBy { it.httpMethod to it.path }.filterValues { it.size > 1 }
        duplicates.forEach { (key, list) -> problems += "Operation $key mapped more than once: $list" }
        assertNoProblems("Retrofit methods vs contract", problems)
    }

    @Test
    fun everyAppFacingOperationHasARetrofitMethod() {
        val implemented = methods.map { it.httpMethod to it.path }.toSet()
        val missing = contract.appFacingOperations.filter { (it.method to it.path) !in implemented }
        assertTrue(
            "App-facing contract operations without a Retrofit method:\n" + missing.joinToString("\n") { " - $it (${it.id})" },
            missing.isEmpty(),
        )
        assertEquals("app-facing operations in 0.9.0", 78, contract.appFacingOperations.size)
        assertEquals("Retrofit methods", contract.appFacingOperations.size, methods.size)
    }

    @Test
    fun requestAndResponseDtosMatchTheirSchemas() {
        val checker = DescriptorChecker(contract)
        methods.forEach { sm ->
            val op = contract.operation(sm.httpMethod, sm.path) ?: return@forEach

            val requestSchema = contract.requestBodyMedia(op)?.let { contract.schemaRefName(it) }
            val bodyType = sm.bodyType
            when {
                requestSchema == null && bodyType != null -> checker.problems += "$sm: @Body but the operation has no JSON body"
                requestSchema != null && bodyType == null -> checker.problems += "$sm: the operation requires a $requestSchema body"
                requestSchema != null && bodyType != null ->
                    checker.checkTopLevel(serializer(bodyType).descriptor, requestSchema, "$sm request")
            }

            val (code, response) = contract.successResponse(op) ?: run {
                checker.problems += "$sm: no 2xx response in the contract"
                return@forEach
            }
            val media = contract.jsonContent(response)
            val responseType = sm.responseType
            when {
                media == null && (response["content"] as? Map<*, *>)?.keys?.any { it == "application/octet-stream" || it.toString().startsWith("image/") } == true ->
                    if (responseType != ResponseBody::class.java) checker.problems += "$sm: binary $code response must be ResponseBody"
                media == null ->
                    if (responseType != Unit::class.java) checker.problems += "$sm: $code has no body, so the type must be Unit"
                else -> checkResponseType(checker, sm, responseType, SchemaShape.of(media.node("schema")))
            }
        }
        assertNoProblems("DTOs vs schemas", checker.problems)

        // Every schema an app-facing operation uses (including the error envelopes) has a DTO.
        val usedMedia = contract.appFacingOperations.flatMap { op ->
            listOfNotNull(
                contract.requestBodyMedia(op),
                contract.successResponse(op)?.second?.let { contract.jsonContent(it) },
            )
        }
        val reachable = contract.referencedSchemas(usedMedia)
        val errorSchemas = contract.referencedSchemas(contract.appFacingOperations.map { it.node["responses"] })
        val needed = reachable + errorSchemas
        ErrorDtos.descriptors.forEach { (schema, descriptor) -> checker.checkTopLevel(descriptor, schema, "error body") }
        val missing = needed - checker.checkedSchemas
        assertNoProblems("DTOs vs schemas (error bodies)", checker.problems)
        assertTrue("Schemas without a DTO: $missing", missing.isEmpty())
    }

    private fun checkResponseType(checker: DescriptorChecker, sm: ServiceMethod, type: Type, shape: SchemaShape) {
        val descriptor = serializer(type).descriptor
        val ref = shape.ref
        val itemRef = shape.items?.ref
        when {
            ref != null -> checker.checkTopLevel(descriptor, ref, "$sm response")
            "array" in shape.types && itemRef != null -> {
                if (descriptor.kind != StructureKind.LIST || (type as? ParameterizedType)?.rawType != List::class.java) {
                    checker.problems += "$sm: response must be List<$itemRef>"
                } else {
                    checker.checkTopLevel(descriptor.getElementDescriptor(0), itemRef, "$sm response item")
                }
            }
            else -> checker.problems += "$sm: unsupported response schema ${shape.node}"
        }
        if (descriptor.cleanName() == "kotlin.Unit") checker.problems += "$sm: response has a body but the type is Unit"
    }

    private fun assertNoProblems(title: String, problems: List<String>) {
        assertTrue("$title, ${problems.size} problem(s):\n" + problems.joinToString("\n") { " - $it" }, problems.isEmpty())
    }
}

/** Error envelopes are decoded by safeApiCall, not by a service method. */
object ErrorDtos {
    @OptIn(ExperimentalSerializationApi::class)
    val descriptors = listOf(
        "ErrorResponse" to com.rova.core.network.dto.ErrorResponseDto.serializer().descriptor,
        "HTTPValidationError" to com.rova.core.network.dto.HttpValidationErrorDto.serializer().descriptor,
    )
}

/** Schema name referenced by a media type (`schema: {$ref: '#/components/schemas/X'}`). */
fun ContractDocument.schemaRefName(mediaType: Node?): String? {
    val schema = mediaType?.nodeOrNull("schema") ?: return null
    return (schema["\$ref"] as? String)?.let(ContractDocument::schemaNameOf)
}
