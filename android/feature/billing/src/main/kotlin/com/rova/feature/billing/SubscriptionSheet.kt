package com.rova.feature.billing

import android.content.ActivityNotFoundException
import android.content.Intent
import android.net.Uri
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.KeyboardArrowRight
import androidx.compose.material.icons.automirrored.outlined.ReceiptLong
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.Settings
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.EntitlementSource
import com.rova.core.model.EntitlementStatus
import com.rova.core.model.Money
import com.rova.core.model.PlanKind
import com.rova.core.navigation.PlusPlansRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import java.math.BigDecimal
import java.text.NumberFormat
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle
import java.util.Currency
import java.util.Locale

internal fun formatMoney(money: Money): String {
    val currency = runCatching { Currency.getInstance(money.currency) }.getOrNull()
    val digits = currency?.defaultFractionDigits?.coerceAtLeast(0) ?: 2
    val amount = BigDecimal.valueOf(money.amountMinor, digits)
    val whole = amount.stripTrailingZeros().scale() <= 0
    val locale = if (money.currency == "INR") Locale.Builder().setLanguage("en").setRegion("IN").build() else Locale.US
    return NumberFormat.getCurrencyInstance(locale).apply {
        if (currency != null) this.currency = currency
        minimumFractionDigits = if (whole) 0 else digits
        maximumFractionDigits = if (whole) 0 else digits
    }.format(amount)
}

private val dateFormat = DateTimeFormatter.ofLocalizedDate(FormatStyle.MEDIUM).withZone(ZoneId.systemDefault())

@Composable
private fun statusLabel(status: EntitlementStatus?): String? = when (status) {
    EntitlementStatus.ACTIVE -> stringResource(R.string.subscription_status_active)
    EntitlementStatus.GRACE -> stringResource(R.string.subscription_status_grace)
    EntitlementStatus.ON_HOLD -> stringResource(R.string.subscription_status_on_hold)
    EntitlementStatus.PAUSED -> stringResource(R.string.subscription_status_paused)
    EntitlementStatus.EXPIRED -> stringResource(R.string.subscription_status_expired)
    EntitlementStatus.REVOKED -> stringResource(R.string.subscription_status_revoked)
    EntitlementStatus.REFUNDED -> stringResource(R.string.subscription_status_refunded)
    EntitlementStatus.UNKNOWN, null -> null
}

@Composable
fun SubscriptionSheet(navigator: RovaNavigator, viewModel: SubscriptionViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val context = LocalContext.current
    val open: (String) -> Unit = { url ->
        try {
            context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url)).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
        } catch (_: ActivityNotFoundException) {
            // No browser or Play Store: nothing to open.
        }
    }
    Surface(shape = RovaTheme.shapes.large, color = RovaTheme.colors.surfaceCard, modifier = Modifier.fillMaxWidth()) {
        Column(Modifier.verticalScroll(rememberScrollState()).padding(20.dp)) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Text(
                    stringResource(R.string.subscription_title),
                    style = RovaTheme.typography.title,
                    color = RovaTheme.colors.textPrimary,
                    modifier = Modifier.weight(1f).semantics { heading() },
                )
                IconButton(onClick = navigator::back, modifier = Modifier.size(48.dp)) {
                    Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.subscription_close))
                }
            }
            UiStateContent(
                state = state,
                onRetry = viewModel::load,
                onSignIn = { navigator.back(); navigator.navigate(SignInRoute) },
            ) { summary ->
                Column {
                    if (!summary.isPlus) {
                        Text(stringResource(R.string.subscription_free), style = RovaTheme.typography.body, color = RovaTheme.colors.textSecondary)
                        Spacer(Modifier.height(16.dp))
                        RovaPrimaryButton(stringResource(R.string.subscription_see_plans), onClick = {
                            navigator.back()
                            navigator.navigate(PlusPlansRoute)
                        }, modifier = Modifier.fillMaxWidth())
                        return@Column
                    }
                    statusLabel(summary.status)?.let { label ->
                        Spacer(Modifier.height(12.dp))
                        Text(
                            label,
                            style = RovaTheme.typography.label,
                            color = RovaTheme.colors.textPrimary,
                            modifier = Modifier
                                .background(RovaTheme.semantic.success.copy(alpha = 0.25f), RovaTheme.shapes.pill)
                                .padding(horizontal = 12.dp, vertical = 4.dp),
                        )
                    }
                    Spacer(Modifier.height(10.dp))
                    val planLine = when {
                        summary.planKind == PlanKind.MONTHLY && summary.price != null ->
                            stringResource(R.string.subscription_monthly_line, formatMoney(summary.price))
                        summary.source == EntitlementSource.TRIP_PASS -> stringResource(R.string.subscription_trip_pass_line)
                        summary.source == EntitlementSource.CREATOR_COMPLIMENTARY -> stringResource(R.string.subscription_creator_line)
                        summary.source == EntitlementSource.ADMIN_GRANT -> stringResource(R.string.subscription_admin_line)
                        else -> stringResource(R.string.subscription_plus_line)
                    }
                    Text(planLine, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
                    summary.plusUntil?.let { until ->
                        Spacer(Modifier.height(6.dp))
                        val date = dateFormat.format(until)
                        Text(
                            if (summary.showsNextBilling) stringResource(R.string.subscription_next_billing, date) else stringResource(R.string.subscription_until, date),
                            style = RovaTheme.typography.body,
                            color = RovaTheme.colors.textPrimary,
                        )
                    }
                    if (summary.simulated) {
                        Spacer(Modifier.height(6.dp))
                        Text(stringResource(R.string.subscription_simulated), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textSecondary)
                    }
                    val product = summary.playProductId
                    if (product != null) {
                        HorizontalDivider(Modifier.padding(top = 14.dp), color = RovaTheme.colors.outline)
                        SheetRow(Icons.Outlined.Settings, stringResource(R.string.subscription_manage)) {
                            open("https://play.google.com/store/account/subscriptions?sku=$product&package=${context.packageName}")
                        }
                        HorizontalDivider(color = RovaTheme.colors.outline)
                        SheetRow(Icons.AutoMirrored.Outlined.ReceiptLong, stringResource(R.string.subscription_billing_history)) {
                            open("https://play.google.com/store/account/orderhistory")
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun SheetRow(icon: ImageVector, label: String, onClick: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().heightIn(min = 48.dp).clickable(role = Role.Button, onClick = onClick),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Icon(icon, contentDescription = null, tint = RovaTheme.colors.textPrimary)
        Spacer(Modifier.size(12.dp))
        Text(label, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary, modifier = Modifier.weight(1f))
        Icon(Icons.AutoMirrored.Filled.KeyboardArrowRight, contentDescription = null, tint = RovaTheme.colors.textPrimary)
    }
}
