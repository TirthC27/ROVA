package com.rova.core.demo.backend.http

import com.rova.core.demo.backend.wire.DemoJson
import com.rova.core.demo.backend.wire.FieldError
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonElement
import kotlinx.serialization.json.JsonNull
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import kotlinx.serialization.json.booleanOrNull
import kotlinx.serialization.json.doubleOrNull
import kotlinx.serialization.json.longOrNull
import java.time.Instant
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException
import java.util.UUID

/**
 * Collects field errors like the backend's request validation (422 `validation_failed` with
 * `field_errors`). Call [check] after reading every parameter.
 */
class Validator {
    private val errors = mutableListOf<FieldError>()

    fun error(field: String, code: String, message: String) {
        errors += FieldError(field = field, code = code, message = message)
    }

    fun check() {
        if (errors.isNotEmpty()) throw ApiException.validation(errors.toList())
    }

    // --- query / path parameters ----------------------------------------------------------------

    fun queryDouble(req: DemoRequest, name: String, min: Double, max: Double): Double? {
        val raw = req.query(name) ?: return null
        val v = raw.toDoubleOrNull()
        if (v == null || v.isNaN()) {
            error(name, "float_parsing", "Input should be a valid number")
            return null
        }
        return rangeD(name, v, min, max)
    }

    fun queryInt(req: DemoRequest, name: String, default: Int, min: Int, max: Int): Int {
        val raw = req.query(name) ?: return default
        val v = raw.toIntOrNull()
        if (v == null) {
            error(name, "int_parsing", "Input should be a valid integer")
            return default
        }
        if (v < min) error(name, "greater_than_equal", "Input should be greater than or equal to $min")
        if (v > max) error(name, "less_than_equal", "Input should be less than or equal to $max")
        return v.coerceIn(min, max)
    }

    fun queryString(req: DemoRequest, name: String, required: Boolean = false, minLength: Int = 0, maxLength: Int = Int.MAX_VALUE): String? {
        val v = req.query(name)
        if (v == null) {
            if (required) error(name, "missing", "Field required")
            return null
        }
        return lengthCheck(name, v, minLength, maxLength)
    }

    fun queryEnum(req: DemoRequest, name: String, allowed: Set<String>, default: String?): String? {
        val v = req.query(name) ?: return default
        if (v !in allowed) {
            error(name, "literal_error", "Input should be ${allowed.joinToString(" or ") { "'$it'" }}")
            return default
        }
        return v
    }

    fun queryUuid(req: DemoRequest, name: String, required: Boolean = false): String? {
        val v = req.query(name)
        if (v == null) {
            if (required) error(name, "missing", "Field required")
            return null
        }
        return uuid(name, v)
    }

    fun queryUuidList(req: DemoRequest, name: String, maxItems: Int): List<String> {
        val values = req.queryAll(name)
        if (values.size > maxItems) error(name, "too_long", "List should have at most $maxItems items")
        return values.mapNotNull { uuid(name, it) }
    }

    fun queryBool(req: DemoRequest, name: String, default: Boolean): Boolean {
        val v = req.query(name) ?: return default
        return when (v.lowercase()) {
            "true", "1", "yes", "on" -> true
            "false", "0", "no", "off" -> false
            else -> {
                error(name, "bool_parsing", "Input should be a valid boolean")
                default
            }
        }
    }

    fun queryDateTime(req: DemoRequest, name: String): Instant? {
        val v = req.query(name) ?: return null
        return parseDateTime(name, v)
    }

    fun pathUuid(name: String, value: String): String = uuid(name, value) ?: ""

    // --- JSON bodies ----------------------------------------------------------------------------

    fun body(req: DemoRequest): JsonObject {
        val bytes = req.body
        if (bytes == null || bytes.isEmpty()) {
            error("body", "missing", "Field required")
            return JsonObject(emptyMap())
        }
        val element = try {
            DemoJson.parseToJsonElement(bytes.toString(Charsets.UTF_8))
        } catch (e: Exception) {
            error("body", "json_invalid", "JSON decode error")
            return JsonObject(emptyMap())
        }
        if (element !is JsonObject) {
            error("body", "model_attributes_type", "Input should be a valid dictionary or object")
            return JsonObject(emptyMap())
        }
        return element
    }

    fun has(obj: JsonObject, name: String): Boolean = obj.containsKey(name)

    fun str(
        obj: JsonObject,
        name: String,
        required: Boolean,
        minLength: Int = 0,
        maxLength: Int = Int.MAX_VALUE,
        pattern: Regex? = null,
        nullable: Boolean = !required,
    ): String? {
        val e = obj[name]
        if (e == null || e is JsonNull) {
            if (required || (e is JsonNull && !nullable)) error(name, "missing", "Field required")
            return null
        }
        if (e !is JsonPrimitive || !e.isString) {
            error(name, "string_type", "Input should be a valid string")
            return null
        }
        val v = lengthCheck(name, e.content, minLength, maxLength) ?: return null
        if (pattern != null && !pattern.containsMatchIn(v)) {
            error(name, "string_pattern_mismatch", "String should match pattern '${pattern.pattern}'")
            return null
        }
        return v
    }

