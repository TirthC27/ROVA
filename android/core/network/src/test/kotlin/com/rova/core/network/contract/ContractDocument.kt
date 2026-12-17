package com.rova.core.network.contract

import org.yaml.snakeyaml.DumperOptions
import org.yaml.snakeyaml.LoaderOptions
import org.yaml.snakeyaml.Yaml
import org.yaml.snakeyaml.constructor.SafeConstructor
import org.yaml.snakeyaml.nodes.Tag
import org.yaml.snakeyaml.representer.Representer
import org.yaml.snakeyaml.resolver.Resolver
import java.io.File
import java.util.regex.Pattern

typealias Node = Map<String, Any?>

/** One operation of the pinned contract. */
data class Operation(val path: String, val method: String, val node: Node) {
    val id: String get() = node["operationId"] as? String ?: "$method $path"
    val audience: String? get() = node["x-audience"] as? String
    val androidClient: Boolean get() = node["x-android-client"] == true
    override fun toString(): String = "${method.uppercase()} $path"
}

/**
 * The contract named by android/contract/CONTRACT_PIN, parsed with SnakeYAML.
 *
 * Timestamps are not auto-converted (YAML 1.1 would turn unquoted ISO dates into Date objects),
 * booleans are only true/false, and duplicate keys fail parsing.
 */
class ContractDocument private constructor(
    val root: Node,
    val sourcePath: String,
    val pinnedVersion: String,
) {
    val isAndroidDraft: Boolean get() = sourcePath == DRAFT_PATH

    @Suppress("UNCHECKED_CAST")
    val paths: Map<String, Node> get() = root["paths"] as Map<String, Node>

    val components: Node get() = root.node("components")

    @Suppress("UNCHECKED_CAST")
    val schemas: Map<String, Node> get() = components["schemas"] as Map<String, Node>

    val operations: List<Operation> by lazy {
        paths.flatMap { (path, item) ->
            HTTP_METHODS.mapNotNull { method -> (item[method] as? Map<*, *>)?.let { Operation(path, method, it.asNode()) } }
        }
    }

    fun operation(method: String, path: String): Operation? =
        operations.firstOrNull { it.method == method.lowercase() && it.path == path }

    /** Follows a local `$ref` (repeatedly) and returns the target node. */
    fun resolve(node: Node): Node {
        var current = node
        repeat(10) {
            val ref = current["\$ref"] as? String ?: return current
            current = resolveRef(ref)
        }
        error("Reference chain too deep at $node")
    }

    fun resolveRef(ref: String): Node {
        require(ref.startsWith("#/")) { "Only local references are supported: $ref" }
        var current: Any? = root
        ref.removePrefix("#/").split('/').forEach { segment ->
            val key = segment.replace("~1", "/").replace("~0", "~")
            current = (current as? Map<*, *>)?.get(key) ?: error("Unresolvable reference $ref")
        }
        return (current as Map<*, *>).asNode()
    }

    /** Parameters of an operation (path-level and operation-level), resolved. */
    fun parameters(operation: Operation): List<Node> {
        val pathLevel = (paths[operation.path]?.get("parameters") as? List<*>).orEmpty()
        val opLevel = (operation.node["parameters"] as? List<*>).orEmpty()
        return (pathLevel + opLevel).map { resolve((it as Map<*, *>).asNode()) }
    }

    /** First 2xx response code and its resolved node. */
    fun successResponse(operation: Operation): Pair<String, Node>? {
        val responses = operation.node.node("responses")
        val code = responses.keys.map { it.toString() }.filter { it.startsWith("2") }.minOrNull() ?: return null
        return code to resolve(responses.node(code))
    }

    fun jsonContent(response: Node): Node? =
        (response["content"] as? Map<*, *>)?.get("application/json")?.let { (it as Map<*, *>).asNode() }

    /** Schema name referenced by a media type (`schema: {$ref: '#/components/schemas/X'}`). */
    fun schemaRefName(mediaType: Node?): String? {
        val schema = (mediaType?.get("schema") as? Map<*, *>)?.asNode() ?: return null
        return (schema["\$ref"] as? String)?.let(::schemaNameOf)
    }

    fun requestBodyMedia(operation: Operation): Node? {
        val body = (operation.node["requestBody"] as? Map<*, *>)?.asNode()?.let(::resolve) ?: return null
        return jsonContent(body)
    }

    companion object {
        const val DRAFT_PATH = "android/contract/openapi.android-draft.yaml"
        const val CANONICAL_PATH = "contracts/openapi.yaml"
        val HTTP_METHODS = listOf("get", "put", "post", "patch", "delete", "head", "options")

        val instance: ContractDocument by lazy { load() }

        fun schemaNameOf(ref: String): String? =
            ref.takeIf { it.startsWith("#/components/schemas/") }?.removePrefix("#/components/schemas/")

        private fun load(): ContractDocument {
            val repoRoot = File(
                System.getProperty("rova.repoRoot")
                    ?: error("System property rova.repoRoot is not set (configured in core/network/build.gradle.kts)"),
            )
            val pin = File(repoRoot, "android/contract/CONTRACT_PIN").readLines()
                .map { it.trim() }
                .filter { it.isNotEmpty() && !it.startsWith("#") && '=' in it }
                .associate { it.substringBefore('=').trim() to it.substringAfter('=').trim() }
            val source = pin["source"] ?: error("CONTRACT_PIN has no source")
            val file = File(repoRoot, source)
            check(file.isFile) { "Pinned contract $source does not exist" }
            val root = parseYaml(file.readText())
            return ContractDocument(root, source, pin["version"].orEmpty())
        }

        fun parseYaml(text: String): Node {
            val loaderOptions = LoaderOptions().apply {
                isAllowDuplicateKeys = false
                codePointLimit = 10 * 1024 * 1024
            }
            val dumperOptions = DumperOptions()
            val yaml = Yaml(
                SafeConstructor(loaderOptions),
                Representer(dumperOptions),
                dumperOptions,
                loaderOptions,
                JsonLikeResolver(),
            )
            return (yaml.load<Any?>(text) as Map<*, *>).asNode()
        }
    }

    /** YAML 1.2 core-like scalars: no timestamps, no yes/no/on/off booleans. */
    private class JsonLikeResolver : Resolver() {
        override fun addImplicitResolvers() {
            addImplicitResolver(Tag.BOOL, Pattern.compile("^(?:true|false)$"), "tf")
            addImplicitResolver(Tag.INT, Pattern.compile("^-?(?:0|[1-9][0-9]*)$"), "-0123456789")
            addImplicitResolver(
                Tag.FLOAT,
                Pattern.compile("^-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][-+]?[0-9]+)?$"),
                "-0123456789",
            )
            addImplicitResolver(Tag.NULL, Pattern.compile("^(?:~|null|)$"), "~n\u0000")
            addImplicitResolver(Tag.NULL, EMPTY, null)
        }
    }
}

@Suppress("UNCHECKED_CAST")
fun Map<*, *>.asNode(): Node = this as Node

fun Node.node(key: String): Node = (this[key] as? Map<*, *>)?.asNode() ?: error("Missing object '$key'")

fun Node.nodeOrNull(key: String): Node? = (this[key] as? Map<*, *>)?.asNode()

fun Node.strings(key: String): List<String> = (this[key] as? List<*>).orEmpty().map { it.toString() }
