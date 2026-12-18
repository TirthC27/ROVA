package com.rova.feature.plus

import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.result.getOrNull
import com.rova.core.data.repository.PurchaseRepository
import com.rova.core.entitlements.BillingChannel
import com.rova.core.entitlements.PlusGate
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchase
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.model.Plan
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerificationResult
import com.rova.core.model.StoreProvider
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import java.time.Instant
import java.util.UUID

/**
 * Launches the store UI from the hosting Activity. The screen builds it from `LocalContext`, so
 * the Activity never reaches ViewModel state (and tests need no Activity).
 */
fun interface StoreLauncher {
    suspend fun launch(billing: BillingChannel, productId: String, offerToken: String?, quantity: Int): PurchaseLaunchResult
}

/** State of one purchase attempt (INV-PLUS-04/05 and the undrawn pending/not-configured states). */
sealed interface PurchaseStatus {
    data object Idle : PurchaseStatus

    /** Store UI open, or the server is verifying. */
    data object InProgress : PurchaseStatus

    /** Server granted Plus. [plusUntil] is `entitlements.plus_until`, never the stepper value. */
    data class Granted(val plusUntil: Instant?, val simulated: Boolean) : PurchaseStatus

    /** Store or server reports pending. Nothing unlocks until the server grants it. */
    data object Pending : PurchaseStatus

    /** "Payment unsuccessful". [canRetryVerification]: transient failure with a kept purchase token. */
    data class Failed(val canRetryVerification: Boolean) : PurchaseStatus

    /** Server `422 trip_pass_duration_invalid`. */
    data object DurationInvalid : PurchaseStatus

    /** No store channel in this build (LIVE today), or the server catalogue has no billing account. */
    data object NotConfigured : PurchaseStatus

    /** Session expired while verifying: sign in, then verify again (idempotent). */
    data object SignInRequired : PurchaseStatus
}

data class PurchaseRequest(val kind: PurchaseKind, val productId: String, val quantity: Int)

/** The store provider of [kind] (SIMULATED → `demo`, PLAY → `google_play`); null when none is configured. */
fun BillingChannelKind.storeProvider(): StoreProvider? = when (this) {
    BillingChannelKind.SIMULATED -> StoreProvider.DEMO
    BillingChannelKind.PLAY -> StoreProvider.GOOGLE_PLAY
    BillingChannelKind.NONE -> null
}

/** Product ID of [plan] for the configured store provider, from the server's `provider_products`. */
fun Plan.productIdFor(kind: BillingChannelKind): String? {
    val provider = kind.storeProvider() ?: return null
    return storeProducts.firstOrNull { it.provider == provider }?.productId
        ?: storeProductId.takeIf { provider == StoreProvider.GOOGLE_PLAY && storeProducts.isEmpty() }
}

/**
 * Store purchase → `POST /billing/verify` → `PlusGate.refresh()`.
 *
 * A store event never unlocks anything: only a server verification result of `granted` /
 * `already_processed` with Plus entitlements produces [PurchaseStatus.Granted]. Each `Purchased`
 * event is verified with a fresh idempotency key; a retry after a transient failure re-sends the
 * same token with the same key, so the server deduplicates it.
 */
