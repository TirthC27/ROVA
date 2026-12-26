package com.rova.core.designsystem.component

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.CrowdLevel
import com.rova.core.model.displayState

/** Semantic colour for a crowd level. Never a brand accent. */
@Composable
fun crowdColor(level: CrowdLevel): Color = when (level) {
    CrowdLevel.LOW -> RovaTheme.semantic.crowdLow
    CrowdLevel.MODERATE -> RovaTheme.semantic.crowdModerate
    CrowdLevel.HIGH -> RovaTheme.semantic.crowdHigh
    CrowdLevel.UNKNOWN -> RovaTheme.semantic.crowdUnknown
}

/**
 * Bar gauge from the Quiet Nearby references. The number of filled bars follows the level only
 * (no intensity field exists, CC-11): low 3, moderate 6, high 10 of 10. Unknown fills none.
 * Decorative: always pair it with a text label.
 */
@Composable
fun RovaCrowdMeter(
    level: CrowdLevel,
    modifier: Modifier = Modifier,
    barWidth: androidx.compose.ui.unit.Dp = 4.dp,
    maxHeight: androidx.compose.ui.unit.Dp = 14.dp,
    emptyColor: Color = RovaTheme.colors.accentMuted.copy(alpha = 0.6f),
) {
    val filled = when (level) {
        CrowdLevel.LOW -> 3
        CrowdLevel.MODERATE -> 6
        CrowdLevel.HIGH -> 10
        CrowdLevel.UNKNOWN -> 0
    }
    val color = crowdColor(level)
    Row(modifier, horizontalArrangement = Arrangement.spacedBy(2.dp), verticalAlignment = Alignment.Bottom) {
        repeat(10) { i ->
            val h = maxHeight * (0.35f + 0.65f * i / 9f)
            Box(
                Modifier
                    .size(width = barWidth, height = h)
                    .background(if (i < filled) color else emptyColor, androidx.compose.foundation.shape.RoundedCornerShape(1.dp)),
            )
        }
    }
}

/** The words for a crowd state. A typical or closed state never reads as current activity. */
@Composable
fun crowdStateLabel(state: CrowdDisplayState): String = stringResource(
    when (state) {
        is CrowdDisplayState.Live -> levelRes(state.level)
        is CrowdDisplayState.Rova -> levelRes(state.level)
        is CrowdDisplayState.Typical -> when (state.level) {
            CrowdLevel.LOW -> R.string.rova_ds_crowd_typically_quiet
            CrowdLevel.MODERATE -> R.string.rova_ds_crowd_typically_moderate
            CrowdLevel.HIGH -> R.string.rova_ds_crowd_typically_busy
            CrowdLevel.UNKNOWN -> R.string.rova_ds_crowd_unknown
        }
        CrowdDisplayState.Closed -> R.string.rova_ds_crowd_closed
        CrowdDisplayState.TypicallyClosed -> R.string.rova_ds_crowd_typically_closed
        CrowdDisplayState.TemporarilyUnavailable -> R.string.rova_ds_crowd_temporarily_unavailable
        CrowdDisplayState.Unavailable -> R.string.rova_ds_crowd_unknown
    },
)

private fun levelRes(level: CrowdLevel): Int = when (level) {
    CrowdLevel.LOW -> R.string.rova_ds_crowd_low
    CrowdLevel.MODERATE -> R.string.rova_ds_crowd_moderate
    CrowdLevel.HIGH -> R.string.rova_ds_crowd_high
    CrowdLevel.UNKNOWN -> R.string.rova_ds_crowd_unknown
}

/**
 * Crowd badge: semantic colour dot plus a text label (colour is never the only signal).
 * Unavailable/insufficient data is labelled as such, never as "Low". Only a current value is coloured.
 */
@Composable
fun CrowdBadge(condition: CrowdCondition?, modifier: Modifier = Modifier) {
    val state = condition.displayState()
    val label = crowdStateLabel(state)
    val qualifier = when (condition?.classification) {
        CrowdClassification.ESTIMATED -> stringResource(R.string.rova_ds_crowd_estimated)
        CrowdClassification.PREDICTED -> stringResource(R.string.rova_ds_crowd_predicted)
        else -> null
    }
    val text = when {
        state is CrowdDisplayState.Live -> "${stringResource(R.string.rova_ds_crowd_live)} · $label"
        state is CrowdDisplayState.Rova && qualifier != null -> "$label · $qualifier"
        else -> label
    }
    Row(
        modifier = modifier
            .background(RovaTheme.colors.surfaceCard, RovaTheme.shapes.pill)
            .padding(horizontal = 10.dp, vertical = 6.dp)
            .semantics(mergeDescendants = true) { contentDescription = text },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(Modifier.size(8.dp).background(crowdColor(state.currentLevel ?: CrowdLevel.UNKNOWN), CircleShape))
        Text(text = text, style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
    }
}
