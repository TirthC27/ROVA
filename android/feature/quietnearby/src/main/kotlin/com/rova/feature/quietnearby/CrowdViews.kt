package com.rova.feature.quietnearby

import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R as DsR
import com.rova.core.designsystem.component.CrowdBadge
import androidx.compose.ui.unit.sp
import com.rova.core.model.CrowdLevel
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.crowdStateLabel
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.creditsBestTime
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

/**
 * Current crowd with its basis, confidence and as-of time. Unavailable data shows
 * "Crowd data unavailable" and the server reason, never a level.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun CrowdSummary(condition: CrowdCondition?, modifier: Modifier = Modifier) {
    val facts = crowdFacts(condition)
    Column(modifier, verticalArrangement = Arrangement.spacedBy(4.dp)) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            // Same expiry timer as reading(), so an open sheet drops the level at valid_until.
            val expired = androidx.compose.runtime.produceState(false, condition) {
                value = false
                val until = condition?.validUntil ?: return@produceState
                kotlinx.coroutines.delay(java.time.Duration.between(java.time.Instant.now(), until).toMillis().coerceAtLeast(0) + 1)
                value = true
            }
            if (!expired.value && condition?.currentLevelAt(java.time.Instant.now()) != null) {
                CrowdBadge(condition)
            } else {
                RovaPillTag(crowdStateLabel(facts.state), style = RovaTagStyle.Surface)
            }
            facts.confidence?.takeUnless { facts.stale }?.let { RovaPillTag(confidenceLabel(it), style = RovaTagStyle.Muted) }
        }
        CrowdSourceNotes(condition, facts.state)
        CrowdFootnote(facts)
    }
}

// The API supplies only low / moderate / high. Reserve the extremes for explicit intensities.
internal fun segmentCount(level: CrowdLevel?, intensity: Int? = null): Int =
    intensity?.takeIf { it in -2..2 }?.plus(3) ?: when (level) {
        CrowdLevel.LOW -> 2
        CrowdLevel.MODERATE -> 3
        CrowdLevel.HIGH -> 4
        else -> 0
    }

/** [credit] is the BestTime.app credit, required next to provider data (contract 0.8.0). */
internal data class Reading(val count: Int, val label: String, val color: Color, val source: String?, val credit: String? = null)

@Composable
internal fun reading(condition: CrowdCondition?): Reading {
    val expired = androidx.compose.runtime.produceState(false, condition) {
        value = false
        val until = condition?.validUntil ?: return@produceState
        kotlinx.coroutines.delay(java.time.Duration.between(java.time.Instant.now(), until).toMillis().coerceAtLeast(0) + 1)
        value = true
    }
    val facts = crowdFacts(condition)
    val now = java.time.Instant.now()
    val expiredNow = expired.value || condition?.validUntil?.let { now.isAfter(it) } == true
    val count = crowdMeterCount(condition, expiredNow, now)
    val semantic = RovaTheme.semantic
    val color = when (count) {
        1, 2 -> semantic.crowdLow
        3 -> semantic.crowdModerate
        4 -> RovaTheme.colors.primaryStrong
        5 -> semantic.crowdHigh
        else -> RovaTheme.colors.textSecondary
    }
    val state = facts.state
    // A typical, closed or temporarily unavailable state says why there is no current level.
    val label = if (count == 0 && state != CrowdDisplayState.Unavailable) crowdStateLabel(state)
        else listOf("No data", "Very quiet", "Quiet", "Moderate", "Busy", "Very busy")[count]
    val source = when {
        count > 0 && state is CrowdDisplayState.Live -> stringResource(DsR.string.rova_ds_crowd_live)
        (state as? CrowdDisplayState.Typical)?.liveTemporarilyUnavailable == true ->
            stringResource(DsR.string.rova_ds_crowd_temporarily_unavailable)
        else -> crowdSourceLabel(condition, expiredNow)
    }
    val credit = if (condition.creditsBestTime(now)) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null
    return Reading(count, label, color, source, credit)
}

/** Where a shown ROVA level comes from. Provider live readings are labelled by [reading]. */
internal fun crowdSourceLabel(condition: CrowdCondition?, expired: Boolean): String? {
    if (condition == null || !condition.isUsable || condition.validUntil == null) return null
    return when {
        expired -> "Expired"
        condition.basis == CrowdBasis.SIMULATED -> "Demo"
        condition.classification == CrowdClassification.PREDICTED ||
            condition.basis == CrowdBasis.HISTORICAL_MODEL -> "Typical"
        condition.classification == CrowdClassification.OBSERVED && condition.basis == CrowdBasis.AUTHORIZED_SOURCE -> "Observed"
        condition.classification == CrowdClassification.ESTIMATED && condition.basis == CrowdBasis.ROVA_CONTRIBUTOR_SAMPLE -> "Estimated"
        else -> null
    }
}

