package com.rova.core.demo

import android.app.Activity
import android.app.AlertDialog
import android.content.Context
import android.content.DialogInterface
import android.os.Looper
import androidx.test.core.app.ApplicationProvider
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.demo.accounts.DemoAccountDirectoryImpl
import com.rova.core.demo.accounts.DemoGoogleIdTokenProvider
import com.rova.core.demo.billing.SimulatedBillingChannel
import com.rova.core.demo.controls.DemoControlsImpl
import com.rova.core.demo.location.DemoLocationProvider
import com.rova.core.entitlements.PurchaseLaunchResult
import com.rova.core.entitlements.StorePurchaseEvent
import com.rova.core.entitlements.StoreQueryResult
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.Coordinates
import com.rova.core.session.GoogleIdTokenResult
import kotlinx.coroutines.CoroutineStart
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.async
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.test.UnconfinedTestDispatcher
import kotlinx.coroutines.test.resetMain
import kotlinx.coroutines.test.setMain
import kotlinx.coroutines.withTimeout
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.Robolectric
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf
import org.robolectric.shadows.ShadowAlertDialog
import java.util.Optional

/** Simulated billing channel, demo location provider, demo accounts and controls. */
@OptIn(ExperimentalCoroutinesApi::class)
@RunWith(RobolectricTestRunner::class)
class DemoProvidersTest {
    private val env = DemoTestEnv()
    private val context: Context = ApplicationProvider.getApplicationContext()

    @Before
    fun setUp() = Dispatchers.setMain(UnconfinedTestDispatcher())

    @After
    fun tearDown() {
        Dispatchers.resetMain()
        env.close()
        context.getSharedPreferences(DemoControlsImpl.PREFS, Context.MODE_PRIVATE).edit().clear().commit()
    }

    @Test
    fun catalogueProductsHaveStoreFormattedPrices() = runBlocking {
        val channel = SimulatedBillingChannel(env.ctx)
        assertEquals(BillingChannelKind.SIMULATED, channel.kind)
        val result = channel.queryProducts(listOf("demo_rova_plus_monthly_in", "demo_rova_plus_monthly_intl", "demo_rova_trip_pass_in_day", "unknown"))
        val products = (result as StoreQueryResult.Products).products.associateBy { it.productId }
        assertEquals(3, products.size)
        assertEquals("₹499.00", products.getValue("demo_rova_plus_monthly_in").formattedPrice)
        assertEquals(499_000_000L, products.getValue("demo_rova_plus_monthly_in").priceAmountMicros)
        assertEquals("$5.00", products.getValue("demo_rova_plus_monthly_intl").formattedPrice)
        assertEquals("USD", products.getValue("demo_rova_plus_monthly_intl").currencyCode)
        assertEquals("₹100.00", products.getValue("demo_rova_trip_pass_in_day").formattedPrice)
        assertTrue(products.getValue("demo_rova_plus_monthly_in").isSubscription)
        assertTrue(!products.getValue("demo_rova_trip_pass_in_day").isSubscription)
    }

    @Test
    fun simulatedPurchaseDialogConfirmEmitsPurchased() = runBlocking {
        val channel = SimulatedBillingChannel(env.ctx)
        val activity = Robolectric.buildActivity(Activity::class.java).setup().get()
        val event = async(start = CoroutineStart.UNDISPATCHED) { withTimeout(10_000) { channel.purchaseEvents.first() } }
        assertEquals(PurchaseLaunchResult.Launched, channel.launchPurchase(activity, "demo_rova_trip_pass_in_day", null, 4))
        val dialog = ShadowAlertDialog.getLatestAlertDialog()
        assertEquals("Simulated purchase. No payment is taken.", shadowOf(dialog).title.toString())
        assertTrue(shadowOf(dialog).message.toString().contains("₹400.00"))
        dialog.getButton(DialogInterface.BUTTON_POSITIVE).performClick()
        shadowOf(Looper.getMainLooper()).idle()
        val purchased = event.await() as StorePurchaseEvent.Purchased
        assertTrue(purchased.purchase.purchaseToken.startsWith("demo-purchase-"))
        assertEquals(4, purchased.purchase.quantity)
        assertEquals("demo_rova_trip_pass_in_day", purchased.purchase.productId)
        // The store recorded it, so the demo backend can verify it; nothing is granted yet.
        assertEquals(4, env.ctx.dao.storePurchase(purchased.purchase.purchaseToken)!!.quantity)
        assertTrue(env.ctx.dao.purchaseByToken(purchased.purchase.purchaseToken) == null)
    }

