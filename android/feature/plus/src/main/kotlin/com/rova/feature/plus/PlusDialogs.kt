package com.rova.feature.plus

import androidx.compose.foundation.layout.safeDrawingPadding
import com.rova.core.designsystem.component.RovaArtwork
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.ui.platform.LocalDensity
import android.app.Activity
import android.content.Context
import android.content.ContextWrapper
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Add
import androidx.compose.material.icons.filled.Check
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.filled.Remove
import androidx.compose.material.icons.outlined.Groups
import androidx.compose.material.icons.outlined.HourglassEmpty
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Terrain
import androidx.compose.material.icons.outlined.WarningAmber
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.brand.RovaPlusLockup
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.model.PlanKind
import com.rova.core.model.PlusFeature
import com.rova.core.navigation.LegalLinks
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.navigation.TripPassRoute
import com.rova.core.ui.UiStateContent
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

internal tailrec fun Context.findActivity(): Activity? = when (this) {
    is Activity -> this
    is ContextWrapper -> baseContext.findActivity()
    else -> null
}

/** Store launcher bound to the hosting Activity (needed by `BillingChannel.launchPurchase`). */
@Composable
internal fun rememberStoreLauncher(): StoreLauncher {
    val context = LocalContext.current
    return remember(context) {
        StoreLauncher { billing, productId, offerToken, quantity ->
            val activity = context.findActivity() ?: return@StoreLauncher PurchaseLaunchResult.Failure("No activity")
            billing.launchPurchase(activity, productId, offerToken, quantity)
        }
    }
}

internal fun formatDate(instant: Instant): String =
    DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withZone(ZoneId.systemDefault()).format(instant)

/** Compact dialog surface: 16 dp corners, card surface, 20 dp padding, close at the top right. */
@Composable
internal fun PlusDialogSurface(
    onClose: () -> Unit,
    title: String? = null,
    content: @Composable ColumnScope.() -> Unit,
) {
    Surface(
        shape = RovaTheme.shapes.large,
        color = RovaTheme.colors.surfaceCard,
        modifier = Modifier.fillMaxWidth(),
    ) {
        Column(Modifier.padding(horizontal = 20.dp, vertical = 14.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                if (title != null) {
                    Text(
                        title,
                        style = RovaTheme.typography.title,
                        color = RovaTheme.colors.textPrimary,
                        modifier = Modifier.weight(1f).semantics { heading() },
                    )
                } else {
                    Spacer(Modifier.weight(1f))
                }
                IconButton(onClick = onClose, modifier = Modifier.size(48.dp)) {
                    Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.plus_close), tint = RovaTheme.colors.textPrimary)
                }
            }
            content()
        }
    }
}

@Composable
private fun featureLabel(feature: PlusFeature): String = when (feature) {
    PlusFeature.HIDDEN_GEMS -> stringResource(R.string.plus_feature_hidden_gems)
    PlusFeature.TERRAIN_3D -> stringResource(R.string.plus_feature_terrain_3d)
    else -> stringResource(R.string.plus_feature_crowd_predictions)
}

private fun featureIcon(feature: PlusFeature): ImageVector = when (feature) {
    PlusFeature.HIDDEN_GEMS -> Icons.Outlined.LocationOn
    PlusFeature.TERRAIN_3D -> Icons.Outlined.Terrain
    else -> Icons.Outlined.Groups
}

@Composable
private fun FeatureRows(first: PlusFeature?, onArt: Boolean = false) {
    Column(verticalArrangement = Arrangement.spacedBy(12.dp), modifier = Modifier.padding(vertical = 12.dp)) {
        orderedFeatures(first).forEach { feature ->
            Row(verticalAlignment = Alignment.CenterVertically) {
                Icon(featureIcon(feature), contentDescription = null, tint = if (onArt) RovaTheme.colors.onScrim else RovaTheme.colors.textAccent, modifier = Modifier.size(22.dp))
                Spacer(Modifier.size(14.dp))
                Text(featureLabel(feature), style = if (onArt) RovaTheme.typography.technical else RovaTheme.typography.body,
                    color = if (onArt) RovaTheme.colors.onScrim else RovaTheme.colors.textPrimary)
            }
        }
    }
}

