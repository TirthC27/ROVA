package com.rova.core.network.call

import com.rova.core.model.Freshness
import java.time.Instant
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException

/** DTOs of cacheable responses expose the contract's `as_of` and `valid_until` fields. */
interface FreshnessDto {
    val asOf: String?
    val validUntil: String?
}

/** Converts `as_of` and `valid_until` into [Freshness]. Unparseable values become null. */
fun FreshnessDto.toFreshness(): Freshness = Freshness(
    asOf = Timestamps.parseOrNull(asOf),
    validUntil = Timestamps.parseOrNull(validUntil),
)

/** A required contract value could not be mapped to the domain model. */
class ContractMappingException(message: String) : IllegalArgumentException(message)

/** UTC ISO 8601 parsing for contract timestamps. Offsets other than `Z` are accepted defensively. */
object Timestamps {
    fun parseOrNull(value: String?): Instant? {
        if (value.isNullOrBlank()) return null
        return try {
            Instant.parse(value)
        } catch (_: DateTimeParseException) {
            try {
                OffsetDateTime.parse(value).toInstant()
            } catch (_: DateTimeParseException) {
                null
            }
        }
    }

    fun parse(value: String, field: String): Instant =
        parseOrNull(value) ?: throw ContractMappingException("Invalid timestamp in '$field'")

    fun format(value: Instant): String = value.toString()
}
