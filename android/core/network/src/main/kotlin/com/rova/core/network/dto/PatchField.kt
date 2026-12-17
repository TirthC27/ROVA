package com.rova.core.network.dto

import kotlinx.serialization.KSerializer
import kotlinx.serialization.Serializable
import kotlinx.serialization.builtins.nullable
import kotlinx.serialization.descriptors.SerialDescriptor
import kotlinx.serialization.encoding.Decoder
import kotlinx.serialization.encoding.Encoder

/**
 * A PATCH request property with three states, because the backend distinguishes them
 * (`model_dump(exclude_unset=True)`):
 * - [Absent]: the property is omitted and the server leaves the value unchanged,
 * - `Value(null)`: an explicit JSON `null`, which clears the value (for example `travel_theme`
 *   or `review`),
 * - `Value(x)`: sets the value.
 *
 * PATCH DTO properties default to [Absent]; `RovaJson` does not encode defaults, so absent
 * properties never reach the wire.
 */
@Serializable(with = PatchFieldSerializer::class)
sealed interface PatchField<out T> {
    data object Absent : PatchField<Nothing>

    data class Value<T>(val value: T?) : PatchField<T>

    companion object {
        fun <T> of(value: T?): PatchField<T> = Value(value)

        /** [Absent] when [value] is null, otherwise `Value(value)`. Never sends an explicit null. */
        fun <T : Any> ifNotNull(value: T?): PatchField<T> = if (value == null) Absent else Value(value)
    }
}

class PatchFieldSerializer<T>(inner: KSerializer<T>) : KSerializer<PatchField<T>> {
    @Suppress("UNCHECKED_CAST")
    private val nullableInner: KSerializer<T?> = (inner as KSerializer<Any>).nullable as KSerializer<T?>

    override val descriptor: SerialDescriptor = nullableInner.descriptor

    override fun serialize(encoder: Encoder, value: PatchField<T>) {
        when (value) {
            is PatchField.Value -> encoder.encodeSerializableValue(nullableInner, value.value)
            PatchField.Absent -> encoder.encodeSerializableValue(nullableInner, null)
        }
    }

    override fun deserialize(decoder: Decoder): PatchField<T> =
        PatchField.Value(decoder.decodeSerializableValue(nullableInner))
}