@Composable
private fun LinkButton(text: String, onClick: () -> Unit, enabled: Boolean = true) {
    TextButton(onClick = onClick, enabled = enabled, modifier = Modifier.fillMaxWidth().heightIn(min = 48.dp)) {
        Text(text, textDecoration = TextDecoration.Underline, color = RovaTheme.colors.textAccent, style = RovaTheme.typography.body)
    }
}

@Composable
private fun Body(text: String, center: Boolean = false) {
    Text(
        text,
        style = RovaTheme.typography.body,
        color = RovaTheme.colors.textSecondary,
        textAlign = if (center) TextAlign.Center else TextAlign.Start,
        modifier = Modifier.fillMaxWidth(),
    )
}

@Composable
private fun tripPassTerms(minDays: Int?): String =
    if (minDays != null) stringResource(R.string.plus_disclosure_trip_pass, minDays)
    else stringResource(R.string.plus_disclosure_trip_pass_no_min)

/** Pre-purchase terms shown above the buy button: renewal, cancellation and the no-refund summary (refunds §3). */
@Composable
private fun PurchaseDisclosure(planTerms: String) {
    val uriHandler = LocalUriHandler.current
    Column(Modifier.fillMaxWidth().padding(bottom = 4.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(planTerms, style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
        Text(stringResource(R.string.plus_disclosure_no_refund), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
        LinkButton(stringResource(R.string.plus_refund_policy), onClick = { runCatching { uriHandler.openUri(LegalLinks.REFUNDS) } })
    }
}

// ---- PlusUpgradeRoute -------------------------------------------------------------------------

@Composable
fun PlusUpgradeDialog(navigator: RovaNavigator, viewModel: PlusUpgradeViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    PlusDialogSurface(onClose = navigator::back) {
        RovaPlusLockup(height = 24.dp)
        Spacer(Modifier.height(12.dp))
        val context = when (state.feature) {
            PlusFeature.HIDDEN_GEMS -> R.string.plus_upgrade_context_hidden_gems
            PlusFeature.TERRAIN_3D -> R.string.plus_upgrade_context_terrain_3d
            PlusFeature.CROWD_PREDICTIONS -> R.string.plus_upgrade_context_crowd_predictions
            else -> R.string.plus_upgrade_context_generic
        }
        Text(
            stringResource(context),
            style = RovaTheme.typography.title,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.semantics { heading() },
        )
        Spacer(Modifier.height(4.dp))
        Body(stringResource(R.string.plus_tagline))
        FeatureRows(state.feature)
        if (!state.signedIn) {
            Body(stringResource(R.string.plus_sign_in_required))
            Spacer(Modifier.height(12.dp))
            RovaPrimaryButton(stringResource(R.string.plus_sign_in), onClick = {
                navigator.back()
                navigator.navigate(SignInRoute)
            }, modifier = Modifier.fillMaxWidth())
        } else {
            RovaPrimaryButton(stringResource(R.string.plus_upgrade_plans), onClick = {
                navigator.back()
                navigator.navigate(PlusPlansRoute)
            }, modifier = Modifier.fillMaxWidth())
            LinkButton(stringResource(R.string.plus_upgrade_trip_pass), onClick = {
                navigator.back()
                navigator.navigate(TripPassRoute)
            })
        }
    }
}

// ---- PlusPlansRoute ---------------------------------------------------------------------------

@Composable
fun PlusPlansDialog(navigator: RovaNavigator, viewModel: PlusPlansViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val launcher = rememberStoreLauncher()
    val close = navigator::back
    if (PurchaseResult(
            status = state.purchase,
            onClose = { viewModel.dismissResult(); close() },
            onDismissFailure = viewModel::dismissResult,
            onRetry = { viewModel.retry(launcher) },
            onSignIn = { viewModel.dismissResult(); close(); navigator.navigate(SignInRoute) },
        )
    ) {
        return
    }
    Column(
        Modifier.fillMaxSize().background(RovaTheme.colors.background).safeDrawingPadding().padding(horizontal = 14.dp, vertical = 8.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = close) {
                Icon(Icons.Filled.Close, stringResource(R.string.plus_close), tint = RovaTheme.colors.textPrimary)
            }
            Spacer(Modifier.weight(1f))
            if (state.signedIn) {
                TextButton(onClick = viewModel::restore, enabled = !state.restoring) {
                    Text(stringResource(R.string.plus_restore), color = RovaTheme.colors.textPrimary)
                }
            }
        }
        Box(Modifier.weight(1f).fillMaxWidth().clip(RovaTheme.shapes.large)) {
            RovaArtwork(R.drawable.plus_coast, Modifier.matchParentSize())
            Box(Modifier.matchParentSize().background(androidx.compose.ui.graphics.Brush.verticalGradient(
                0f to RovaTheme.colors.background, .34f to Color.Transparent,
            )))
            Box(Modifier.align(Alignment.TopCenter).padding(top = 8.dp)) { RovaPlusLockup(height = 24.dp) }
            Box(Modifier.align(Alignment.BottomCenter).padding(5.dp).fillMaxWidth()
                .background(RovaTheme.colors.photoShade.copy(.88f), RovaTheme.shapes.medium).padding(horizontal = 18.dp)) {
                FeatureRows(null, onArt = true)
            }
        }
        UiStateContent(
            state = state.plans,
            onRetry = viewModel::load,
            onSignIn = { close(); navigator.navigate(SignInRoute) },
            emptyMessage = stringResource(R.string.plus_plans_empty),
        ) { options ->
            Column {
                BoxWithConstraints(Modifier.fillMaxWidth()) {
                    if (options.size == 2 && maxWidth >= 268.dp && LocalDensity.current.fontScale <= 1.1f) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            options.forEach { option ->
                                Box(Modifier.weight(1f)) {
                                    PlanCard(option, option.kind == state.selected, { viewModel.select(option.kind) }, compact = true)
                                }
                            }
                        }
                    } else {
                        Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                            options.forEach { option ->
                                PlanCard(option, option.kind == state.selected, { viewModel.select(option.kind) })
                            }
                        }
                    }
                }
                Spacer(Modifier.height(10.dp))
                val selected = state.selectedOption
                when {
                    !state.signedIn -> {
                        Body(stringResource(R.string.plus_sign_in_required))
                        Spacer(Modifier.height(8.dp))
                        RovaPrimaryButton(stringResource(R.string.plus_sign_in), onClick = { close(); navigator.navigate(SignInRoute) }, modifier = Modifier.fillMaxWidth())
                    }
                    selected == null -> Unit
                    !state.storeConfigured || selected.productId == null -> {
                        Body(stringResource(R.string.plus_store_not_configured_body))
                    }
                    else -> {
                        if (!selected.purchasable) Body(stringResource(R.string.plus_plan_unavailable))
                        PurchaseDisclosure(
                            if (selected.kind == PlanKind.TRIP_PASS) tripPassTerms(selected.minDays)
                            else stringResource(R.string.plus_disclosure_monthly),
                        )
                        RovaPrimaryButton(
                            stringResource(R.string.plus_get_plus),
                            enabled = selected.canBuy && state.purchase != PurchaseStatus.InProgress,
                            onClick = {
                                if (selected.kind == PlanKind.TRIP_PASS) {
                                    close()
                                    navigator.navigate(TripPassRoute)
                                } else {
                                    viewModel.buyMonthly(launcher)
                                }
                            },
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
                if (state.purchase == PurchaseStatus.InProgress) InProgressRow()
                state.restore?.let { result ->
                    Body(
                        stringResource(
                            when (result) {
                                RestoreResult.RESTORED -> R.string.restore_restored
                                RestoreResult.NOTHING_TO_RESTORE -> R.string.restore_nothing
                                RestoreResult.NOT_AVAILABLE -> R.string.plus_store_not_configured_body
                                RestoreResult.FAILED -> R.string.restore_failed
                            },
                        ),
                        center = true,
                    )
                }
            }
        }
    }
}

@Composable
private fun PlanCard(option: PlanOption, selected: Boolean, onSelect: () -> Unit, compact: Boolean = false) {
    val title = if (option.kind == PlanKind.MONTHLY) stringResource(R.string.plus_plan_monthly) else stringResource(R.string.plus_plan_trip_pass)
    Surface(
        shape = RovaTheme.shapes.medium,
        color = if (selected) RovaTheme.colors.surfaceSecondary else RovaTheme.colors.surface,
        border = BorderStroke(if (selected) 2.dp else 1.dp, if (selected) RovaTheme.colors.primary else RovaTheme.colors.outline),
        modifier = Modifier
            .fillMaxWidth()
            .heightIn(min = if (compact) 96.dp else 72.dp)
            .selectable(selected = selected, onClick = onSelect, role = Role.RadioButton),
    ) {
        Row(Modifier.padding(12.dp), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text(title, style = RovaTheme.typography.titleSmall, color = RovaTheme.colors.textPrimary)
                option.price?.let { price ->
                    val formatted = MoneyFormat.format(price)
                    Text(
                        stringResource(if (option.kind == PlanKind.MONTHLY) R.string.plus_price_per_month else R.string.plus_price_per_day, formatted),
                        style = RovaTheme.typography.body,
                        color = RovaTheme.colors.textPrimary,
                    )
                }
                option.minDays?.let { Text(stringResource(R.string.plus_min_days, it), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary) }
            }
            if (!compact) RadioButton(selected = selected, onClick = null)
        }
    }
}

@Composable
private fun InProgressRow() {
    Row(Modifier.fillMaxWidth().padding(top = 12.dp), verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.Center) {
        CircularProgressIndicator(Modifier.size(20.dp), strokeWidth = 2.dp)
        Spacer(Modifier.size(8.dp))
        Text(stringResource(R.string.purchase_in_progress), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
    }
}

// ---- TripPassRoute ----------------------------------------------------------------------------

@Composable
fun TripPassDialog(navigator: RovaNavigator, viewModel: TripPassViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val launcher = rememberStoreLauncher()
    val close = navigator::back
    if (PurchaseResult(
            status = state.purchase,
            onClose = { viewModel.dismissResult(); close() },
            onDismissFailure = viewModel::dismissResult,
            onRetry = { viewModel.retry(launcher) },
            onSignIn = { viewModel.dismissResult(); close(); navigator.navigate(SignInRoute) },
        )
    ) {
        return
    }
    PlusDialogSurface(onClose = close, title = stringResource(R.string.trip_pass_title)) {
        UiStateContent(
            state = state.plan,
            onRetry = viewModel::load,
            onSignIn = { close(); navigator.navigate(SignInRoute) },
            emptyMessage = stringResource(R.string.trip_pass_not_offered),
        ) { plan ->
            Column {
                Spacer(Modifier.height(18.dp))
                Row(
                    Modifier.fillMaxWidth().background(RovaTheme.colors.surfaceSecondary, RovaTheme.shapes.pill),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    IconButton(onClick = viewModel::decrement, enabled = state.canDecrease, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.Filled.Remove, contentDescription = stringResource(R.string.trip_pass_decrease))
                    }
                    Text(
                        stringResource(R.string.trip_pass_days, state.days),
                        style = RovaTheme.typography.title,
                        color = RovaTheme.colors.textPrimary,
                        textAlign = TextAlign.Center,
                        modifier = Modifier.weight(1f),
                    )
                    IconButton(onClick = viewModel::increment, enabled = state.canIncrease, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.Filled.Add, contentDescription = stringResource(R.string.trip_pass_increase))
                    }
                }
                plan.option.price?.let { price ->
                    Spacer(Modifier.height(10.dp))
                    Body(stringResource(R.string.trip_pass_rate, MoneyFormat.format(price), plan.minDays), center = true)
                }
                if (state.durationError) {
                    Spacer(Modifier.height(6.dp))
                    Text(stringResource(R.string.trip_pass_duration_invalid, plan.minDays), color = RovaTheme.semantic.error, style = RovaTheme.typography.bodySmall)
                }
                HorizontalDivider(Modifier.padding(vertical = 14.dp), color = RovaTheme.colors.outline)
                Row(Modifier.fillMaxWidth()) {
                    Text(stringResource(R.string.trip_pass_total), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary, modifier = Modifier.weight(1f))
                    state.total?.let { Text(MoneyFormat.format(it), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary) }
                }
                Spacer(Modifier.height(16.dp))
                when {
                    !state.signedIn -> {
                        Body(stringResource(R.string.plus_sign_in_required))
                        Spacer(Modifier.height(8.dp))
                        RovaPrimaryButton(stringResource(R.string.plus_sign_in), onClick = { close(); navigator.navigate(SignInRoute) }, modifier = Modifier.fillMaxWidth())
                    }
                    !state.storeConfigured || plan.option.productId == null -> Body(stringResource(R.string.plus_store_not_configured_body))
                    else -> {
                        if (!plan.option.purchasable) Body(stringResource(R.string.plus_plan_unavailable))
                        PurchaseDisclosure(tripPassTerms(plan.minDays))
                        RovaPrimaryButton(
                            stringResource(R.string.trip_pass_continue),
                            enabled = plan.option.canBuy && state.purchase != PurchaseStatus.InProgress,
                            onClick = { viewModel.continueToPayment(launcher) },
                            modifier = Modifier.fillMaxWidth(),
                        )
                    }
                }
                if (state.purchase == PurchaseStatus.InProgress) InProgressRow()
            }
        }
    }
}

