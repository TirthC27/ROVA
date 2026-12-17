package com.rova.core.network.contract

/**
 * Normalised view of a property schema. Understands the forms the canonical contract uses:
 * `{$ref}`, `{anyOf: [X, {type: 'null'}]}`, multi-type unions (`anyOf: [string, integer]`),
 * `{type: T}`, `enum`, `const`, `items` and `additionalProperties`. An empty schema (`{}`) is "any".
 */
data class SchemaShape(
    val ref: String?,
    val types: Set<String>,
    val nullable: Boolean,
    val format: String?,
    val items: SchemaShape?,
    val enumValues: List<Any?>?,
    val constValue: Any?,
    val hasConst: Boolean,
    val isMap: Boolean,
    val node: Node,
) {
    val isAny: Boolean get() = ref == null && types.isEmpty() && enumValues == null && !hasConst

    companion object {
        fun of(node: Node): SchemaShape {
            (node["\$ref"] as? String)?.let { ref ->
                return SchemaShape(ContractDocument.schemaNameOf(ref), emptySet(), false, null, null, null, null, false, false, node)
            }
            val variants = (node["anyOf"] as? List<*> ?: node["oneOf"] as? List<*>)?.map { (it as Map<*, *>).asNode() }
            if (variants != null) {
                val nonNull = variants.filterNot { it["type"] == "null" }
                val nullable = variants.size != nonNull.size
                if (nonNull.size == 1) {
                    val inner = of(nonNull.single())
                    return inner.copy(nullable = nullable || inner.nullable, node = node)
                }
                val shapes = nonNull.map(::of)
                require(shapes.all { it.ref == null }) { "Unions of references are not supported: $node" }
                return SchemaShape(
                    ref = null,
                    types = shapes.flatMap { it.types }.toSet(),
                    nullable = nullable,
                    format = null,
                    items = null,
                    enumValues = null,
                    constValue = null,
                    hasConst = false,
                    isMap = false,
                    node = node,
                )
            }
            val rawType = node["type"]
            val types = when (rawType) {
                is String -> setOf(rawType)
                is List<*> -> rawType.map { it.toString() }.toSet()
                null -> emptySet()
                else -> error("Unexpected type $rawType")
            }
            val items = (node["items"] as? Map<*, *>)?.asNode()?.let(::of)
            val additional = node["additionalProperties"]
            return SchemaShape(
                ref = null,
                types = types - "null",
                nullable = "null" in types,
                format = node["format"] as? String,
                items = items,
                enumValues = node["enum"] as? List<*>,
                constValue = node["const"],
                hasConst = node.containsKey("const"),
                isMap = "object" in types && node["properties"] == null && additional != null && additional != false,
                node = node,
            )
        }
    }
}
