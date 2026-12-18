package com.rova.feature.plus

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.PlansRepository
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PlusGate
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.model.Money
import com.rova.core.model.Plan
import com.rova.core.model.PlanKind
import com.rova.core.model.PlusFeature
import com.rova.core.model.PurchaseKind
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID
import javax.inject.Inject

/** Plus features shown in the popups, in the Amalfi order (INV-PLUS-06). */
internal val PLUS_FEATURES = listOf(PlusFeature.CROWD_PREDICTIONS, PlusFeature.HIDDEN_GEMS, PlusFeature.TERRAIN_3D)

/** [first] leads the list (the feature that opened the popup). */
internal fun orderedFeatures(first: PlusFeature?): List<PlusFeature> =
    if (first != null && first in PLUS_FEATURES) listOf(first) + (PLUS_FEATURES - first) else PLUS_FEATURES

/** `PlusUpgradeRoute.feature` is a [PlusFeature] name; unknown or non-Plus names get generic copy. */
internal fun parseFeature(name: String?): PlusFeature? = PLUS_FEATURES.firstOrNull { it.name == name }

/** A plan card from the server catalogue. [productId] is for the configured store provider. */
data class PlanOption(
    val kind: PlanKind,
    val title: String,
    val price: Money?,
    val minDays: Int?,
    val productId: String?,
    val purchasable: Boolean,
    val unavailableReason: String?,
) {
    /** Buyable only when the server says so and offers a product for this store. */
    val canBuy: Boolean get() = purchasable && productId != null && price != null
}

internal fun Plan.toOption(productId: String?): PlanOption = PlanOption(
    kind = kind,
    title = title,
    price = if (kind == PlanKind.TRIP_PASS) pricePerDay ?: price else price,
    minDays = if (kind == PlanKind.TRIP_PASS) minDays ?: TripPassRules.DEFAULT_MIN_DAYS else null,
    productId = productId,
    purchasable = purchasable,
    unavailableReason = unavailableReason,
)

// ---- Upgrade popup ---------------------------------------------------------------------------

data class PlusUpgradeUiState(val feature: PlusFeature?, val signedIn: Boolean)

/** PlusUpgradeRoute(feature): contextual compact popup with Plans and Trip pass actions. */
@HiltViewModel
class PlusUpgradeViewModel @Inject constructor(
    session: SessionRepository,
    savedState: SavedStateHandle,
) : ViewModel() {
    private val feature = parseFeature(savedState.get<String>(PlusUpgradeRoute::feature.name))

    val state: StateFlow<PlusUpgradeUiState> = session.state
        .map { PlusUpgradeUiState(feature, it is SessionState.SignedIn) }
        .stateIn(viewModelScope, SharingStarted.Eagerly, PlusUpgradeUiState(feature, session.state.value is SessionState.SignedIn))
}

// ---- Plans --------------------------------------------------------------------------------------

enum class RestoreResult { RESTORED, NOTHING_TO_RESTORE, NOT_AVAILABLE, FAILED }

data class PlusPlansUiState(
    val plans: UiState<List<PlanOption>> = UiState.Loading,
    val selected: PlanKind = PlanKind.MONTHLY,
    val signedIn: Boolean = false,
    val storeConfigured: Boolean = false,
    val purchase: PurchaseStatus = PurchaseStatus.Idle,
    val restoring: Boolean = false,
    val restore: RestoreResult? = null,
) {
    val selectedOption: PlanOption?
        get() = (plans as? UiState.Content)?.data?.firstOrNull { it.kind == selected }
}

/**
 * PlusPlansRoute: Monthly and Trip pass cards from `GET /plans` (market chosen by the server,
 * the same catalogue the store channel reads). Monthly buys here; Trip pass opens TripPassRoute.
 */
