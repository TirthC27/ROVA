package com.rova.core.network

import kotlinx.serialization.json.Json

/**
 * The single JSON configuration for the ROVA API.
 *
 * - `ignoreUnknownKeys`: the server may add fields without breaking older app versions.
 * - `explicitNulls` and `encodeDefaults`: request bodies send explicit `null` values, matching
 *   the contract's explicit nullability (every property is listed in `required`).
 * - `coerceInputValues`: a `null` for a property that has a default (for example a list that
 *   defaults to empty) decodes to that default instead of failing. Crowd numbers never have a
 *   numeric default, so missing crowd data can never become zero.
 */
object RovaJson {
    val instance: Json = Json {
        ignoreUnknownKeys = true
        explicitNulls = true
        encodeDefaults = true
        coerceInputValues = true
        isLenient = false
    }
}
