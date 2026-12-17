package com.rova.core.network.crowd

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.model.Coordinates
import com.rova.core.network.call.Timestamps
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.CrowdObservationBatchDto
import com.rova.core.network.dto.CrowdObservationReceiptDto
import com.rova.core.network.dto.CrowdObservationSampleDto
import com.rova.core.network.dto.GeoPointDto
import com.rova.core.network.http.IdempotencyKeyInterceptor
import com.rova.core.network.mapper.AreaQuery
import com.rova.core.network.service.CrowdObservationService
import java.time.Instant
import javax.inject.Inject

/** One location sample the user agreed to contribute. Never logged. */
data class CrowdSample(val observedAt: Instant, val coordinates: Coordinates, val accuracyMeters: Double?) {
    override fun toString(): String = "CrowdSample(<redacted>)"
}

/**
 * The only way to call the ingestion endpoint `POST /crowds/observations`.
 *
 * Without recorded consent nothing is sent and the result is
 * `RovaError.Forbidden("consent_required")`. Coordinates are rounded to 4 decimal places
 * (about 11 m) before they leave the device, and batches are capped at the contract's 100 samples.
 * The caller supplies [idempotencyKey] and reuses it when retrying the same batch.
 */
class CrowdContributionClient @Inject constructor(
    private val service: CrowdObservationService,
) {
    suspend fun submit(
        consentGranted: Boolean,
        consentVersion: String?,
        samples: List<CrowdSample>,
        idempotencyKey: String = IdempotencyKeyInterceptor.newKey(),
    ): DataResult<CrowdObservationReceiptDto> {
        if (!consentGranted || consentVersion.isNullOrBlank()) {
            return DataResult.Failure(RovaError.Forbidden(CONSENT_REQUIRED, "Crowd contribution consent not granted"))
        }
        if (samples.isEmpty()) {
            return DataResult.Failure(RovaError.Validation("No samples", mapOf("samples" to "At least one sample is required")))
        }
        if (samples.size > MAX_SAMPLES) {
            return DataResult.Failure(RovaError.Validation("Too many samples", mapOf("samples" to "At most $MAX_SAMPLES samples")))
        }
        val body = CrowdObservationBatchDto(
            consentVersion = consentVersion,
            samples = samples.map { sample ->
                CrowdObservationSampleDto(
                    observedAt = Timestamps.format(sample.observedAt),
                    location = GeoPointDto(
                        lat = AreaQuery.round(sample.coordinates.latitude, AreaQuery.OBSERVATION_DECIMALS),
                        lon = AreaQuery.round(sample.coordinates.longitude, AreaQuery.OBSERVATION_DECIMALS),
                    ),
                    accuracyM = sample.accuracyMeters?.takeIf { it >= 0 },
                )
            },
        )
        return safeApiCall({ service.submit(body, idempotencyKey) })
    }

    companion object {
        const val CONSENT_REQUIRED = "consent_required"
        const val MAX_SAMPLES = 100
    }
}
