package com.rova.feature.quietnearby

import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Photo
import java.time.Instant

/**
 * What a crowd label may say. Built only from contract fields: no percentages, travel times or
 * comparisons are derived on the client (CC-06, CC-11).
 */
data class CrowdFacts(
    /** Null when there is no usable evidence: render "unavailable", never LOW or "quiet". */
    val level: CrowdLevel?,
    val classification: CrowdClassification?,
    /** `basis = simulated` (demo backend): labelled as simulated, never as measured. */
    val simulated: Boolean,
    val confidence: ConfidenceLevel?,
    val asOf: Instant?,
    /** `valid_until` has passed: old values are never presented as current. */
    val stale: Boolean,
    /** Server reason code when unavailable (for example `insufficient_sample`). */
    val unavailableReason: String?,
)

fun crowdFacts(condition: CrowdCondition?, now: Instant = Instant.now()): CrowdFacts {
    val usable = condition?.isUsable == true
    return CrowdFacts(
        level = if (usable) condition!!.level else null,
        classification = condition?.classification,
        simulated = condition?.basis == CrowdBasis.SIMULATED,
        confidence = if (usable) condition!!.confidence else null,
        asOf = condition?.asOf,
        stale = condition?.isStaleAt(now) == true,
        unavailableReason = if (usable) null else condition?.unavailableReason,
    )
}

/** A licensed photo is shown only together with its credit (A-INV-04, CC-20). */
fun Photo.hasCredit(): Boolean = credit != null || !attribution.isNullOrBlank()

fun Photo.creditText(): String? {
    val parts = listOfNotNull(credit?.text?.takeIf { it.isNotBlank() } ?: attribution, credit?.licenseName ?: license)
    return parts.distinct().takeIf { it.isNotEmpty() }?.joinToString(" · ")
}