@HiltViewModel
class PlusPlansViewModel @Inject constructor(
    private val plansRepository: PlansRepository,
    private val purchases: PurchaseRepository,
    private val billing: BillingChannel,
    private val gate: PlusGate,
    session: SessionRepository,
) : ViewModel() {
    private val coordinator = PurchaseCoordinator(viewModelScope, billing, purchases, gate)
    private val _state = MutableStateFlow(PlusPlansUiState(storeConfigured = coordinator.isConfigured))
    val state: StateFlow<PlusPlansUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            combine(session.state, coordinator.status) { s, p -> s to p }.collect { (s, p) ->
                _state.update { it.copy(signedIn = s is SessionState.SignedIn, purchase = p) }
            }
        }
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(plans = UiState.Loading) }
            val ui = when (val result = plansRepository.catalog()) {
                is DataResult.Success -> {
                    val options = result.data.plans
                        .filter { it.kind == PlanKind.MONTHLY || it.kind == PlanKind.TRIP_PASS }
                        .distinctBy { it.kind }
                        .map { it.toOption(it.productIdFor(billing.kind)) }
                    if (options.isEmpty()) UiState.Empty else UiState.Content(options, result.freshness)
                }
                is DataResult.Failure -> result.error.toUiState()
            }
            _state.update { current ->
                val content = (ui as? UiState.Content)?.data
                val selected = if (content != null && content.none { it.kind == current.selected }) content.first().kind else current.selected
                current.copy(plans = ui, selected = selected)
            }
        }
    }

    fun select(kind: PlanKind) = _state.update { it.copy(selected = kind) }

    /** Monthly only; the Trip pass card opens TripPassRoute (stepper first). */
    fun buyMonthly(launcher: StoreLauncher) {
        val option = _state.value.selectedOption?.takeIf { it.kind == PlanKind.MONTHLY } ?: return
        if (!_state.value.signedIn) return
        val productId = option.productId
        if (!coordinator.isConfigured || productId == null) {
            coordinator.reportNotConfigured()
            return
        }
        if (!option.canBuy) return
        coordinator.start(PurchaseRequest(PurchaseKind.SUBSCRIPTION, productId, 1), launcher)
    }

    fun retry(launcher: StoreLauncher) = coordinator.retry(launcher)

    fun dismissResult() {
        coordinator.dismiss()
        _state.update { it.copy(restore = null) }
    }

    /** Restore purchase: verify what the store still owns, then re-read server entitlements. */
    fun restore() {
        if (_state.value.restoring) return
        _state.update { it.copy(restoring = true, restore = null) }
        viewModelScope.launch {
            val outcome = if (!coordinator.isConfigured) {
                RestoreResult.NOT_AVAILABLE
            } else {
                when (val owned = billing.ownedPurchases()) {
                    is StoreQueryResult.Purchases -> {
                        val options = (_state.value.plans as? UiState.Content)?.data.orEmpty()
                        val provider = billing.kind.storeProvider() ?: com.rova.core.model.StoreProvider.GOOGLE_PLAY
                        owned.purchases.forEach { purchase ->
                            val kind = if (options.firstOrNull { it.productId == purchase.productId }?.kind == PlanKind.TRIP_PASS) {
                                PurchaseKind.TRIP_PASS
                            } else {
                                PurchaseKind.SUBSCRIPTION
                            }
                            purchases.verify(kind, purchase.productId, purchase.purchaseToken, UUID.randomUUID().toString(), provider)
                        }
                        when (val refreshed = gate.refresh()) {
                            is DataResult.Success -> if (refreshed.data.isPlus) RestoreResult.RESTORED else RestoreResult.NOTHING_TO_RESTORE
                            is DataResult.Failure -> RestoreResult.FAILED
                        }
                    }
                    StoreQueryResult.NotConfigured -> RestoreResult.NOT_AVAILABLE
                    is StoreQueryResult.Products, is StoreQueryResult.Failure -> RestoreResult.FAILED
                }
            }
            _state.update { it.copy(restoring = false, restore = outcome) }
        }
    }
}

// ---- Trip Pass ----------------------------------------------------------------------------------

/** Trip Pass duration rules: at least [DEFAULT_MIN_DAYS] (or the server `min_units`); no product maximum. */
object TripPassRules {
    const val DEFAULT_MIN_DAYS = 3

    fun isValid(days: Int, minDays: Int, maxDays: Int?): Boolean = days >= minDays && (maxDays == null || days <= maxDays)

    fun clamp(days: Int, minDays: Int, maxDays: Int?): Int = days.coerceAtLeast(minDays).let { if (maxDays != null) it.coerceAtMost(maxDays) else it }
}

data class TripPassPlan(val option: PlanOption, val maxDays: Int?) {
    val minDays: Int get() = option.minDays ?: TripPassRules.DEFAULT_MIN_DAYS
}

