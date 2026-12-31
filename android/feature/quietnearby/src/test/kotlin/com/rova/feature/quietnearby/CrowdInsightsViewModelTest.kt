package com.rova.feature.quietnearby

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.model.BestTimeWindow
import com.rova.core.model.CommunityBand
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdLevel
import com.rova.core.model.CrowdPrediction
import com.rova.core.model.PlusFeature
import com.rova.core.model.PredictionDay
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test

class CrowdInsightsViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val destinations = FakeDestinations().apply {
        details["d1"] = DataResult.Success(destination("d1", "Cola Beach", timezone = "Asia/Kolkata"))
    }
    private val crowd = FakeCrowd()
    private val gate = FakeGate()

    private fun vm(handle: SavedStateHandle = SavedStateHandle(mapOf("destinationId" to "d1"))) =
        CrowdInsightsViewModel(handle, destinations, crowd, gate)

    private val forecast = CrowdForecast(
        destinationId = "d1", available = true, unavailableReason = null,
        windows = listOf(CrowdPrediction("d1", NOW, NOW.plusSeconds(3600), CrowdLevel.LOW, null)),
        bestTime = BestTimeWindow(NOW, NOW.plusSeconds(7200), CrowdLevel.LOW),
        method = "seasonal_naive", holdoutAccuracy = 0.7, trainedAt = null, disclaimer = "Forecast",
    )

    @Test
    fun `place row is free and uses current conditions when they arrive`() = runTest {
        crowd.conditionsResult = DataResult.Success(mapOf("d1" to crowd(CrowdLevel.HIGH)))
        val vm = vm()
        val place = (vm.state.value.place as UiState.Content).data
        assertEquals("Cola Beach", place.name)
        assertEquals("Asia/Kolkata", place.timezone)
        assertEquals(CrowdLevel.HIGH, place.crowd?.level)
        assertEquals(listOf(PlusFeature.CROWD_PREDICTIONS), gate.requested)
    }

    @Test
    fun `opening the sheet shows the cached value and demands once`() = runTest {
        crowd.conditionsResult = DataResult.Success(mapOf("d1" to crowd(CrowdLevel.LOW)))
        crowd.demandResult = DataResult.Success(crowd(CrowdLevel.HIGH))
        crowd.communityResult = DataResult.Success(CommunityBand.FROM_10)
        val vm = vm()
        vm.retry()
        val place = (vm.state.value.place as UiState.Content).data
        assertEquals(CrowdLevel.HIGH, place.crowd?.level)
        assertEquals(CommunityBand.FROM_10, place.community)
        assertEquals(listOf("d1"), crowd.demandRequests)
    }

    @Test
    fun `a failed demand keeps the cached value`() = runTest {
        crowd.conditionsResult = DataResult.Success(mapOf("d1" to crowd(CrowdLevel.LOW)))
        val place = (vm().state.value.place as UiState.Content).data
        assertEquals(CrowdLevel.LOW, place.crowd?.level)
        assertNull(place.community)
    }

    @Test
    fun `locked users get the compact prompt and no prediction request`() = runTest {
        val vm = vm()
        assertEquals(ForecastState.Locked, vm.state.value.forecast)
        assertTrue(crowd.forecastRequests.isEmpty())
        assertEquals(PlusUpgradeRoute("CROWD_PREDICTIONS"), vm.upgradeRoute())
        gate.access.value = FeatureAccess.SignInRequired
        assertEquals(ForecastState.Locked, vm.state.value.forecast)
        gate.access.value = FeatureAccess.Checking
        assertEquals(ForecastState.Checking, vm.state.value.forecast)
        gate.access.value = FeatureAccess.OfflineExpired
        assertEquals(ForecastState.OfflineExpired, vm.state.value.forecast)
        assertTrue(crowd.forecastRequests.isEmpty())
    }

    @Test
    fun `plus users get today, then tomorrow on request`() = runTest {
        gate.access.value = FeatureAccess.Granted
        crowd.forecastResult = DataResult.Success(forecast)
        val handle = SavedStateHandle(mapOf("destinationId" to "d1"))
        val vm = vm(handle)
        assertEquals(ForecastState.Available(forecast), vm.state.value.forecast)
        vm.selectDay(PredictionDay.TOMORROW)
        assertEquals(listOf("d1" to PredictionDay.TODAY, "d1" to PredictionDay.TOMORROW), crowd.forecastRequests)
        assertEquals(PredictionDay.TOMORROW, vm.state.value.day)
        // The selected day survives process death.
        assertEquals(PredictionDay.TOMORROW, vm(handle).state.value.day)
    }

    @Test
    fun `unavailable forecast keeps the server reason`() = runTest {
        gate.access.value = FeatureAccess.Granted
        crowd.forecastResult = DataResult.Success(
            forecast.copy(available = false, unavailableReason = "insufficient_history", windows = emptyList(), bestTime = null),
        )
        val vm = vm()
        assertEquals(ForecastState.Unavailable("insufficient_history"), vm.state.value.forecast)
    }

    @Test
    fun `server plus_required wins over a granted gate`() = runTest {
        gate.access.value = FeatureAccess.Granted
        crowd.forecastResult = DataResult.Failure(RovaError.Forbidden("plus_required", "ROVA Plus required"))
        val vm = vm()
        assertEquals(ForecastState.Locked, vm.state.value.forecast)
        assertEquals(1, gate.refreshCalls)
        // Another Granted emission or day change does not re-request while the server says no.
        vm.selectDay(PredictionDay.TOMORROW)
        assertEquals(ForecastState.Locked, vm.state.value.forecast)
        assertEquals(1, crowd.forecastRequests.size)
    }

    @Test
    fun `offline, expired session and other errors are shown without a paywall`() = runTest {
        gate.access.value = FeatureAccess.Granted
        crowd.forecastResult = DataResult.Failure(RovaError.Offline)
        val vm = vm()
        assertEquals(ForecastState.Offline, vm.state.value.forecast)
        crowd.forecastResult = DataResult.Failure(RovaError.SessionExpired)
        vm.retry()
        assertEquals(ForecastState.SessionExpired, vm.state.value.forecast)
        crowd.forecastResult = DataResult.Failure(RovaError.Forbidden("consent_required", null))
        vm.retry()
        assertTrue(vm.state.value.forecast is ForecastState.Failed)
    }

    @Test
    fun `missing destination shows an error state`() = runTest {
        destinations.details.remove("d1")
        val vm = vm()
        assertEquals(UiState.Error(RovaError.NotFound), vm.state.value.place)
    }

    @Test
    fun `conditions that arrive before the place still win over the detail crowd`() = runTest {
        val detail = CompletableDeferred<Unit>()
        val late = object : DestinationRepository by destinations {
            override fun observeDestination(id: String) = flow {
                detail.await()
                emit(DataResult.Success(destination("d1", "Cola Beach", timezone = "Asia/Kolkata")))
            }
        }
        crowd.conditionsResult = DataResult.Success(mapOf("d1" to crowd(CrowdLevel.HIGH)))
        val vm = CrowdInsightsViewModel(SavedStateHandle(mapOf("destinationId" to "d1")), late, crowd, gate)
        detail.complete(Unit)
        runCurrent()
        assertEquals(CrowdLevel.HIGH, (vm.state.value.place as UiState.Content).data.crowd?.level)
    }
}
