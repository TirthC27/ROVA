package com.rova.core.network.contract

/**
 * Normalised view of a property schema. Understands the contract's three forms:
 * `{$ref}`, `{oneOf: [{$ref}, {type: 'null'}]}` and `{type: T | [T, 'null'], ...}`.
 */
data class SchemaShape(
    val ref: String?,
    val types: Set<String>,
    val nullable: Boolean,
    val format: String?,
    val items: SchemaShape?,
    val node: Node,
) {
    val isProposal: Boolean get() = node["x-proposal"] != null

    companion object {
        fun of(node: Node): SchemaShape {
            (node["\$ref"] as? String)?.let { ref ->
                return SchemaShape(ContractDocument.schemaNameOf(ref), emptySet(), false, null, null, node)
            }
            val variants = (node["oneOf"] as? List<*> ?: node["anyOf"] as? List<*>)?.map { (it as Map<*, *>).asNode() }
            if (variants != null) {
                val nonNull = variants.filterNot { it["type"] == "null" }
                val nullable = variants.size != nonNull.size
                require(nonNull.size == 1) { "Only `X | null` unions are supported: $node" }
                val inner = of(nonNull.single())
                return inner.copy(nullable = nullable || inner.nullable, node = node)
            }
            val rawType = node["type"]
            val types = when (rawType) {
                is String -> setOf(rawType)
                is List<*> -> rawType.map { it.toString() }.toSet()
                null -> emptySet()
                else -> error("Unexpected type $rawType")
            }
            val items = (node["items"] as? Map<*, *>)?.asNode()?.let(::of)
            return SchemaShape(
                ref = null,
                types = types - "null",
                nullable = "null" in types,
                format = node["format"] as? String,
                items = items,
                node = node,
            )
        }
    }
}

/** Properties of an object schema, by name. */
fun Node.properties(): Map<String, Node> =
    (this["properties"] as? Map<*, *>)?.entries?.associate { (k, v) -> k.toString() to (v as Map<*, *>).asNode() }.orEmpty()
