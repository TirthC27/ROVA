package com.rova.feature.quietnearby

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.component.CrowdBadge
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
            if (facts.simulated) RovaPillTag(stringResource(R.string.qn_crowd_simulated), style = RovaTagStyle.Muted)
            facts.confidence?.let { RovaPillTag(confidenceLabel(it), style = RovaTagStyle.Muted) }
        }
        CrowdFootnote(facts)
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