// ---- Result popups (INV-PLUS-04 / 05, pending, not configured, session) ----------------------

/** Renders the result popup for terminal statuses; returns false when the flow is idle or running. */
@Composable
internal fun PurchaseResult(
    status: PurchaseStatus,
    onClose: () -> Unit,
    onDismissFailure: () -> Unit,
    onRetry: () -> Unit,
    onSignIn: () -> Unit,
): Boolean {
    when (status) {
        PurchaseStatus.Idle, PurchaseStatus.InProgress, PurchaseStatus.DurationInvalid -> return false
        is PurchaseStatus.Granted -> ResultSurface(onClose, Icons.Filled.Check, RovaTheme.semantic.success, stringResource(R.string.purchase_success_title)) {
            status.plusUntil?.let { Body(stringResource(R.string.purchase_success_until, formatDate(it)), center = true) }
            Spacer(Modifier.height(16.dp))
            RovaPrimaryButton(stringResource(R.string.purchase_success_start), onClick = onClose, modifier = Modifier.fillMaxWidth())
        }
        is PurchaseStatus.Failed -> ResultSurface(onDismissFailure, Icons.Outlined.WarningAmber, RovaTheme.semantic.error, stringResource(R.string.purchase_failed_title)) {
            Body(stringResource(R.string.purchase_failed_body), center = true)
            Spacer(Modifier.height(16.dp))
            RovaPrimaryButton(stringResource(R.string.purchase_try_again), onClick = onRetry, modifier = Modifier.fillMaxWidth())
            LinkButton(stringResource(R.string.plus_close), onClick = onDismissFailure)
        }
        PurchaseStatus.Pending -> ResultSurface(onClose, Icons.Outlined.HourglassEmpty, RovaTheme.colors.textAccent, stringResource(R.string.purchase_pending_title)) {
            Body(stringResource(R.string.purchase_pending_body), center = true)
            Spacer(Modifier.height(16.dp))
            RovaPrimaryButton(stringResource(R.string.plus_close), onClick = onClose, modifier = Modifier.fillMaxWidth())
        }
        PurchaseStatus.NotConfigured -> ResultSurface(onClose, Icons.Outlined.WarningAmber, RovaTheme.colors.textAccent, stringResource(R.string.plus_store_not_configured_title)) {
            Body(stringResource(R.string.plus_store_not_configured_body), center = true)
            Spacer(Modifier.height(16.dp))
            RovaPrimaryButton(stringResource(R.string.plus_close), onClick = onClose, modifier = Modifier.fillMaxWidth())
        }
        PurchaseStatus.SignInRequired -> ResultSurface(onDismissFailure, Icons.Outlined.WarningAmber, RovaTheme.colors.textAccent, stringResource(R.string.purchase_session_title)) {
            Body(stringResource(R.string.purchase_session_body), center = true)
            Spacer(Modifier.height(16.dp))
            RovaPrimaryButton(stringResource(R.string.plus_sign_in), onClick = onSignIn, modifier = Modifier.fillMaxWidth())
        }
    }
    return true
}

@Composable
private fun ResultSurface(
    onClose: () -> Unit,
    icon: ImageVector,
    tint: androidx.compose.ui.graphics.Color,
    title: String,
    content: @Composable ColumnScope.() -> Unit,
) {
    PlusDialogSurface(onClose = onClose) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.fillMaxWidth()) {
            Box(
                Modifier.size(52.dp).background(tint.copy(alpha = 0.16f), CircleShape),
                contentAlignment = Alignment.Center,
            ) {
                Icon(icon, contentDescription = null, tint = tint, modifier = Modifier.size(28.dp))
            }
            Spacer(Modifier.height(14.dp))
            Text(
                title,
                style = RovaTheme.typography.title,
                color = RovaTheme.colors.textPrimary,
                textAlign = TextAlign.Center,
                modifier = Modifier.semantics { heading() },
            )
            Spacer(Modifier.height(8.dp))
            content()
        }
    }
}
