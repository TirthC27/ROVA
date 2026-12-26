package com.rova.feature.quietnearby

import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CalendarToday
import androidx.compose.material.icons.outlined.Close
import androidx.compose.material3.FilledTonalIconButton
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaSegmentOption
import com.rova.core.designsystem.component.RovaSegmentedControl
import com.rova.core.designsystem.component.RovaSkeleton
import com.rova.core.designsystem.component.crowdColor
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.CommunityBand
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdLevel
import com.rova.core.model.PredictionDay
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.ui.UiStateContent
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

data class CrowdInsightsActions(
    val onDismiss: () -> Unit,
    val onUpgrade: (PlusUpgradeRoute) -> Unit,
    val onSignIn: () -> Unit,
)

/**
 * Crowd insights (INV-QN-03), drawn as a bottom sheet inside a dialog destination. The current
 * crowd is free; the forecast area is Plus-only and replaced by a compact prompt when locked.
 */
@Composable
fun CrowdInsightsRouteSheet(actions: CrowdInsightsActions, viewModel: CrowdInsightsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    CrowdInsightsSheet(
        state = state,
        actions = actions,
        onSelectDay = viewModel::selectDay,
        onRetry = viewModel::retry,
        onUpgrade = { actions.onUpgrade(viewModel.upgradeRoute()) },
    )
}

@Composable
fun CrowdInsightsSheet(
    state: CrowdInsightsUiState,
    actions: CrowdInsightsActions,
    onSelectDay: (PredictionDay) -> Unit,
    onRetry: () -> Unit,
    onUpgrade: () -> Unit,
) {
    Box(Modifier.fillMaxSize()) {
        // Tapping the scrim dismisses, as the system sheet would.
        Box(
            Modifier
                .fillMaxSize()
                .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = actions.onDismiss),
        )
        Column(
            Modifier
                .align(Alignment.BottomCenter)
                .statusBarsPadding()
                .padding(top = 48.dp)
                .fillMaxWidth()
                // Taps inside the sheet must not reach the dismissing scrim behind it.
                .pointerInput(Unit) { detectTapGestures { } }
                .background(RovaTheme.colors.surface, RoundedCornerShape(topStart = 28.dp, topEnd = 28.dp))
                .navigationBarsPadding()
                .padding(horizontal = 20.dp),
        ) {
            Box(
                Modifier
                    .padding(top = 10.dp)
                    .align(Alignment.CenterHorizontally)
                    .size(width = 40.dp, height = 4.dp)
                    .background(RovaTheme.colors.outline, CircleShape),
            )
            Row(Modifier.fillMaxWidth().padding(top = 20.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(
                    stringResource(R.string.ci_title),
                    style = RovaTheme.typography.headline,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.weight(1f),
                )
                FilledTonalIconButton(onClick = actions.onDismiss) {
                    Icon(Icons.Outlined.Close, contentDescription = stringResource(R.string.ci_close))
                }
            }
            Column(Modifier.verticalScroll(rememberScrollState()).padding(bottom = 24.dp), verticalArrangement = Arrangement.spacedBy(16.dp)) {
                UiStateContent(state = state.place, onRetry = onRetry, onSignIn = actions.onSignIn) { place ->
                    Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
                        Column(Modifier.padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
                            Text(place.name, style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
                            CrowdSummary(place.crowd)
                            place.community?.let { CommunityLine(it) }
                        }
                        ForecastSlot(state, place.timezone, onSelectDay, onRetry, onUpgrade, actions.onSignIn)
                    }
                }
            }
        }
    }
}

@Composable
private fun CommunityLine(band: CommunityBand) {
    val range = when (band) {
        CommunityBand.FROM_10 -> R.string.ci_community_band_10
        CommunityBand.FROM_25 -> R.string.ci_community_band_25
        CommunityBand.FROM_100 -> R.string.ci_community_band_100
    }
    Text(
        stringResource(R.string.ci_community_activity, stringResource(range)),
        style = RovaTheme.typography.labelSmall,
        color = RovaTheme.colors.textSecondary,
    )
}

@Composable
private fun ForecastSlot(
    state: CrowdInsightsUiState,
    timezone: String?,
    onSelectDay: (PredictionDay) -> Unit,
    onRetry: () -> Unit,
    onUpgrade: () -> Unit,
    onSignIn: () -> Unit,
) {
    when (val forecast = state.forecast) {
        ForecastState.Checking -> RovaSkeleton(Modifier.fillMaxWidth().height(120.dp))
        ForecastState.Locked -> LockedPrompt(onUpgrade)
        ForecastState.OfflineExpired -> Message(stringResource(R.string.ci_offline_expired), onRetry)
        ForecastState.AccessUnknown -> Message(stringResource(R.string.ci_unknown_access), onRetry)
        else -> Column(verticalArrangement = Arrangement.spacedBy(16.dp)) {
            RovaSegmentedControl(
                options = listOf(
                    RovaSegmentOption(PredictionDay.TODAY, stringResource(R.string.ci_today)),
                    RovaSegmentOption(PredictionDay.TOMORROW, stringResource(R.string.ci_tomorrow)),
                ),
                selected = state.day,
                onSelect = onSelectDay,
                modifier = Modifier.fillMaxWidth(),
            )
            when (forecast) {
                ForecastState.Loading -> RovaSkeleton(Modifier.fillMaxWidth().height(120.dp))
                is ForecastState.Available -> ForecastContent(forecast.forecast, zoneOf(timezone))
                is ForecastState.Unavailable -> Message(unavailableText(forecast.reason), onRetry = null)
                ForecastState.Offline -> Message(stringResource(R.string.ci_forecast_offline), onRetry)
                ForecastState.SessionExpired -> Message(stringResource(R.string.ci_sign_in_again), onSignIn, stringResource(R.string.qn_sign_in))
                is ForecastState.Failed -> Message(stringResource(R.string.ci_forecast_error), onRetry)
                else -> Unit
            }
        }
    }
}

