package com.rova.feature.plus

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.model.Money
import com.rova.core.model.PlanKind
import com.rova.core.model.PlusFeature
import com.rova.core.model.PurchaseKind
import com.rova.core.model.PurchaseVerificationResult
import com.rova.core.model.StoreProvider
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant
import java.util.Locale

class PlusPurchaseTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun plans(
        billing: FakeBilling = FakeBilling(),
        purchases: FakePurchases = FakePurchases(),
        gate: FakeGate = FakeGate(),
        signedIn: Boolean = true,
        catalog: FakePlans = FakePlans(),
    ) = PlusPlansViewModel(catalog, purchases, billing, gate, FakeSession(signedIn))

    private fun tripPass(
        billing: FakeBilling = FakeBilling(),
        purchases: FakePurchases = FakePurchases(),
        gate: FakeGate = FakeGate(),
        saved: SavedStateHandle = SavedStateHandle(),
    ) = TripPassViewModel(FakePlans(), purchases, billing, gate, FakeSession(true), saved)

    @Test
    fun monthlyPurchaseVerifiesWithDemoProviderThenRefreshesEntitlements() = runTest {
        val billing = FakeBilling(BillingChannelKind.SIMULATED)
        val purchases = FakePurchases()
        val gate = FakeGate()
        val launcher = RecordingLauncher()
        val vm = plans(billing, purchases, gate)

        vm.buyMonthly(launcher)
        assertEquals(listOf(MONTHLY_DEMO to 1), launcher.launches)
        assertEquals(PurchaseStatus.InProgress, vm.state.value.purchase)
        assertTrue("nothing verified before a store event", purchases.calls.isEmpty())

        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:okABCDEF")

        val call = purchases.calls.single()
        assertEquals(PurchaseKind.SUBSCRIPTION, call.kind)
        assertEquals(StoreProvider.DEMO, call.provider)
        assertEquals("demo:acct-1:$MONTHLY_DEMO:1:okABCDEF", call.token)
        assertEquals(1, gate.refreshes)
        assertEquals(PurchaseStatus.Granted(PLUS_UNTIL, simulated = true), vm.state.value.purchase)
    }

    @Test
    fun playChannelVerifiesWithGooglePlayProduct() = runTest {
        val billing = FakeBilling(BillingChannelKind.PLAY)
        val purchases = FakePurchases()
        val launcher = RecordingLauncher()
        val vm = plans(billing, purchases)
        vm.buyMonthly(launcher)
        billing.purchased("plus_monthly", "play-token")
        assertEquals("plus_monthly", launcher.launches.single().first)
        assertEquals(StoreProvider.GOOGLE_PLAY, purchases.calls.single().provider)
    }

    @Test
    fun eachPurchaseGetsAFreshIdempotencyKey() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases()
        val vm = plans(billing, purchases)
        vm.buyMonthly(RecordingLauncher())
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:okAAAAAA")
        vm.dismissResult()
        vm.buyMonthly(RecordingLauncher())
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:okBBBBBB")
        assertEquals(2, purchases.calls.size)
        assertNotEquals(purchases.calls[0].key, purchases.calls[1].key)
        assertTrue(purchases.calls.all { it.key.length >= 8 })
    }

    @Test
    fun localPurchaseEventAloneNeverUnlocks() = runTest {
        val billing = FakeBilling()
        val gate = FakeGate()
        val notEntitled = FakePurchases(mutableListOf(DataResult.Success(verification(PurchaseVerificationResult.NOT_ENTITLED, plusEntitlements()))))
        val vm = plans(billing, notEntitled, gate)
        vm.buyMonthly(RecordingLauncher())
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:okCCCCCC")
        assertEquals(PurchaseStatus.Failed(canRetryVerification = false), vm.state.value.purchase)

        // Granted by the server but the entitlements are free: still not unlocked.
        val freeGate = FakeGate(DataResult.Success(plusEntitlements().copy(features = emptySet())))
        val vm2 = plans(billing, FakePurchases(), freeGate)
        vm2.buyMonthly(RecordingLauncher())
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:okDDDDDD")
        assertFalse(vm2.state.value.purchase is PurchaseStatus.Granted)
    }

    @Test
    fun declinedDemoPaymentShowsPaymentUnsuccessfulAndRetryRelaunches() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases(
            mutableListOf(DataResult.Failure(RovaError.Validation("Purchase not found", code = "purchase_not_found", httpStatus = 422))),
        )
        val launcher = RecordingLauncher()
        val vm = plans(billing, purchases)
        vm.buyMonthly(launcher)
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:failXYZ123")
        assertEquals(PurchaseStatus.Failed(canRetryVerification = false), vm.state.value.purchase)

        vm.retry(launcher)
        assertEquals("a definitive failure relaunches the store", 2, launcher.launches.size)
        assertEquals(1, purchases.calls.size)
    }

    @Test
    fun transientFailureRetryReVerifiesSameTokenWithSameKey() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases(
            mutableListOf(DataResult.Failure(RovaError.Offline), DataResult.Success(verification(PurchaseVerificationResult.GRANTED))),
        )
        val launcher = RecordingLauncher()
        val vm = plans(billing, purchases)
        vm.buyMonthly(launcher)
        billing.purchased(MONTHLY_DEMO, "tok-1")
        assertEquals(PurchaseStatus.Failed(canRetryVerification = true), vm.state.value.purchase)

        vm.retry(launcher)
        assertEquals(1, launcher.launches.size)
        assertEquals(2, purchases.calls.size)
        assertEquals(purchases.calls[0].token, purchases.calls[1].token)
        assertEquals(purchases.calls[0].key, purchases.calls[1].key)
        assertTrue(vm.state.value.purchase is PurchaseStatus.Granted)
    }

    @Test
    fun pendingFromStoreOrServerNeverUnlocks() = runTest {
        val billing = FakeBilling()
        val vm = plans(billing)
        vm.buyMonthly(RecordingLauncher())
        billing.events.emit(StorePurchaseEvent.Pending(MONTHLY_DEMO))
        assertEquals(PurchaseStatus.Pending, vm.state.value.purchase)

        val gate = FakeGate()
        val pending = FakePurchases(mutableListOf(DataResult.Success(verification(PurchaseVerificationResult.PENDING))))
        val vm2 = plans(billing, pending, gate)
        vm2.buyMonthly(RecordingLauncher())
        billing.purchased(MONTHLY_DEMO, "demo:acct-1:$MONTHLY_DEMO:1:pendingAAA")
        assertEquals(PurchaseStatus.Pending, vm2.state.value.purchase)
        assertEquals(1, gate.refreshes)
    }

    @Test
    fun cancelReturnsSilently() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases()
        val vm = plans(billing, purchases)
        vm.buyMonthly(RecordingLauncher())
        billing.events.emit(StorePurchaseEvent.Cancelled)
        assertEquals(PurchaseStatus.Idle, vm.state.value.purchase)
        assertTrue(purchases.calls.isEmpty())
    }

    @Test
    fun liveWithoutStoreShowsNotConfiguredAndNeverLaunches() = runTest {
        val launcher = RecordingLauncher()
        val vm = plans(FakeBilling(BillingChannelKind.NONE))
        assertFalse(vm.state.value.storeConfigured)
        vm.buyMonthly(launcher)
        assertEquals(PurchaseStatus.NotConfigured, vm.state.value.purchase)
        assertTrue(launcher.launches.isEmpty())

        val vm2 = plans(FakeBilling())
        vm2.buyMonthly(RecordingLauncher(PurchaseLaunchResult.NotConfigured))
        assertEquals(PurchaseStatus.NotConfigured, vm2.state.value.purchase)
    }

    @Test
    fun signedOutCannotBuy() = runTest {
        val launcher = RecordingLauncher()
        val vm = plans(signedIn = false)
        vm.buyMonthly(launcher)
        assertTrue(launcher.launches.isEmpty())
        assertFalse(vm.state.value.signedIn)
    }

    @Test
    fun plansComeFromServerCatalogueWithStoreProduct() {
        val vm = plans()
        val options = (vm.state.value.plans as UiState.Content).data
        assertEquals(listOf(PlanKind.MONTHLY, PlanKind.TRIP_PASS), options.map { it.kind })
        assertEquals(MONTHLY_DEMO, options[0].productId)
        assertEquals(Money(49_900, "INR"), options[0].price)
        assertEquals(3, options[1].minDays)

        val notPurchasable = plans(catalog = FakePlans(DataResult.Success(com.rova.core.model.PlanCatalog(com.rova.core.model.PlanMarket.IN, listOf(monthlyPlan(purchasable = false)), null))))
        assertFalse((notPurchasable.state.value.plans as UiState.Content).data.single().canBuy)
    }

    @Test
    fun restoreVerifiesOwnedPurchasesThenRefreshes() = runTest {
        val billing = FakeBilling(BillingChannelKind.PLAY, owned = com.rova.core.entitlements.StoreQueryResult.Purchases(
            listOf(com.rova.core.entitlements.StorePurchase("plus_monthly", "owned-token", null, 1, 0L, true)),
        ))
        val purchases = FakePurchases()
        val gate = FakeGate()
        val vm = plans(billing, purchases, gate)
        vm.restore()
        assertEquals("owned-token", purchases.calls.single().token)
        assertEquals(1, gate.refreshes)
        assertEquals(RestoreResult.RESTORED, vm.state.value.restore)

        val none = plans(FakeBilling(BillingChannelKind.NONE))
        none.restore()
        assertEquals(RestoreResult.NOT_AVAILABLE, none.state.value.restore)
    }

    // ---- Trip Pass ----

    @Test
    fun tripPassRules() {
        assertFalse(TripPassRules.isValid(2, 3, null))
        assertTrue(TripPassRules.isValid(3, 3, null))
        assertTrue(TripPassRules.isValid(999, 3, null))
        assertFalse(TripPassRules.isValid(11, 3, 10))
        assertEquals(3, TripPassRules.clamp(1, 3, null))
    }

    @Test
    fun tripPassStepperHasMinimumThreeAndNoMaximum() {
        val vm = tripPass()
        assertEquals(3, vm.state.value.days)
        assertFalse(vm.state.value.canDecrease)
        vm.decrement()
        assertEquals(3, vm.state.value.days)
        repeat(20) { vm.increment() }
        assertEquals(23, vm.state.value.days)
        assertTrue(vm.state.value.canIncrease)
        assertEquals(Money(230_000, "INR"), vm.state.value.total)
    }

    @Test
    fun tripPassRestoresDaysAndClampsBelowMinimum() {
        assertEquals(7, tripPass(saved = SavedStateHandle(mapOf(TripPassViewModel.KEY_DAYS to 7))).state.value.days)
        assertEquals(3, tripPass(saved = SavedStateHandle(mapOf(TripPassViewModel.KEY_DAYS to 1))).state.value.days)
    }

    @Test
    fun tripPassPurchaseSendsDaysAsQuantityAndShowsServerPeriod() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases()
        val serverUntil = Instant.parse("2026-12-25T10:00:00Z")
        val gate = FakeGate(DataResult.Success(plusEntitlements(until = serverUntil).copy(source = com.rova.core.model.EntitlementSource.TRIP_PASS)))
        val launcher = RecordingLauncher()
        val vm = tripPass(billing, purchases, gate)
        repeat(2) { vm.increment() }
        vm.continueToPayment(launcher)
        assertEquals(listOf(TRIP_DEMO to 5), launcher.launches)

        billing.purchased(TRIP_DEMO, "demo:acct-1:$TRIP_DEMO:5:okEEEEEE", quantity = 5)
        assertEquals(PurchaseKind.TRIP_PASS, purchases.calls.single().kind)
        assertEquals(PurchaseStatus.Granted(serverUntil, simulated = true), vm.state.value.purchase)
    }

    @Test
    fun tripPassServerDurationRejectionShowsValidation() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases(
            mutableListOf(DataResult.Failure(RovaError.Validation("too short", code = "trip_pass_duration_invalid", httpStatus = 422))),
        )
        val vm = tripPass(billing, purchases)
        vm.continueToPayment(RecordingLauncher())
        billing.purchased(TRIP_DEMO, "demo:acct-1:$TRIP_DEMO:3:okFFFFFF", quantity = 3)
        assertTrue(vm.state.value.durationError)
        assertEquals(PurchaseStatus.Idle, vm.state.value.purchase)
        vm.increment()
        assertFalse(vm.state.value.durationError)
    }

    @Test
    fun sessionExpiryKeepsTokenForVerificationAfterSignIn() = runTest {
        val billing = FakeBilling()
        val purchases = FakePurchases(mutableListOf(DataResult.Failure(RovaError.SessionExpired), DataResult.Success(verification(PurchaseVerificationResult.ALREADY_PROCESSED))))
        val vm = tripPass(billing, purchases)
        val launcher = RecordingLauncher()
        vm.continueToPayment(launcher)
        billing.purchased(TRIP_DEMO, "tok-session", quantity = 3)
        assertEquals(PurchaseStatus.SignInRequired, vm.state.value.purchase)
        vm.retry(launcher)
        assertEquals(1, launcher.launches.size)
        assertEquals(listOf("tok-session", "tok-session"), purchases.calls.map { it.token })
        assertTrue(vm.state.value.purchase is PurchaseStatus.Granted)
    }

    // ---- Popup helpers ----

    @Test
    fun upgradeFeatureLeadsTheList() {
        assertEquals(PlusFeature.TERRAIN_3D, orderedFeatures(parseFeature("TERRAIN_3D")).first())
        assertEquals(PLUS_FEATURES, orderedFeatures(parseFeature("LOCAL_AWARENESS_UNLIMITED")))
        assertEquals(3, orderedFeatures(PlusFeature.HIDDEN_GEMS).size)
    }

    @Test
    fun pricesAreFormattedFromMinorUnits() {
        assertEquals("$5", MoneyFormat.format(Money(500, "USD"), Locale.US))
        assertEquals("$4.50", MoneyFormat.format(Money(450, "USD"), Locale.US))
        val inr = MoneyFormat.format(Money(49_900, "INR"))
        assertTrue(inr, inr.contains("499") && !inr.contains("."))
        assertEquals(Money(30_000, "INR"), MoneyFormat.times(Money(10_000, "INR"), 3))
    }
}
