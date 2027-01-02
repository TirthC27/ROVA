package com.rova.audit.e

import com.rova.core.network.contract.ServiceMethod
import com.rova.core.network.dto.WireEnumRegistry
import com.rova.core.network.dto.WireEnumSerializer
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.descriptors.StructureKind
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.buildJsonArray
import kotlinx.serialization.json.buildJsonObject
import kotlinx.serialization.json.put
import kotlinx.serialization.serializer
import org.junit.Assert.assertTrue
import org.junit.Test
import retrofit2.http.Header
import retrofit2.http.Part
import retrofit2.http.Path
import retrofit2.http.Query
import java.lang.reflect.Type

/**
 * Dumps what the compiled Android client actually sends and accepts, read from the real
 * kotlinx.serialization descriptors and Retrofit annotations (not from a source parse).
 */
@OptIn(ExperimentalSerializationApi::class)
class DescriptorDumpTest {
    private val classes = linkedMapOf<String, JsonObject>()

    @Test
    fun dumpServiceMethodsAndDescriptors() {
        val methods = ServiceMethod.all
        val ops = buildJsonArray {
            methods.forEach { sm ->
                add(buildJsonObject {
                    put("operation", sm.name)
                    put("service", sm.service.simpleName)
                    put("method", sm.httpMethod.uppercase())
                    put("path", sm.path)
                    put("idempotent", sm.isIdempotent)
                    put("params", params(sm))
                    put("bodyType", sm.bodyType?.typeName ?: "")
                    put("bodyDescriptor", sm.bodyType?.let { describeType(it) } ?: JsonNull)
                    put("responseType", sm.responseType.typeName)
                    put("responseDescriptor", describeResponse(sm.responseType))
                })
            }
        }
        // Error envelopes decoded by safeApiCall.
        describe(com.rova.core.network.dto.ErrorResponseDto.serializer().descriptor)
        describe(com.rova.core.network.dto.HttpValidationErrorDto.serializer().descriptor)
        AuditSupport.write(
            "android_descriptors.json",
            buildJsonObject {
                put("source", "Compiled android/core/network at the audited commit; kotlinx.serialization descriptors")
                put("operations", ops)
                put("classes", JsonObject(classes))
            },
        )
        assertTrue(methods.size == 78)
    }

    private fun params(sm: ServiceMethod): JsonArray = buildJsonArray {
        val annotations = sm.method.parameterAnnotations
        val types = sm.method.genericParameterTypes
        annotations.forEachIndexed { index, list ->
            list.forEach { a ->
                val (where, name) = when (a) {
                    is Path -> "path" to a.value
                    is Query -> "query" to a.value
                    is Header -> "header" to a.value
                    is Part -> "multipart" to (a.value.ifEmpty { "(MultipartBody.Part)" })
                    else -> return@forEach
                }
                add(buildJsonObject {
                    put("in", where)
                    put("name", name)
                    put("kotlinType", types[index].typeName)
                    val raw = types[index] as? Class<*>
                    if (raw != null && raw.isEnum && com.rova.core.network.dto.WireEnum::class.java.isAssignableFrom(raw)) {
                        put("wireValues", buildJsonArray {
                            raw.enumConstants.forEach { c ->
                                val wire = (c as com.rova.core.network.dto.WireEnum).wire
                                if (!wire.startsWith('\u0000')) add(JsonPrimitive(wire))
                            }
                        })
                    }
                })
            }
        }
    }

    private fun describeResponse(type: Type): JsonObject = when (type.typeName) {
        "kotlin.Unit" -> buildJsonObject { put("kind", "Unit") }
        "okhttp3.ResponseBody" -> buildJsonObject { put("kind", "binary") }
        else -> describeType(type)
    }

    private fun describeType(type: Type): JsonObject = refOf(serializer(type).descriptor)

    private fun refOf(d: SerialDescriptor): JsonObject {
        val name = d.serialName.removeSuffix("?")
        return buildJsonObject {
            put("serialName", name)
            put("kind", d.kind.toString())
            put("nullable", d.isNullable)
            when {
                name.startsWith(WireEnumSerializer.DESCRIPTOR_PREFIX) ->
                    put("wireValues", JsonArray((WireEnumRegistry.wireValues(name) ?: emptyList()).map(::JsonPrimitive)))
                d.kind == StructureKind.LIST -> put("items", refOf(d.getElementDescriptor(0)))
                d.kind == StructureKind.MAP -> put("values", refOf(d.getElementDescriptor(1)))
                d.kind == StructureKind.CLASS && !name.startsWith("kotlinx.serialization.json") -> describe(d)
            }
        }
    }

    private fun describe(d: SerialDescriptor) {
        val name = d.serialName.removeSuffix("?")
        if (name in classes) return
        classes[name] = JsonObject(emptyMap()) // cycle guard
        val fields = buildJsonArray {
            for (i in 0 until d.elementsCount) {
                add(buildJsonObject {
                    put("wireName", d.getElementName(i))
                    put("hasDefault", d.isElementOptional(i))
                    put("type", refOf(d.getElementDescriptor(i)))
                })
            }
        }
        classes[name] = buildJsonObject { put("fields", fields) }
    }
}
