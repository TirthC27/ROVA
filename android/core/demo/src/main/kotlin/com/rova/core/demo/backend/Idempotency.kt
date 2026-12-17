package com.rova.core.demo.backend

import com.rova.core.demo.backend.core.sha256Hex
import com.rova.core.demo.backend.http.ApiException
import com.rova.core.demo.backend.http.Call
import com.rova.core.demo.backend.http.DemoBody
import com.rova.core.demo.backend.http.DemoResponse
import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.backend.wire.ErrorResponse
import com.rova.core.demo.data.IdempotencyRow
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonObject

/**
 * `Idempotency-Key` replay (backend core/idempotency.py): the first request with a key executes;
 * a retry with the same key and body returns the stored response with `Idempotent-Replayed: true`;
 * the same key with a different body returns 422 `idempotency_key_reused`. Client errors are
 * stored and replayed; 5xx and 429 release the key. Keys are kept 48 h.
 */
class Idempotency(private val ctx: DemoContext) {
    fun run(call: Call, scope: String, body: JsonObject?, handler: () -> DemoResponse): DemoResponse {
        val key = call.request.header(HEADER) ?: return handler()
        if (key.length !in 8..128 || !key.all { it.code in 0x20..0x7e }) {
            throw ApiException.badRequest("invalid_idempotency_key", "Idempotency-Key must be 8-128 ASCII characters.")
        }
        val now = ctx.now()
        ctx.dao.purgeIdempotency(now - RETENTION_MS)
        val canonical = DemoJson.encodeToString(JsonElement.serializer(), sorted(body ?: JsonObject(emptyMap())))
        val hash = sha256Hex("${call.request.method}|${call.request.path}|$canonical")
        ctx.dao.idempotency(scope, key)?.let { existing ->
            if (existing.requestHash != hash) {
                throw ApiException.unprocessable("idempotency_key_reused", "This Idempotency-Key was already used with a different request.")
            }
            return DemoResponse.rawJson(existing.statusCode, existing.responseBody, listOf("Idempotent-Replayed" to "true"))
        }
        val response = try {
            handler()
        } catch (e: ApiException) {
            if (e.status < 500 && e.status != 429) {
                val err = DemoJson.encodeToString(ErrorResponse.serializer(), ErrorResponse(e.code, e.message, call.requestId, e.fieldErrors))
                ctx.db.runInTransaction { ctx.dao.insertIdempotency(IdempotencyRow(scope, key, hash, e.status, err, now)) }
            }
            throw e
        }
        val bytes = (response.body as? DemoBody.Bytes)?.bytes
        if (bytes != null && response.status < 500 && response.status != 429) {
            ctx.dao.insertIdempotency(IdempotencyRow(scope, key, hash, response.status, bytes.toString(Charsets.UTF_8), now))
        }
        return response
    }

    private fun sorted(e: JsonElement): JsonElement = when (e) {
        is JsonObject -> JsonObject(e.toSortedMap().mapValues { sorted(it.value) })
        is JsonArray -> JsonArray(e.map { sorted(it) })
        else -> e
    }

    companion object {
        const val HEADER = "Idempotency-Key"
        const val RETENTION_MS = 48L * 3600 * 1000
    }
}
