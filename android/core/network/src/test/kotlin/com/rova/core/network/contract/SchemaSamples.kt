package com.rova.core.network.contract

import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive

/**
 * Builds JSON instances that are valid for a contract schema, for decoding tests.
 *
 * - [Mode.FULL]: every property, nullable values present, one item per array.
 * - [Mode.MINIMAL]: required properties only, nullable values `null`, empty arrays.
 *
 * Contract 0.2.0 ships no `example`/`examples`; these generated instances stand in for them.
 */
class SchemaSamples(private val contract: ContractDocument) {
    enum class Mode { FULL, MINIMAL }

    fun sample(schema: Node, mode: Mode): JsonElement = generate(schema, mode, depth = 0)

    private fun generate(node: Node, mode: Mode, depth: Int): JsonElement {
        check(depth < 25) { "Schema nesting too deep" }
        (node["\$ref"] as? String)?.let { return generate(contract.resolveRef(it), mode, depth + 1) }
        val variants = (node["anyOf"] as? List<*> ?: node["oneOf"] as? List<*>)?.map { (it as Map<*, *>).asNode() }
        if (variants != null) {
            val nonNull = variants.filterNot { it["type"] == "null" }
            val nullable = nonNull.size != variants.size
            if (nullable && mode == Mode.MINIMAL) return JsonNull
            return generate(nonNull.first(), mode, depth + 1)
        }
        if (node.containsKey("const")) return primitive(node["const"])
        (node["enum"] as? List<*>)?.let { return primitive(it.first()) }
        val type = when (val raw = node["type"]) {
            is List<*> -> raw.firstOrNull { it != "null" }?.toString()
            else -> raw?.toString()
        }
        return when (type) {
            "object" -> objectSample(node, mode, depth)
            "array" -> arraySample(node, mode, depth)
            "string" -> JsonPrimitive(stringSample(node))
            "integer" -> JsonPrimitive(integerSample(node))
            "number" -> JsonPrimitive(numberSample(node))
            "boolean" -> JsonPrimitive(mode == Mode.FULL)
            null -> JsonPrimitive("any")
            else -> error("Unsupported type $type")
        }
    }

    private fun objectSample(node: Node, mode: Mode, depth: Int): JsonElement {
        val properties = node.properties()
        if (properties.isEmpty()) {
            // A typed map (`additionalProperties: {type: ...}`) needs a value of that type.
            val values = node.nodeOrNull("additionalProperties")
            if (mode == Mode.FULL && values != null) return JsonObject(mapOf("key" to generate(values, mode, depth + 1)))
            return if (mode == Mode.FULL) JsonObject(mapOf("key" to JsonPrimitive("value"))) else JsonObject(emptyMap())
        }
        val required = node.strings("required").toSet()
        return JsonObject(
            properties.filterKeys { mode == Mode.FULL || it in required }
                .mapValues { (_, schema) -> generate(schema, mode, depth + 1) },
        )
    }

    private fun arraySample(node: Node, mode: Mode, depth: Int): JsonElement {
        val items = node.nodeOrNull("items") ?: return JsonArray(emptyList())
        val minItems = (node["minItems"] as? Number)?.toInt() ?: 0
        val count = if (mode == Mode.FULL) maxOf(1, minItems) else minItems
        return JsonArray(List(count) { generate(items, mode, depth + 1) })
    }

    private fun stringSample(node: Node): String {
        val pattern = node["pattern"] as? String
        val value = when {
            node["format"] == "date-time" -> "2026-12-17T10:24:00Z"
            node["format"] == "date" -> "2026-12-17"
            node["format"] == "uuid" -> "3fa85f64-5717-4562-b3fc-2c963f66afa6"
            node["format"] == "email" -> "traveller@example.com"
            pattern == "^\\d{2}:\\d{2}$" -> "07:30"
            pattern == "^[A-Z]{3}$" -> "INR"
            pattern == "^[A-Z]{2}$" -> "IN"
            pattern != null -> "sample-code"
            else -> "sample text"
        }
        val minLength = (node["minLength"] as? Number)?.toInt() ?: 0
        return value.padEnd(minLength, 'x')
    }

    private fun integerSample(node: Node): Long {
        val minimum = (node["minimum"] as? Number)?.toLong()
        val maximum = (node["maximum"] as? Number)?.toLong()
        val candidate = minimum?.coerceAtLeast(1) ?: 1L
        return if (maximum != null) candidate.coerceAtMost(maximum) else candidate
    }

    private fun numberSample(node: Node): Double {
        val minimum = (node["minimum"] as? Number)?.toDouble()
        val maximum = (node["maximum"] as? Number)?.toDouble()
        val exclusiveMinimum = (node["exclusiveMinimum"] as? Number)?.toDouble()
        return when {
            minimum != null && maximum != null -> (minimum + maximum) / 2 + 0.25
            exclusiveMinimum != null && maximum != null -> (exclusiveMinimum + maximum) / 2
            exclusiveMinimum != null -> exclusiveMinimum + 1.5
            minimum != null -> minimum + 1.5
            else -> 12.5
        }
    }

    private fun primitive(value: Any?): JsonElement = when (value) {
        null -> JsonNull
        is Boolean -> JsonPrimitive(value)
        is Number -> JsonPrimitive(value)
        else -> JsonPrimitive(value.toString())
    }
}