internal fun crowdMeterCount(condition: CrowdCondition?, expired: Boolean, now: Instant): Int =
    if (expired || condition?.currentLevelAt(now) == null) 0 else segmentCount(condition.level)

/** "Live data temporarily unavailable" beside a typical value, and the BestTime.app credit. */
@Composable
private fun CrowdSourceNotes(condition: CrowdCondition?, state: CrowdDisplayState) {
    val lines = listOfNotNull(
        if ((state as? CrowdDisplayState.Typical)?.liveTemporarilyUnavailable == true) {
            stringResource(DsR.string.rova_ds_crowd_temporarily_unavailable)
        } else null,
        if (condition.creditsBestTime()) stringResource(DsR.string.rova_ds_crowd_besttime_credit) else null,
    )
    lines.forEach { Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary) }
}

@Composable
internal fun HeroCrowdBadge(condition: CrowdCondition?, compact: Boolean = false) {
    val reading = reading(condition)
    Row(Modifier.background(Color.Black.copy(.74f), RoundedCornerShape(11.dp))
        .padding(horizontal = 9.dp, vertical = 5.dp).semantics(mergeDescendants = true) {},
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Column {
            Text(reading.label, color = Color.White, fontSize = 12.sp, lineHeight = 14.sp,
                fontWeight = androidx.compose.ui.text.font.FontWeight.Bold)
            reading.source?.let { Text(it, color = Color.White.copy(.87f), fontSize = 10.sp, lineHeight = 11.sp) }
            reading.credit?.let { Text(it, color = Color.White.copy(.87f), fontSize = 10.sp, lineHeight = 11.sp) }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(3.dp)) {
            repeat(5) { index ->
                androidx.compose.foundation.layout.Box(Modifier.size(if (compact) 9.dp else 11.dp, 4.dp)
                    .background(if (index < reading.count) reading.color else Color.White.copy(.32f), RoundedCornerShape(50)))
            }
        }
    }
}

/** One quiet line of crowd provenance: basis, confidence and as-of time (or why it is missing). */
@Composable
internal fun CrowdFactsLine(condition: CrowdCondition?, modifier: Modifier = Modifier) {
    val facts = crowdFacts(condition)
    val parts = listOfNotNull(
        facts.confidence?.let { confidenceLabel(it) },
        facts.asOf?.let {
            stringResource(if (facts.stale) R.string.qn_crowd_stale_as_of else R.string.qn_crowd_as_of, crowdTimeFormatter.format(it))
        },
        facts.unavailableReason?.let { reasonText(it) },
    )
    if (parts.isNotEmpty()) {
        Text(parts.joinToString(" · "), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary, modifier = modifier)
    }
}

@Composable
internal fun CrowdFootnote(facts: CrowdFacts) {
    val lines = listOfNotNull(
        facts.asOf?.let {
            stringResource(if (facts.stale) R.string.qn_crowd_stale_as_of else R.string.qn_crowd_as_of, crowdTimeFormatter.format(it))
        },
        // A typical, closed or temporary state already says why there is no current value.
        facts.unavailableReason?.takeIf { facts.state == CrowdDisplayState.Unavailable }?.let { reasonText(it) },
    )
    lines.forEach { Text(it, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textSecondary) }
}

@Composable
internal fun confidenceLabel(level: ConfidenceLevel): String = stringResource(
    when (level) {
        ConfidenceLevel.LOW -> R.string.qn_crowd_confidence_low
        ConfidenceLevel.MEDIUM -> R.string.qn_crowd_confidence_medium
        ConfidenceLevel.HIGH -> R.string.qn_crowd_confidence_high
    },
)

/** Known server reason codes get plain wording; unknown codes add nothing beyond "unavailable". */
@Composable
private fun reasonText(code: String): String? = when (code) {
    "insufficient_sample", "insufficient_evidence", "insufficient_history" -> stringResource(R.string.qn_crowd_reason_insufficient)
    "no_recent_data", "not_provided" -> stringResource(R.string.qn_crowd_reason_no_recent)
    "stale" -> stringResource(R.string.qn_crowd_reason_stale)
    else -> null
}

internal val crowdTimeFormatter: DateTimeFormatter =
    DateTimeFormatter.ofLocalizedDateTime(FormatStyle.SHORT).withZone(ZoneId.systemDefault())

internal fun formatKm(meters: Double): String = String.format(java.util.Locale.getDefault(), "%.1f", meters / 1000.0)
