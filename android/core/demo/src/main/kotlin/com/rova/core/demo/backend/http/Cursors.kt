package com.rova.core.demo.backend.http

import com.rova.core.demo.backend.wire.DemoJson
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.contentOrNull
import kotlinx.serialization.json.jsonPrimitive
import java.util.Base64

/** Opaque cursors (base64url JSON), like the backend's. Clients must not parse them. */
object Cursors {
    fun encode(values: Map<String, Any>): String {
        val obj = JsonObject(values.mapValues { (_, v) -> if (v is Number) JsonPrimitive(v) else JsonPrimitive(v.toString()) })
        return Base64.getUrlEncoder().withoutPadding().encodeToString(DemoJson.encodeToString(JsonObject.serializer(), obj).toByteArray())
    }

    /** Null when [cursor] is null; 400 `invalid_cursor` when malformed. */
    fun decode(cursor: String?): Map<String, String>? {
        if (cursor == null) return null
        return try {
            val json = String(Base64.getUrlDecoder().decode(cursor), Charsets.UTF_8)
            val obj = DemoJson.parseToJsonElement(json) as JsonObject
            obj.mapValues { it.value.jsonPrimitive.contentOrNull ?: throw IllegalArgumentException() }
        } catch (e: Exception) {
            throw ApiException.badRequest("invalid_cursor", "The cursor is malformed or expired.")
        }
    }

    fun long(c: Map<String, String>, key: String): Long =
        c[key]?.toLongOrNull() ?: throw ApiException.badRequest("invalid_cursor", "The cursor is malformed or expired.")

    fun string(c: Map<String, String>, key: String): String =
        c[key] ?: throw ApiException.badRequest("invalid_cursor", "The cursor is malformed or expired.")

    fun double(c: Map<String, String>, key: String): Double =
        c[key]?.toDoubleOrNull() ?: throw ApiException.badRequest("invalid_cursor", "The cursor is malformed or expired.")
}

/**
 * Keyset pagination over a list already ordered like the backend query: keeps the rows strictly
 * after the decoded cursor position ([isAfter]), takes [limit] and returns the next cursor built
 * from the last row (null at the end).
 */
fun <T> keysetPage(
    sorted: List<T>,
    limit: Int,
    cursor: Map<String, String>?,
    isAfter: (T, Map<String, String>) -> Boolean,
    cursorOf: (T) -> Map<String, Any>,
): Pair<List<T>, String?> {
    val window = if (cursor == null) sorted else sorted.filter { isAfter(it, cursor) }
    val page = window.take(limit)
    val next = if (window.size > limit) Cursors.encode(cursorOf(page.last())) else null
    return page to next
}

/** Offset pagination (`{"o": n}`), used by the backend for search and community footprints. */
fun <T> offsetPage(all: List<T>, limit: Int, cursor: Map<String, String>?): Pair<List<T>, String?> {
    val offset = cursor?.let { Cursors.long(it, "o").toInt() } ?: 0
    if (offset < 0) throw ApiException.badRequest("invalid_cursor", "The cursor is malformed or expired.")
    val window = all.drop(offset)
    val page = window.take(limit)
    val next = if (window.size > limit) Cursors.encode(mapOf("o" to offset + limit)) else null
    return page to next
}
