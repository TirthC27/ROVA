package com.rova.core.data.presence

import android.Manifest
import android.app.Application
import androidx.test.core.app.ApplicationProvider
import androidx.work.WorkInfo
import androidx.work.WorkManager
import androidx.work.testing.WorkManagerTestInitHelper
import com.rova.core.common.result.DataResult
import com.rova.core.data.preferences.hostPreferencesDataStore
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.location.device.LocationFixSource
import com.rova.core.location.device.RawFix
import com.rova.core.network.service.CrowdService
import com.rova.core.network.service.GeofenceService
import com.rova.core.network.service.ProfileService
import java.io.File
import java.util.concurrent.CopyOnWriteArrayList
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.emptyFlow
import mockwebserver3.Dispatcher
import mockwebserver3.MockResponse
import mockwebserver3.MockWebServer
import mockwebserver3.RecordedRequest
import okhttp3.Headers.Companion.headersOf
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.Shadows.shadowOf

/**
 * Sprint 4.5: consent `granted` without the 18+ declaration must not start venue presence. OS
 * permissions are granted and the account is signed in, so the declaration is the only gate.
 */
@RunWith(RobolectricTestRunner::class)
class Sprint45AdultDeclarationTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val context: Application = ApplicationProvider.getApplicationContext()
    private val scope = CoroutineScope(Dispatchers.IO + SupervisorJob())
    private val server = MockWebServer()
    private val paths = CopyOnWriteArrayList<String>()

    @Volatile
    private var adult = false
    private lateinit var h: DataTestHarness

    @Before
    fun setUp() {
        server.dispatcher = object : Dispatcher() {
            override fun dispatch(request: RecordedRequest): MockResponse {
                paths += request.url.encodedPath
                val body = """{"required_disclosure_version":"2026-12","purposes":[],"updated_at":null,""" +
                    """"disclosure_version":"2026-12","status":"granted","crowd_contribution_active":true,""" +
                    """"adult_confirmed":$adult}"""
                return MockResponse(code = 200, headers = headersOf("Content-Type", "application/json"), body = body)
            }
        }
        server.start()
        h = DataTestHarness(server, scope)
        shadowOf(context).grantPermissions(
            Manifest.permission.ACCESS_FINE_LOCATION,
            Manifest.permission.ACCESS_BACKGROUND_LOCATION,
        )
        WorkManagerTestInitHelper.initializeTestWorkManager(context)
    }

    @After
    fun tearDown() {
        server.close()
        h.close()
        scope.cancel()
    }

    private val noFixes = object : LocationFixSource {
        override fun isAvailable() = false

        override suspend fun currentFix(precise: Boolean, timeoutMillis: Long): RawFix? = null

        override fun fixes(precise: Boolean, intervalMillis: Long): Flow<RawFix> = emptyFlow()
    }

    /** One per test: a second DataStore over the same file would fail. */
    private val controller: VenuePresenceController by lazy { newController() }

    private fun newController(): VenuePresenceController {
        val preferences = RovaPreferencesDataSource(hostPreferencesDataStore(scope, File(tmp.root, "prefs.preferences_pb")))
        return VenuePresenceController(
            context = context,
            geofencing = PlayServicesGeofencing(context),
            fixes = DevicePresenceFixes(noFixes, noFixes),
            permissions = AndroidPresencePermissions(context),
            scheduler = WorkManagerPresenceScheduler(context),
            profile = { h.service<ProfileService>() },
            crowds = { h.service<CrowdService>() },
            boundaries = { h.service<GeofenceService>() },
            account = h.account,
            clock = h.dataClock,
            preferences = preferences,
            withdrawals = ConsentWithdrawals(
                { h.service<ProfileService>() }, preferences, h.tokenSource, FakeWithdrawalScheduler(), h.cache,
            ),
            scope = scope,
        )
    }

    private fun regionJobs() = WorkManager.getInstance(context)
        .getWorkInfosForUniqueWork(PresenceJob.REGION.workName).get()
        .filter { it.state != WorkInfo.State.CANCELLED }

    /** `onAppStart` is fire and forget: wait until [done], or for [millis] when nothing should happen. */
    private fun await(millis: Long = 5_000, done: () -> Boolean = { false }) {
        val end = System.currentTimeMillis() + millis
        while (!done() && System.currentTimeMillis() < end) Thread.sleep(20)
    }

    private suspend fun authorized() = (controller.setup() as DataResult.Success).data.authorized

    @Test
    fun grantedConsentWithoutTheAdultDeclarationIsNotAuthorized() = kotlinx.coroutines.runBlocking {
        adult = false
        assertEquals(false, authorized())
    }

    @Test
    fun missingAdultDeclarationStartsNoMonitoring() {
        adult = false
        controller.onAppStart()
        await(done = { paths.isNotEmpty() })
        await(millis = 1_500)

        assertEquals(listOf("/api/v1/me/location-authorization"), paths.distinct())
        assertTrue(regionJobs().isEmpty())
    }

    /** Positive control: the same setup with the declaration does start monitoring. */
    @Test
    fun withTheAdultDeclarationMonitoringStarts() = kotlinx.coroutines.runBlocking {
        adult = true
        assertEquals(true, authorized())
        controller.onAppStart()
        await(done = { regionJobs().isNotEmpty() })

        assertTrue(regionJobs().isNotEmpty())
    }
}