class PurchaseCoordinator(
    private val scope: CoroutineScope,
    private val billing: BillingChannel,
    private val purchases: PurchaseRepository,
    private val gate: PlusGate,
    private val newIdempotencyKey: () -> String = { UUID.randomUUID().toString() },
) {
    private val _status = MutableStateFlow<PurchaseStatus>(PurchaseStatus.Idle)
    val status: StateFlow<PurchaseStatus> = _status.asStateFlow()

    val isConfigured: Boolean get() = billing.kind.storeProvider() != null

    /** The request waiting for a store event. */
    private var awaiting: PurchaseRequest? = null
    private var lastRequest: PurchaseRequest? = null
    private var lastVerification: Verification? = null

    private data class Verification(val request: PurchaseRequest, val purchase: StorePurchase, val idempotencyKey: String)

    init {
        scope.launch { billing.purchaseEvents.collect(::onEvent) }
    }

    fun start(request: PurchaseRequest, launcher: StoreLauncher) {
        if (_status.value == PurchaseStatus.InProgress) return
        if (!isConfigured) {
            _status.value = PurchaseStatus.NotConfigured
            return
        }
        lastRequest = request
        lastVerification = null
        awaiting = request
        _status.value = PurchaseStatus.InProgress
        scope.launch {
            when (val result = launcher.launch(billing, request.productId, null, request.quantity)) {
                PurchaseLaunchResult.Launched -> Unit
                PurchaseLaunchResult.NotConfigured -> finish(PurchaseStatus.NotConfigured)
                is PurchaseLaunchResult.Failure -> finish(PurchaseStatus.Failed(canRetryVerification = false))
            }
        }
    }

    /** "Try again": re-verify a kept token after a transient failure, otherwise relaunch the store. */
    fun retry(launcher: StoreLauncher) {
        val verification = lastVerification
        val status = _status.value
        val reVerify = (status as? PurchaseStatus.Failed)?.canRetryVerification == true || status == PurchaseStatus.SignInRequired
        if (reVerify && verification != null) {
            verify(verification)
            return
        }
        val request = lastRequest ?: return
        _status.value = PurchaseStatus.Idle
        start(request, launcher)
    }

    fun dismiss() {
        if (_status.value != PurchaseStatus.InProgress) _status.value = PurchaseStatus.Idle
    }

    /** No store product for this build's channel (e.g. no `demo`/`google_play` product in the catalogue). */
    fun reportNotConfigured() {
        if (_status.value != PurchaseStatus.InProgress) _status.value = PurchaseStatus.NotConfigured
    }

    private fun finish(status: PurchaseStatus) {
        awaiting = null
        _status.value = status
    }

    private fun onEvent(event: StorePurchaseEvent) {
        val request = awaiting ?: return
        when (event) {
            is StorePurchaseEvent.Purchased -> if (event.purchase.productId == request.productId) {
                awaiting = null
                verify(Verification(request, event.purchase, newIdempotencyKey()))
            }
            is StorePurchaseEvent.Pending -> if (event.productId == request.productId) finish(PurchaseStatus.Pending)
            StorePurchaseEvent.Cancelled -> finish(PurchaseStatus.Idle)
            is StorePurchaseEvent.Failed -> finish(PurchaseStatus.Failed(canRetryVerification = false))
        }
    }

    private fun verify(verification: Verification) {
        lastVerification = verification
        _status.value = PurchaseStatus.InProgress
        val provider = billing.kind.storeProvider() ?: StoreProvider.GOOGLE_PLAY
        scope.launch {
            val result = purchases.verify(
                kind = verification.request.kind,
                productId = verification.purchase.productId,
                purchaseToken = verification.purchase.purchaseToken,
                idempotencyKey = verification.idempotencyKey,
                provider = provider,
            )
            _status.value = when (result) {
                is DataResult.Success -> when (result.data.result) {
                    PurchaseVerificationResult.GRANTED, PurchaseVerificationResult.ALREADY_PROCESSED -> {
                        val entitlements = gate.refresh().getOrNull() ?: result.data.entitlements
                        if (entitlements.isPlus) {
                            lastVerification = null
                            PurchaseStatus.Granted(entitlements.expiresAt, entitlements.simulated)
                        } else {
                            PurchaseStatus.Failed(canRetryVerification = false)
                        }
                    }
                    PurchaseVerificationResult.PENDING -> {
                        gate.refresh()
                        PurchaseStatus.Pending
                    }
                    PurchaseVerificationResult.NOT_ENTITLED, PurchaseVerificationResult.UNKNOWN ->
                        PurchaseStatus.Failed(canRetryVerification = false)
                }
                is DataResult.Failure -> failureStatus(result.error)
            }
        }
    }

    private fun failureStatus(error: RovaError): PurchaseStatus = when (error) {
        RovaError.SessionExpired -> PurchaseStatus.SignInRequired
        is RovaError.Validation ->
            if (error.code == TRIP_PASS_DURATION_INVALID) PurchaseStatus.DurationInvalid else PurchaseStatus.Failed(false)
        // Transient (including 503 billing_provider_unavailable): keep the token and re-verify on "Try again".
        RovaError.Offline, is RovaError.RateLimited, is RovaError.Unknown, is RovaError.Server ->
            PurchaseStatus.Failed(canRetryVerification = true)
        is RovaError.NotConfigured -> PurchaseStatus.NotConfigured
        is RovaError.Forbidden, RovaError.NotFound -> PurchaseStatus.Failed(canRetryVerification = false)
    }

    companion object {
        const val TRIP_PASS_DURATION_INVALID = "trip_pass_duration_invalid"
    }
}