@Composable
private fun unavailableText(reason: String?): String = when (reason) {
    "insufficient_history", "insufficient_sample" -> stringResource(R.string.ci_reason_insufficient_history)
    "failed_validation" -> stringResource(R.string.ci_reason_failed_validation)
    else -> stringResource(R.string.ci_forecast_unavailable)
}

private fun zoneOf(timezone: String?): ZoneId =
    timezone?.let { runCatching { ZoneId.of(it) }.getOrNull() } ?: ZoneId.systemDefault()

@Composable
private fun ForecastContent(forecast: CrowdForecast, zone: ZoneId) {
    val hourFormat = remember(zone) { DateTimeFormatter.ofPattern("h a").withZone(zone) }
    val timeFormat = remember(zone) { DateTimeFormatter.ofLocalizedTime(FormatStyle.SHORT).withZone(zone) }
    Column(verticalArrangement = Arrangement.spacedBy(12.dp)) {
        Text(stringResource(R.string.ci_expected_crowd), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
        if (forecast.windows.isEmpty()) {
            Message(stringResource(R.string.ci_forecast_unavailable), onRetry = null)
        } else {
            Row(
                Modifier.fillMaxWidth().heightIn(min = 110.dp),
                horizontalArrangement = Arrangement.spacedBy(6.dp),
                verticalAlignment = Alignment.Bottom,
            ) {
                forecast.windows.forEach { window ->
                    val time = hourFormat.format(window.windowStart)
                    val levelText = legendLabel(window.level)
                    val description = stringResource(R.string.ci_bar_description, time, levelText)
                    Column(
                        Modifier.weight(1f).semantics(mergeDescendants = true) { contentDescription = description },
                        horizontalAlignment = Alignment.CenterHorizontally,
                    ) {
                        // No relative-intensity field exists: the height follows the level only (CC-11).
                        Box(
                            Modifier
                                .fillMaxWidth()
                                .height(barHeight(window.level))
                                .background(crowdColor(window.level), RoundedCornerShape(topStart = 8.dp, topEnd = 8.dp)),
                        )
                        Text(time, style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary, maxLines = 1)
                    }
                }
            }
            Legend()
        }
        forecast.bestTime?.let { best ->
            RovaCard(Modifier.fillMaxWidth()) {
                Row(Modifier.padding(14.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                    Box(Modifier.size(42.dp).background(RovaTheme.semantic.success.copy(alpha = 0.2f), CircleShape), contentAlignment = Alignment.Center) {
                        Icon(Icons.Outlined.CalendarToday, contentDescription = null, tint = RovaTheme.semantic.success)
                    }
                    Column {
                        Text(stringResource(R.string.ci_best_time), style = RovaTheme.typography.label, color = RovaTheme.colors.textPrimary)
                        Text(
                            "${timeFormat.format(best.start)} – ${timeFormat.format(best.end)}",
                            style = RovaTheme.typography.title,
                            color = RovaTheme.colors.textPrimary,
                        )
                    }
                }
            }
        }
        Text(
            stringResource(R.string.ci_footnote),
            style = RovaTheme.typography.labelSmall,
            color = RovaTheme.colors.textSecondary,
            modifier = Modifier.align(Alignment.CenterHorizontally),
        )
    }
}

private fun barHeight(level: CrowdLevel): Dp = when (level) {
    CrowdLevel.LOW -> 32.dp
    CrowdLevel.MODERATE -> 60.dp
    CrowdLevel.HIGH -> 88.dp
    CrowdLevel.UNKNOWN -> 0.dp
}

@Composable
private fun legendLabel(level: CrowdLevel): String = stringResource(
    when (level) {
        CrowdLevel.LOW -> R.string.ci_legend_low
        CrowdLevel.MODERATE -> R.string.ci_legend_moderate
        CrowdLevel.HIGH -> R.string.ci_legend_high
        CrowdLevel.UNKNOWN -> R.string.qn_crowd_unavailable
    },
)

@Composable
private fun Legend() {
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(16.dp, Alignment.CenterHorizontally)) {
        listOf(CrowdLevel.LOW, CrowdLevel.MODERATE, CrowdLevel.HIGH).forEach { level ->
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                Box(Modifier.size(12.dp).background(crowdColor(level), RoundedCornerShape(3.dp)))
                Text(legendLabel(level), style = RovaTheme.typography.labelSmall, color = RovaTheme.colors.textPrimary)
            }
        }
    }
}

@Composable
private fun LockedPrompt(onUpgrade: () -> Unit) {
    RovaCard(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(stringResource(R.string.ci_locked_title), style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
            Text(stringResource(R.string.ci_locked_body), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
            RovaPrimaryButton(text = stringResource(R.string.ci_locked_action), onClick = onUpgrade, modifier = Modifier.fillMaxWidth())
        }
    }
}

@Composable
private fun Message(text: String, onRetry: (() -> Unit)?, actionLabel: String = stringResource(R.string.ci_retry)) {
    Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
        Text(text, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
        if (onRetry != null) {
            RovaSecondaryButton(text = actionLabel, onClick = onRetry, modifier = Modifier.width(160.dp))
        }
    }
}
