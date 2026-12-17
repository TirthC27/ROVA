package com.rova.core.network.call

import com.rova.core.model.Freshness
import com.rova.core.network.dto.FreshnessDto
import java.time.Instant
import java.time.LocalDate
import java.time.OffsetDateTime
import java.time.format.DateTimeParseException

/** Response DTOs that carry the contract `freshness` object. [safeApiCall] reads it automatically. */
interface FreshnessCarrier {
    val freshness: FreshnessDto
}

/**
 * Contract `Freshness` to domain [Freshness]: `as_of` -> asOf, `stale_after` -> validUntil,
 * `generated_at` -> generatedAt, `max_age_seconds` -> maxAgeSeconds. Unparseable timestamps become null.
 */
fun FreshnessDto.toDomain(): Freshness = Freshness(
    asOf = Timestamps.parseOrNull(asOf),
    validUntil = Timestamps.parseOrNull(staleAfter),
    generatedAt = Timestamps.parseOrNull(generatedAt),
    maxAgeSeconds = maxAgeSeconds.takeIf { it >= 0 },
)

/**
 * When [Freshness.validUntil] is missing, the client may derive it from `generated_at +
 * max_age_seconds`, which is how long the server allows the response to be cached.
 */
fun Freshness.cacheableUntil(): Instant? =
    validUntil ?: generatedAt?.let { generated -> maxAgeSeconds?.let { generated.plusSeconds(it) } }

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

    fun parseDate(value: String, field: String): LocalDate = try {
        LocalDate.parse(value)
    } catch (_: DateTimeParseException) {
        throw ContractMappingException("Invalid date in '$field'")
    }

    /** Contract format: UTC ISO 8601, e.g. `2026-12-17T10:24:00Z`. */
    fun format(value: Instant): String = value.toString()
}
