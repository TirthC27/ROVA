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
import com.rova.core.model.CrowdLevel

/** Semantic colour for a crowd level. Never a brand accent. */
@Composable
fun crowdColor(level: CrowdLevel): Color = when (level) {
    CrowdLevel.LOW -> RovaTheme.semantic.crowdLow
    CrowdLevel.MODERATE -> RovaTheme.semantic.crowdModerate
    CrowdLevel.HIGH -> RovaTheme.semantic.crowdHigh
    CrowdLevel.UNKNOWN -> RovaTheme.semantic.crowdUnknown
}

/**
 * Crowd badge: semantic colour dot plus a text label (colour is never the only signal).
 * Unavailable/insufficient data is labelled as such, never as "Low".
 */
@Composable
fun CrowdBadge(condition: CrowdCondition?, modifier: Modifier = Modifier) {
    val usable = condition?.isUsable == true
    val level = if (usable) condition!!.level else CrowdLevel.UNKNOWN
    val label = if (usable) {
        stringResource(
            when (level) {
                CrowdLevel.LOW -> R.string.rova_ds_crowd_low
                CrowdLevel.MODERATE -> R.string.rova_ds_crowd_moderate
                CrowdLevel.HIGH -> R.string.rova_ds_crowd_high
                CrowdLevel.UNKNOWN -> R.string.rova_ds_crowd_unknown
            },
        )
    } else {
        stringResource(R.string.rova_ds_crowd_unknown)
    }
    val qualifier = when (condition?.classification) {
        CrowdClassification.ESTIMATED -> stringResource(R.string.rova_ds_crowd_estimated)
        CrowdClassification.PREDICTED -> stringResource(R.string.rova_ds_crowd_predicted)
        else -> null
    }
    val text = if (qualifier != null && usable) "$label · $qualifier" else label
    Row(
        modifier = modifier
            .background(RovaTheme.colors.surfaceCard, RovaTheme.shapes.pill)
            .padding(horizontal = 10.dp, vertical = 6.dp)
            .semantics(mergeDescendants = true) { contentDescription = text },
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(6.dp),
    ) {
        Box(Modifier.size(8.dp).background(crowdColor(level), CircleShape))
        Text(text = text, style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
    }
}