    fun enumStr(obj: JsonObject, name: String, allowed: Set<String>, required: Boolean): String? {
        val v = str(obj, name, required) ?: return null
        if (v !in allowed) {
            error(name, "literal_error", "Input should be ${allowed.joinToString(" or ") { "'$it'" }}")
            return null
        }
        return v
    }

    fun uuidField(obj: JsonObject, name: String, required: Boolean): String? {
        val v = str(obj, name, required) ?: return null
        return uuid(name, v)
    }

    fun double(
        obj: JsonObject,
        name: String,
        required: Boolean,
        min: Double = -Double.MAX_VALUE,
        max: Double = Double.MAX_VALUE,
        exclusiveMin: Double? = null,
    ): Double? {
        val e = obj[name]
        if (e == null || e is JsonNull) {
            if (required) error(name, "missing", "Field required")
            return null
        }
        val v = (e as? JsonPrimitive)?.takeIf { !it.isString }?.doubleOrNull
        if (v == null) {
            error(name, "float_type", "Input should be a valid number")
            return null
        }
        if (exclusiveMin != null && v <= exclusiveMin) {
            error(name, "greater_than", "Input should be greater than $exclusiveMin")
            return null
        }
        return rangeD(name, v, min, max)
    }

    fun int(obj: JsonObject, name: String, required: Boolean, allowed: Set<Long>? = null): Long? {
        val e = obj[name]
        if (e == null || e is JsonNull) {
            if (required) error(name, "missing", "Field required")
            return null
        }
        val v = (e as? JsonPrimitive)?.takeIf { !it.isString }?.longOrNull
        if (v == null) {
            error(name, "int_type", "Input should be a valid integer")
            return null
        }
        if (allowed != null && v !in allowed) {
            error(name, "literal_error", "Input should be ${allowed.joinToString(" or ")}")
            return null
        }
        return v
    }

    fun bool(obj: JsonObject, name: String, required: Boolean): Boolean? {
        val e = obj[name]
        if (e == null || e is JsonNull) {
            if (required) error(name, "missing", "Field required")
            return null
        }
        val v = (e as? JsonPrimitive)?.takeIf { !it.isString }?.booleanOrNull
        if (v == null) error(name, "bool_type", "Input should be a valid boolean")
        return v
    }

    fun dateTime(obj: JsonObject, name: String, required: Boolean): Instant? {
        val v = str(obj, name, required) ?: return null
        return parseDateTime(name, v)
    }

    fun enumList(obj: JsonObject, name: String, allowed: Set<String>): List<String>? {
        val e: JsonElement = obj[name] ?: return null
        if (e is JsonNull) return null
        if (e !is JsonArray) {
            error(name, "list_type", "Input should be a valid list")
            return null
        }
        val out = mutableListOf<String>()
        e.forEachIndexed { i, item ->
            val s = (item as? JsonPrimitive)?.takeIf { it.isString }?.content
            if (s == null || s !in allowed) {
                error("$name.$i", "literal_error", "Input should be ${allowed.joinToString(" or ") { "'$it'" }}")
            } else {
                out += s
            }
        }
        return out
    }

    // --- helpers --------------------------------------------------------------------------------

    private fun rangeD(name: String, v: Double, min: Double, max: Double): Double? {
        if (v < min) {
            error(name, "greater_than_equal", "Input should be greater than or equal to ${fmt(min)}")
            return null
        }
        if (v > max) {
            error(name, "less_than_equal", "Input should be less than or equal to ${fmt(max)}")
            return null
        }
        return v
    }

    private fun lengthCheck(name: String, v: String, minLength: Int, maxLength: Int): String? {
        if (v.length < minLength) {
            error(name, "string_too_short", "String should have at least $minLength characters")
            return null
        }
        if (v.length > maxLength) {
            error(name, "string_too_long", "String should have at most $maxLength characters")
            return null
        }
        return v
    }

    private fun uuid(name: String, v: String): String? = try {
        UUID.fromString(v).toString().takeIf { it.equals(v, ignoreCase = true) && v.length == 36 }
            ?: run { error(name, "uuid_parsing", "Input should be a valid UUID"); null }
    } catch (e: IllegalArgumentException) {
        error(name, "uuid_parsing", "Input should be a valid UUID")
        null
    }

    private fun parseDateTime(name: String, v: String): Instant? = try {
        OffsetDateTime.parse(v).toInstant()
    } catch (e: DateTimeParseException) {
        error(name, "datetime_parsing", "Input should be a valid datetime with a timezone")
        null
    }

    private fun fmt(d: Double): String = if (d == d.toLong().toDouble()) d.toLong().toString() else d.toString()
}
