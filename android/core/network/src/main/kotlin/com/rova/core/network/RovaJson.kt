package com.rova.core.network

import kotlinx.serialization.json.Json

/**
 * The single JSON configuration for the ROVA API (requests, responses, and the demo backend).
 *
 * - `ignoreUnknownKeys`: additive minor contract versions may add fields without breaking
 *   older app versions.
 * - `explicitNulls = true`: a required nullable property must be present (possibly `null`),
 *   exactly as the contract's `required` lists say; requests send explicit `null` when set.
 * - `encodeDefaults = false`: optional request properties left at their default are omitted, so
 *   the server applies its own default, and `PatchField.Absent` PATCH fields never reach the wire.
 *   Required properties never have Kotlin defaults, so they are always sent.
 * - `coerceInputValues = false`: unknown enum values are handled by `WireEnumSerializer`
 *   (decoded to UNKNOWN), never silently replaced by a default. Crowd numbers have no default,
 *   so missing crowd data can never become zero.
 */
object RovaJson {
    val instance: Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = true
        encodeDefaults = false
        coerceInputValues = false
        isLenient = false
        allowSpecialFloatingPointValues = false
    }
}
