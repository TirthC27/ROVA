package com.rova.core.location

import app.cash.turbine.test
import com.rova.core.location.device.LocationAccess
import com.rova.core.location.device.LocationFixSource
import com.rova.core.location.device.LocationGrant
import com.rova.core.location.device.RawFix
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.awaitCancellation
import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow
import kotlinx.coroutines.test.currentTime
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

@OptIn(ExperimentalCoroutinesApi::class) // TestScope.currentTime
class DeviceLocationProviderTest {

    private class FakeAccess(var grant: LocationGrant = LocationGrant.PRECISE, var enabled: Boolean = true) : LocationAccess {
        override fun grant(): LocationGrant = grant
        override fun servicesEnabled(): Boolean = enabled
    }

    private class FakeSource(
        var available: Boolean = true,
        var delayMillis: Long = 0,
        var result: RawFix? = null,
        var error: Exception? = null,
        var stream: Flow<RawFix> = flow { awaitCancellation() },
    ) : LocationFixSource {
        var calls = 0
        var lastPrecise: Boolean? = null

        override fun isAvailable(): Boolean = available

        override suspend fun currentFix(precise: Boolean, timeoutMillis: Long): RawFix? {
            calls++
            lastPrecise = precise
            delay(delayMillis)
            error?.let { throw it }
            return result
        }

        override fun fixes(precise: Boolean, intervalMillis: Long): Flow<RawFix> = stream
    }

    private val goaFix = RawFix(latitude = 15.0, longitude = 74.0, accuracyMeters = 8f, timeMillis = 1L)
    private val access = FakeAccess()
    private val fused = FakeSource()
    private val platform = FakeSource()
    private val provider = DeviceLocationProvider(access, fused, platform)

    @Test
    fun `fused fix is used when available`() = runTest {
        fused.result = goaFix
        val fix = provider.currentLocation(10_000)
        assertTrue(fix is LocationFix.Available)
        assertEquals(8f, (fix as LocationFix.Available).accuracyMeters)
        assertEquals(0, platform.calls)
        assertEquals(true, fused.lastPrecise)
    }

    @Test
    fun `platform GPS is used when Play services are missing`() = runTest {
        fused.available = false
        platform.result = goaFix
        assertTrue(provider.currentLocation(10_000) is LocationFix.Available)
        assertEquals(0, fused.calls)
        assertEquals(1, platform.calls)
    }

    @Test
    fun `platform GPS is used when fused fails or has no fix`() = runTest {
        fused.error = IllegalStateException("Play services updating")
        platform.result = goaFix
        assertTrue(provider.currentLocation(10_000) is LocationFix.Available)

        fused.error = null
        fused.result = null
        assertTrue(provider.currentLocation(10_000) is LocationFix.Available)
        assertEquals(2, platform.calls)
    }

    @Test
    fun `no fix within the timeout is Unavailable and the wait is bounded`() = runTest {
        fused.delayMillis = 60_000
        fused.result = goaFix
        platform.delayMillis = 60_000
        platform.result = goaFix
        val fix = provider.currentLocation(timeoutMillis = 5_000)
        assertEquals(LocationFix.Unavailable, fix)
        assertEquals(5_000L, currentTime)
    }

    @Test
    fun `a hanging fused request still leaves time for the platform GPS`() = runTest {
        fused.delayMillis = 60_000
        fused.result = goaFix
        platform.result = goaFix
        assertTrue(provider.currentLocation(timeoutMillis = 10_000) is LocationFix.Available)
        assertEquals("fused gets 60 % of the budget", 6_000L, currentTime)
        assertEquals(1, platform.calls)
    }

    @Test
    fun `fallback shares the overall timeout`() = runTest {
        fused.delayMillis = 1_000
        fused.result = null
        platform.delayMillis = 10_000
        platform.result = goaFix
        assertEquals(LocationFix.Unavailable, provider.currentLocation(timeoutMillis = 5_000))
        assertEquals(5_000L, currentTime)
    }

    @Test
    fun `missing permission and disabled services are reported without touching a backend`() = runTest {
        access.grant = LocationGrant.NONE
        assertEquals(LocationFix.PermissionMissing, provider.currentLocation())
        access.grant = LocationGrant.APPROXIMATE
        access.enabled = false
        assertEquals(LocationFix.ServicesDisabled, provider.currentLocation())
        assertEquals(0, fused.calls + platform.calls)
    }

    @Test
    fun `approximate grant requests an approximate fix`() = runTest {
        access.grant = LocationGrant.APPROXIMATE
        fused.result = goaFix
        provider.currentLocation()
        assertEquals(false, fused.lastPrecise)
    }

    @Test
    fun `revocation during a request is PermissionMissing`() = runTest {
        fused.error = SecurityException("revoked")
        platform.result = goaFix
        assertEquals(LocationFix.PermissionMissing, provider.currentLocation())
        assertEquals(0, platform.calls)
    }

    @Test
    fun `updates fall back to the platform when the fused stream fails`() = runTest {
        fused.stream = flow { throw IllegalStateException("fused unavailable") }
        platform.stream = flow { emit(goaFix) }
        provider.locationUpdates().test {
            assertTrue(awaitItem() is LocationFix.Available)
            awaitComplete()
        }
    }

    @Test
    fun `updates report revocation as PermissionMissing`() = runTest {
        fused.stream = flow {
            emit(goaFix)
            throw SecurityException("revoked")
        }
        provider.locationUpdates().test {
            assertTrue(awaitItem() is LocationFix.Available)
            assertEquals(LocationFix.PermissionMissing, awaitItem())
            awaitComplete()
        }
    }

    @Test
    fun `fixes never expose coordinates through toString`() {
        assertEquals("RawFix(<redacted>)", goaFix.toString())
    }
}