    @Test
    fun simulatedPurchaseCancelEmitsCancelled() = runBlocking {
        val channel = SimulatedBillingChannel(env.ctx)
        val activity = Robolectric.buildActivity(Activity::class.java).setup().get()
        val event = async(start = CoroutineStart.UNDISPATCHED) { withTimeout(10_000) { channel.purchaseEvents.first() } }
        channel.launchPurchase(activity, "demo_rova_plus_monthly_in", "demo-offer:demo_rova_plus_monthly_in:monthly", 1)
        val dialog: AlertDialog = ShadowAlertDialog.getLatestAlertDialog()
        dialog.getButton(DialogInterface.BUTTON_NEGATIVE).performClick()
        shadowOf(Looper.getMainLooper()).idle()
        assertEquals(StorePurchaseEvent.Cancelled, event.await())
        assertTrue(channel.launchPurchase(activity, "not_a_product", null, 1) is PurchaseLaunchResult.Failure)
    }

    @Test
    fun simulatedLocationIsOnByDefaultAndPersisted() = runBlocking {
        val controls = DemoControlsImpl(context)
        assertTrue(controls.simulatedLocationEnabled.value)
        val provider = DemoLocationProvider(controls, Optional.empty())
        val fix = provider.currentLocation(1_000) as LocationFix.Available
        assertEquals(15.00888889, fix.coordinates.latitude, 1e-9)
        assertEquals(74.02277778, fix.coordinates.longitude, 1e-9)
        assertTrue(provider.locationUpdates(1_000).first() is LocationFix.Available)
        controls.setSimulatedLocationEnabled(false)
        assertEquals("no device provider bound: honest unavailable", LocationFix.Unavailable, provider.currentLocation(1_000))
        assertEquals(false, DemoControlsImpl(context).simulatedLocationEnabled.value)
        val device = object : LocationProvider {
            val real = LocationFix.Available(Coordinates(12.97, 77.59), 8f, 1L)
            override suspend fun currentLocation(timeoutMillis: Long): LocationFix = real
            override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = flowOf(real)
        }
        val delegating = DemoLocationProvider(controls, Optional.of(device))
        assertEquals(device.real, delegating.currentLocation(1_000))
        assertEquals(device.real, delegating.locationUpdates(1_000).first())
    }

    @Test
    fun demoAccountsSignInWithoutExternalCredentials() = runBlocking {
        val directory = DemoAccountDirectoryImpl()
        assertEquals(listOf("demo-traveller-free", "demo-plus-subscriber", "demo-creator"), directory.accounts.map { it.id })
        assertEquals(GoogleIdTokenResult.NotConfigured, DemoGoogleIdTokenProvider().requestIdToken(context))
        directory.accounts.forEach { account ->
            val r = env.call("POST", "/api/v1/auth/google", body = """{"id_token":"${directory.idTokenFor(account.id)}"}""")
            assertEquals(200, r.code)
            val token = r.str("access_token")
            assertEquals(account.displayName, env.call("GET", "/api/v1/me", token).str("display_name"))
            assertEquals(if (account.isPlus) "plus" else "free", env.call("GET", "/api/v1/entitlements", token).str("tier"))
            assertEquals(account.isCreator.toString(), env.call("GET", "/api/v1/me", token).json["is_creator"].toString())
        }
    }
}
