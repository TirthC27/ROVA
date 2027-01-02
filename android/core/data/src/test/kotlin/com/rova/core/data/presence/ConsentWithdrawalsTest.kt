package com.rova.core.data.presence

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.work.NetworkType
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.preferences.hostPreferencesDataStore
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.network.service.ProfileService
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

internal class FakeWithdrawalScheduler : WithdrawalScheduler {
    var scheduled = 0

    override fun schedule(replace: Boolean) {
        scheduled++
    }
}

private const val CONFIRMED = """{"required_disclosure_version":null,"purposes":[],"updated_at":null,"disclosure_version":"2026-12","status":"revoked","crowd_contribution_active":false}"""

@RunWith(RobolectricTestRunner::class)
class ConsentWithdrawalsTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val server = MockWebServer()
    private val scheduler = FakeWithdrawalScheduler()
    private lateinit var h: DataTestHarness
    private lateinit var preferences: RovaPreferencesDataSource

    @Before
    fun setUp() = server.start()

    @After
    fun tearDown() {
        h.close()
        server.close()
    }

    private fun TestScope.setUpStores() {
        h = DataTestHarness(server, backgroundScope)
        preferences = RovaPreferencesDataSource(hostPreferencesDataStore(backgroundScope, File(tmp.root, "prefs.preferences_pb")))
    }

    /** A new instance over the same stores, as after an app restart. */
    private fun withdrawals() =
        ConsentWithdrawals({ h.service<ProfileService>() }, preferences, h.tokenSource, scheduler, h.cache)

    @Test
    fun aPendingWithdrawalSurvivesARestartAndIsRetriedUntilConfirmed() = runTest {
        setUpStores()
        assertTrue(withdrawals().record("2026-12"))
        assertEquals(1, scheduler.scheduled)

        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), withdrawals().sync())
        h.offline = false
        server.enqueue(error(503, "unavailable"))
        assertTrue(withdrawals().sync() is DataResult.Failure)
        assertTrue(withdrawals().isPending())
        assertTrue(withdrawals().pendingForAccount.first())

        server.enqueue(json(200, CONFIRMED))
        assertEquals(DataResult.Success(Unit), withdrawals().sync())
        assertFalse(withdrawals().isPending())
        assertNull(withdrawals().sync())

        h.takeRequest()
        val put = h.takeRequest()
        assertEquals("/api/v1/me/location-authorization", put.url.encodedPath)
        assertEquals("Bearer access-token", put.headers["Authorization"])
        assertEquals("""{"granted":false,"disclosure_version":"2026-12"}""", put.body!!.utf8())
        assertEquals(2, server.requestCount)
    }

    @Test
    fun aWithdrawalIsNeverSentUnderAnotherAccount() = runTest {
        setUpStores()
        withdrawals().record("2026-12")

        h.tokenSource.account = "user-2"
        h.tokenSource.token = "other-token"
        assertNull(withdrawals().sync())
        assertFalse(withdrawals().isPending())
        withdrawals().resume()
        // Signed out, and the other account deleting itself, keep it too.
        h.tokenSource.token = null
        assertNull(withdrawals().sync())
        withdrawals().forget("user-2")
        preferences.clear()
        assertEquals(0, server.requestCount)
        assertEquals(1, scheduler.scheduled)

        h.tokenSource.account = "user-1"
        h.tokenSource.token = "access-token"
        assertTrue(withdrawals().isPending())
        withdrawals().resume()
        assertEquals(2, scheduler.scheduled)
        server.enqueue(json(200, CONFIRMED))
        assertEquals(DataResult.Success(Unit), withdrawals().sync())
        assertEquals("Bearer access-token", h.takeRequest().headers["Authorization"])
    }

    @Test
    fun anAuthFailureKeepsItPendingAndSendsNoSecondToken() = runTest {
        setUpStores()
        withdrawals().record("2026-12")
        server.enqueue(error(401, "token_expired"))

        assertTrue(withdrawals().sync() is DataResult.Failure)

        assertEquals(1, server.requestCount)
        // The bound request never reaches the authenticator, which would revoke or swap the session.
        assertEquals("access-token", h.tokenSource.token)
        assertTrue(withdrawals().isPending())
    }

    @Test
    fun aPendingWithdrawalReachesTheServerBeforeTheNextGrant() = runTest {
        setUpStores()
        val withdrawals = withdrawals()
        withdrawals.record("2026-12")
        var grants = 0
        val grant: suspend () -> DataResult<Unit> = {
            grants++
            DataResult.Success(Unit)
        }

        // Without the server having seen the withdrawal, nothing may be granted over it.
        h.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), withdrawals.grant(grant))
        assertEquals(0, grants)
        assertTrue(withdrawals.isPending())

        h.offline = false
        server.enqueue(json(200, CONFIRMED))
        assertEquals(DataResult.Success(Unit), withdrawals.grant(grant))
        assertEquals(1, grants)
        assertFalse(withdrawals.isPending())
        assertEquals("""{"granted":false,"disclosure_version":"2026-12"}""", h.takeRequest().body!!.utf8())

        // A withdrawal made while the grant is in flight is newer and stays.
        withdrawals.grant {
            withdrawals.record("2026-12")
            DataResult.Success(Unit)
        }
        assertTrue(withdrawals.isPending())
    }

    @Test
    fun deliveryWaitsForANetworkAndStoppingMonitoringDoesNotCancelIt() {
        val context: Context = ApplicationProvider.getApplicationContext()
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
        h = DataTestHarness(server, kotlinx.coroutines.GlobalScope)

        WorkManagerWithdrawalScheduler(context).schedule(replace = false)
        WorkManagerPresenceScheduler(context).cancelAll()

        val work = WorkManager.getInstance(context)
            .getWorkInfosForUniqueWork(WorkManagerWithdrawalScheduler.WORK_NAME).get().single()
        assertEquals(WorkInfo.State.ENQUEUED, work.state)
        assertEquals(NetworkType.CONNECTED, work.constraints.requiredNetworkType)
    }
}
