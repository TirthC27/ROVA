package com.rova.core.network.contract

import com.rova.core.network.dto.WireEnumRegistry
import com.rova.core.network.dto.WireEnumSerializer
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.descriptors.PolymorphicKind
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.descriptors.StructureKind

/**
 * Compares kotlinx.serialization descriptors of the hand-written DTOs with the contract schemas.
 *
 * For every DTO class (descriptor serial name = schema name) it checks that:
 * - every DTO property exists in the schema, and every schema property exists in the DTO,
 * - required schema properties have no Kotlin default, optional ones have one,
 * - Kotlin nullability equals the schema's `X | null`,
 * - types match (string/integer/number/boolean/array/object, `$ref` names, enum value sets).
 */
@OptIn(ExperimentalSerializationApi::class)
class DescriptorChecker(private val contract: ContractDocument) {
    val problems = mutableListOf<String>()

    /** Schema names checked so far (each once). */
    val checkedSchemas = linkedSetOf<String>()

    fun checkTopLevel(descriptor: SerialDescriptor, schemaName: String, where: String) {
        val name = descriptor.cleanName()
        if (name != schemaName) {
            problems += "$where: DTO ${descriptor.serialName} is not schema $schemaName"
            return
        }
        checkClass(descriptor, schemaName)
    }

    fun checkClass(descriptor: SerialDescriptor, schemaName: String) {
        if (!checkedSchemas.add(schemaName)) return
        val schema = contract.schemas[schemaName]
        if (schema == null) {
            problems += "DTO ${descriptor.serialName}: no schema '$schemaName' in the contract"
            return
        }
        if (descriptor.kind != StructureKind.CLASS) {
            problems += "$schemaName: DTO descriptor kind ${descriptor.kind} is not a class"
            return
        }
        val properties = schema.properties()
        val required = schema.strings("required").toSet()
        val dtoNames = (0 until descriptor.elementsCount).map { descriptor.getElementName(it) }.toSet()

        (properties.keys - dtoNames).forEach { problems += "$schemaName.$it: schema property missing from DTO" }
        (required - dtoNames).forEach { problems += "$schemaName.$it: REQUIRED schema property missing from DTO" }

        for (index in 0 until descriptor.elementsCount) {
            val property = descriptor.getElementName(index)
            val where = "$schemaName.$property"
            val propertySchema = properties[property]
            if (propertySchema == null) {
                problems += "$where: DTO @SerialName property does not exist in the schema"
                continue
            }
            val shape = SchemaShape.of(propertySchema)
            val element = descriptor.getElementDescriptor(index)
            val optional = descriptor.isElementOptional(index)
            if (property in required && optional) problems += "$where: required in the contract but has a Kotlin default"
            if (property !in required && !optional) problems += "$where: optional in the contract but has no Kotlin default"
            if (!shape.isAny && element.isNullable != shape.nullable) {
                problems += "$where: nullable=${element.isNullable} in DTO, ${shape.nullable} in contract"
            }
            checkType(element, shape, where)
        }
    }

    private fun checkType(element: SerialDescriptor, shape: SchemaShape, where: String) {
        if (shape.isAny) return
        shape.ref?.let { ref ->
            val name = element.cleanName()
            if (name != ref) {
                problems += "$where: DTO type $name, contract \$ref $ref"
            } else {
                checkClass(element, ref)
            }
            return
        }
        val enumName = element.cleanName().takeIf { it.startsWith(WireEnumSerializer.DESCRIPTOR_PREFIX) }
        if (enumName != null) {
            val dtoValues = WireEnumRegistry.wireValues(enumName)
            val contractValues = shape.enumValues?.map { it.toString() }
            when {
                contractValues == null -> problems += "$where: DTO enum $enumName but the contract has no enum"
                dtoValues == null -> problems += "$where: enum $enumName is not registered"
                dtoValues.toSet() != contractValues.toSet() ->
                    problems += "$where: enum values ${dtoValues.sorted()} differ from contract ${contractValues.sorted()}"
            }
            return
        }
        if (shape.enumValues != null && "string" in shape.types) {
            problems += "$where: contract string enum ${shape.enumValues} is a plain String in the DTO"
            return
        }
        val kind = element.kind
        val types = shape.types.ifEmpty { shape.constValue?.let { setOfNotNull(typeOfConst(it)) }.orEmpty() }
        val ok = when {
            types.size > 1 -> element.cleanName() == JSON_PRIMITIVE || element.cleanName() == JSON_ELEMENT
            "string" in types -> kind == PrimitiveKind.STRING
            "integer" in types -> kind == PrimitiveKind.INT || kind == PrimitiveKind.LONG
            "number" in types -> kind == PrimitiveKind.DOUBLE || kind == PrimitiveKind.FLOAT
            "boolean" in types -> kind == PrimitiveKind.BOOLEAN
            "array" in types -> kind == StructureKind.LIST
            "object" in types -> kind == StructureKind.MAP || element.cleanName() == JSON_OBJECT
            else -> kind is PolymorphicKind || element.cleanName() == JSON_ELEMENT
        }
        if (!ok) {
            problems += "$where: DTO kind $kind (${element.serialName}) does not match contract type $types"
            return
        }
        if ("array" in types) {
            val itemShape = shape.items
            if (itemShape == null) {
                problems += "$where: array without items"
            } else {
                checkType(element.getElementDescriptor(0), itemShape, "$where[]")
            }
        }
    }

    private fun typeOfConst(value: Any): String? = when (value) {
        is String -> "string"
        is Boolean -> "boolean"
        is Int, is Long -> "integer"
        is Double, is Float -> "number"
        else -> null
    }

    companion object {
        const val JSON_OBJECT = "kotlinx.serialization.json.JsonObject"
        const val JSON_PRIMITIVE = "kotlinx.serialization.json.JsonPrimitive"
        const val JSON_ELEMENT = "kotlinx.serialization.json.JsonElement"

        fun SerialDescriptor.cleanName(): String = serialName.removeSuffix("?")
    }
}
