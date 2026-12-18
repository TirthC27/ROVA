package com.rova.feature.billing

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.result.getOrNull
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.PlansRepository
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.EntitlementGrant
import com.rova.core.model.EntitlementSource
import com.rova.core.model.EntitlementStatus
import com.rova.core.model.Entitlements
import com.rova.core.model.Money
import com.rova.core.model.PlanCatalog
import com.rova.core.model.PlanKind
import com.rova.core.model.StoreProvider
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.time.Instant
import javax.inject.Inject

/** INV-PLUS-03 "Your subscription": what the server says about this account's Plus access. */
data class SubscriptionSummary(
    val isPlus: Boolean,
    val source: EntitlementSource,
    val status: EntitlementStatus?,
    /** Plan kind and price from `GET /plans` matched by `plan_code`; null when unknown. */
    val planKind: PlanKind?,
    val price: Money?,
    /** `plus_until` from `GET /entitlements`. */
    val plusUntil: Instant?,
    val autoRenewing: Boolean?,
    val simulated: Boolean,
    /** Google Play product for "Manage subscription"; null unless the Play channel sold it. */
    val playProductId: String?,
) {
    val showsNextBilling: Boolean get() = autoRenewing == true && plusUntil != null
}

internal fun summarize(entitlements: Entitlements, catalog: PlanCatalog?, billingKind: BillingChannelKind): SubscriptionSummary {
    val grant: EntitlementGrant? = entitlements.grants.firstOrNull { it.status == EntitlementStatus.ACTIVE || it.status == EntitlementStatus.GRACE }
        ?: entitlements.grants.firstOrNull()
    val plan = catalog?.plans?.firstOrNull { it.id == grant?.planCode }
    val price = when (plan?.kind) {
        PlanKind.TRIP_PASS -> plan.pricePerDay ?: plan.price
        PlanKind.MONTHLY -> plan.price
        null -> null
    }
    val playProduct = if (billingKind == BillingChannelKind.PLAY && plan?.kind == PlanKind.MONTHLY) {
        plan.storeProducts.firstOrNull { it.provider == StoreProvider.GOOGLE_PLAY }?.productId ?: plan.storeProductId
    } else {
        null
    }
    return SubscriptionSummary(
        isPlus = entitlements.isPlus,
        source = grant?.source ?: entitlements.source,
        status = grant?.status,
        planKind = plan?.kind,
        price = price,
        plusUntil = entitlements.expiresAt,
        autoRenewing = grant?.autoRenewing,
        simulated = entitlements.simulated,
        playProductId = playProduct,
    )
}

/** SubscriptionRoute. Reads entitlements fresh from the server; never derives them locally. */
@HiltViewModel
class SubscriptionViewModel @Inject constructor(
    private val gate: PlusGate,
    private val plans: PlansRepository,
    private val billing: BillingChannel,
) : ViewModel() {
    private val _state = MutableStateFlow<UiState<SubscriptionSummary>>(UiState.Loading)
    val state: StateFlow<UiState<SubscriptionSummary>> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.value = UiState.Loading
            val catalog = plans.catalog().getOrNull()
            _state.value = when (val result = gate.refresh()) {
                is DataResult.Success -> UiState.Content(summarize(result.data, catalog, billing.kind))
                is DataResult.Failure -> {
                    val cached = gate.entitlements.value
                    if (result.error == RovaError.Offline && cached != null) {
                        UiState.Offline(summarize(cached, catalog, billing.kind))
                    } else {
                        result.error.toUiState()
                    }
                }
            }
        }
    }
}
