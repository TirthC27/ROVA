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
import com.rova.core.designsystem.component.RovaCrowdMeter
import com.rova.core.model.CrowdLevel
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.CrowdCondition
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
            if (facts.level != null) {
                CrowdBadge(condition)
            } else {
                RovaPillTag(stringResource(R.string.qn_crowd_unavailable), style = RovaTagStyle.Surface)
            }
            facts.confidence?.let { RovaPillTag(confidenceLabel(it), style = RovaTagStyle.Muted) }
        }
        CrowdFootnote(facts)
    }
}

@Composable
private fun levelLabel(level: CrowdLevel?): String = stringResource(
    when (level) {
        CrowdLevel.LOW -> DsR.string.rova_ds_crowd_low
        CrowdLevel.MODERATE -> DsR.string.rova_ds_crowd_moderate
        CrowdLevel.HIGH -> DsR.string.rova_ds_crowd_high
        CrowdLevel.UNKNOWN, null -> R.string.qn_crowd_unavailable
    },
)

/** Frosted crowd panel on the hero photo (reference: "High Crowd" with the bar gauge). */
@Composable
internal fun HeroCrowdBadge(condition: CrowdCondition?, compact: Boolean = false) {
    val facts = crowdFacts(condition)
    val text = levelLabel(facts.level)
    Column(
        Modifier
            .background(Color.Black.copy(alpha = 0.48f), RoundedCornerShape(16.dp))
            .border(1.dp, Color.White.copy(alpha = 0.35f), RoundedCornerShape(16.dp))
            .padding(horizontal = 10.dp, vertical = 8.dp)
            .semantics(mergeDescendants = true) { contentDescription = text },
        verticalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Icon(Icons.Outlined.Groups, contentDescription = null, tint = RovaTheme.colors.onScrim, modifier = Modifier.size(18.dp))
            Text(text, style = RovaTheme.typography.label, color = RovaTheme.colors.onScrim)
        }
        facts.level?.let { RovaCrowdMeter(it, barWidth = 7.dp, maxHeight = if (compact) 12.dp else 17.dp, emptyColor = Color.White.copy(alpha = 0.45f)) }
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

/** Gauge plus level for compact cards (reference Nearby Favourites: bars and "High"). */
@Composable
internal fun CompactCrowd(condition: CrowdCondition?) {
    val facts = crowdFacts(condition)
    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        facts.level?.let { RovaCrowdMeter(it, barWidth = 2.dp, maxHeight = 12.dp) }
        val label = when (facts.level) {
            CrowdLevel.LOW -> R.string.qn_short_low
            CrowdLevel.MODERATE -> R.string.qn_short_moderate
            CrowdLevel.HIGH -> R.string.qn_short_high
            else -> R.string.qn_crowd_unavailable
        }
        Text(stringResource(label), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary, maxLines = 2)
    }
}

@Composable
internal fun CrowdFootnote(facts: CrowdFacts) {
    val lines = listOfNotNull(
        facts.asOf?.let {
            stringResource(if (facts.stale) R.string.qn_crowd_stale_as_of else R.string.qn_crowd_as_of, crowdTimeFormatter.format(it))
        },
        facts.unavailableReason?.let { reasonText(it) },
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
