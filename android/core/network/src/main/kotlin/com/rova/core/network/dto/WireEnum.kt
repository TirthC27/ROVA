package com.rova.core.network.dto

import kotlinx.serialization.KSerializer
import kotlinx.serialization.SerializationException
import kotlinx.serialization.descriptors.PrimitiveKind
import kotlinx.serialization.descriptors.PrimitiveSerialDescriptor
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder
import java.util.concurrent.ConcurrentHashMap

/**
 * A contract string enum. [wire] is the exact value in the OpenAPI document.
 *
 * Every DTO enum has an `UNKNOWN` constant. Values a newer server adds decode to `UNKNOWN`
 * instead of failing the whole response; mappers then drop or neutralise them (an unknown crowd
 * status becomes unavailable, never low). `UNKNOWN` can never be sent: encoding it throws.
 */
interface WireEnum {
    val wire: String
}

/** Wire value of every `UNKNOWN` constant. Never sent and never a contract value. */
const val UNKNOWN_WIRE: String = "\u0000unknown"

/**
 * Serializer for [WireEnum] enums. The descriptor is a plain string (not an ENUM descriptor), so
 * kotlinx.serialization never coerces or rejects unknown values on its own.
 */
abstract class WireEnumSerializer<E>(
    name: String,
    entries: List<E>,
    private val unknown: E,
) : KSerializer<E> where E : Enum<E>, E : WireEnum {

    final override val descriptor: SerialDescriptor =
        PrimitiveSerialDescriptor("$DESCRIPTOR_PREFIX$name", PrimitiveKind.STRING)

    private val byWire: Map<String, E> = entries.filter { it != unknown }.associateBy { it.wire }

    /** Contract values this enum understands, in declaration order. */
    val wireValues: List<String> = entries.filter { it != unknown }.map { it.wire }

    init {
        WireEnumRegistry.register(descriptor.serialName, wireValues)
    }

    final override fun deserialize(decoder: Decoder): E = byWire[decoder.decodeString()] ?: unknown

    final override fun serialize(encoder: Encoder, value: E) {
        if (value == unknown) throw SerializationException("Cannot send an UNKNOWN ${descriptor.serialName} value")
        encoder.encodeString(value.wire)
    }

    companion object {
        const val DESCRIPTOR_PREFIX: String = "rova.enum."
    }
}

/** Wire values per enum descriptor name; the conformance test compares them with the contract. */
object WireEnumRegistry {
    private val values = ConcurrentHashMap<String, List<String>>()

    internal fun register(descriptorName: String, wireValues: List<String>) {
        values[descriptorName] = wireValues
    }

    fun wireValues(descriptorName: String): List<String>? = values[descriptorName.removeSuffix("?")]
}
