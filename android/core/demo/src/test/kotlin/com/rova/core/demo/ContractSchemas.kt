package com.rova.core.demo

import com.fasterxml.jackson.databind.JsonNode
import com.fasterxml.jackson.databind.ObjectMapper
import com.fasterxml.jackson.databind.node.ObjectNode
import com.fasterxml.jackson.dataformat.yaml.YAMLFactory
import com.networknt.schema.InputFormat
import com.networknt.schema.SchemaLocation
import com.networknt.schema.SchemaRegistry
import com.networknt.schema.SpecificationVersion
import java.io.File

/**
 * Loads the canonical contract (contracts/openapi.yaml, located by walking up from the module
 * directory) and validates JSON bodies against each operation's response schema with JSON Schema
 * draft 2020-12, resolving `#/components/schemas` references inside the contract document.
 */
object ContractSchemas {
    private const val BASE = "https://contract.rova.invalid/openapi.json"
    private val mapper = ObjectMapper()

    val file: File by lazy {
        var dir: File? = File(System.getProperty("user.dir")!!).absoluteFile
        while (dir != null) {
            val candidate = File(dir, "contracts/openapi.yaml")
            if (candidate.isFile) return@lazy candidate
            dir = dir.parentFile
        }
        error("contracts/openapi.yaml not found above ${System.getProperty("user.dir")}")
    }

    val contract: JsonNode by lazy { ObjectMapper(YAMLFactory()).readTree(file) }

    data class Operation(val method: String, val path: String, val operationId: String, val node: JsonNode)

    val operations: List<Operation> by lazy {
        val out = mutableListOf<Operation>()
        contract.path("paths").properties().forEach { (path, item) ->
            item.properties().forEach { (method, op) ->
                if (method in setOf("get", "post", "put", "patch", "delete")) {
                    out += Operation(method.uppercase(), path, op.path("operationId").asText(), op)
                }
            }
        }
        out
    }

    /** App-facing: everything under /api/v1 except internal admin, billing webhooks and ingestion. */
    val appFacing: List<Operation> by lazy {
        operations.filter {
            it.path.startsWith("/api/v1/") &&
                !it.path.startsWith("/api/v1/internal/") &&
                !it.path.startsWith("/api/v1/billing/webhooks/") &&
                !it.path.startsWith("/api/v1/ingest/")
        }
    }

    private fun key(method: String, path: String, status: Int) = "${method}_${path}_$status".replace(Regex("[^A-Za-z0-9_]"), "_")

    /** The contract plus every response schema copied under `x-demo-responses/<key>` (safe JSON pointers). */
    private val registry: SchemaRegistry by lazy {
        val doc = contract.deepCopy<JsonNode>() as ObjectNode
        val responses = doc.putObject("x-demo-responses")
        operations.forEach { op ->
            op.node.path("responses").properties().forEach { (status, r) ->
                val schema = r.path("content").path("application/json").path("schema")
                if (!schema.isMissingNode) responses.set<JsonNode>(key(op.method, op.path, status.toInt()), schema)
            }
        }
        val json = mapper.writeValueAsString(doc)
        SchemaRegistry.withDefaultDialect(SpecificationVersion.DRAFT_2020_12) { b -> b.schemas(mapOf(BASE to json)) }
    }

    fun responseDocumented(method: String, path: String, status: Int): Boolean =
        !contract.path("paths").path(path).path(method.lowercase()).path("responses").path(status.toString()).isMissingNode

    fun hasJsonBody(method: String, path: String, status: Int): Boolean =
        !contract.path("paths").path(path).path(method.lowercase()).path("responses").path(status.toString())
            .path("content").path("application/json").isMissingNode

    /** Validation messages; empty when [body] conforms to the response schema. */
    fun validate(method: String, path: String, status: Int, body: String): List<String> {
        val schema = registry.getSchema(SchemaLocation.of("$BASE#/x-demo-responses/${key(method, path, status)}"))
        return schema.validate(body, InputFormat.JSON) { ctx -> ctx.executionConfig { it.formatAssertionsEnabled(true) } }
            .map { "${it.instanceLocation}: ${it.message}" }
    }

    fun componentSchema(name: String): JsonNode = contract.path("components").path("schemas").path(name)
}