data class TripPassUiState(
    val plan: UiState<TripPassPlan> = UiState.Loading,
    val days: Int = TripPassRules.DEFAULT_MIN_DAYS,
    val signedIn: Boolean = false,
    val storeConfigured: Boolean = false,
    val purchase: PurchaseStatus = PurchaseStatus.Idle,
    /** Local validation failed (also set by the server's `trip_pass_duration_invalid`). */
    val durationError: Boolean = false,
) {
    private val loaded: TripPassPlan? get() = (plan as? UiState.Content)?.data
    val minDays: Int get() = loaded?.minDays ?: TripPassRules.DEFAULT_MIN_DAYS
    val canDecrease: Boolean get() = days > minDays
    val canIncrease: Boolean get() = loaded?.maxDays?.let { days < it } ?: true

    /** Display total: server per-day price × days. Play's price for the quantity is authoritative. */
    val total: Money? get() = loaded?.option?.price?.let { MoneyFormat.times(it, days) }
}

/** TripPassRoute: day stepper (min 3, no product maximum), total, simulated or Play purchase. */
@HiltViewModel
class TripPassViewModel @Inject constructor(
    private val plansRepository: PlansRepository,
    purchases: PurchaseRepository,
    private val billing: BillingChannel,
    gate: PlusGate,
    session: SessionRepository,
    private val savedState: SavedStateHandle,
) : ViewModel() {
    private val coordinator = PurchaseCoordinator(viewModelScope, billing, purchases, gate)
    private val _state = MutableStateFlow(
        TripPassUiState(
            days = savedState.get<Int>(KEY_DAYS) ?: TripPassRules.DEFAULT_MIN_DAYS,
            storeConfigured = coordinator.isConfigured,
        ),
    )
    val state: StateFlow<TripPassUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            combine(session.state, coordinator.status) { s, p -> s to p }.collect { (s, p) ->
                _state.update {
                    it.copy(
                        signedIn = s is SessionState.SignedIn,
                        purchase = if (p == PurchaseStatus.DurationInvalid) PurchaseStatus.Idle else p,
                        durationError = it.durationError || p == PurchaseStatus.DurationInvalid,
                    )
                }
            }
        }
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(plan = UiState.Loading) }
            val result = plansRepository.catalog()
            val ui: UiState<TripPassPlan> = when (result) {
                is DataResult.Success -> result.data.plans.firstOrNull { it.kind == PlanKind.TRIP_PASS }
                    ?.let { UiState.Content(TripPassPlan(it.toOption(it.productIdFor(billing.kind)), it.maxDays), result.freshness) }
                    ?: UiState.Empty
                is DataResult.Failure -> result.error.toUiState()
            }
            val plan = (ui as? UiState.Content)?.data
            _state.update { current ->
                val days = if (plan != null) TripPassRules.clamp(current.days, plan.minDays, plan.maxDays) else current.days
                savedState[KEY_DAYS] = days
                current.copy(plan = ui, days = days)
            }
        }
    }

    fun increment() = setDays(_state.value.days + 1)

    fun decrement() = setDays(_state.value.days - 1)

    private fun setDays(days: Int) {
        val current = _state.value
        if (days < current.minDays) return
        if (!current.canIncrease && days > current.days) return
        savedState[KEY_DAYS] = days
        _state.update { it.copy(days = days, durationError = false) }
    }

    /** "Continue to payment": validates locally; the server validates again (422 trip_pass_duration_invalid). */
    fun continueToPayment(launcher: StoreLauncher) {
        val current = _state.value
        val plan = (current.plan as? UiState.Content)?.data ?: return
        if (!current.signedIn) return
        if (!TripPassRules.isValid(current.days, plan.minDays, plan.maxDays)) {
            _state.update { it.copy(durationError = true) }
            return
        }
        val productId = plan.option.productId
        if (!coordinator.isConfigured || productId == null) {
            coordinator.reportNotConfigured()
            return
        }
        if (!plan.option.canBuy) return
        coordinator.start(PurchaseRequest(PurchaseKind.TRIP_PASS, productId, current.days), launcher)
    }

    fun retry(launcher: StoreLauncher) = coordinator.retry(launcher)

    fun dismissResult() = coordinator.dismiss()

    internal companion object {
        const val KEY_DAYS = "trip_pass_days"
    }
}
