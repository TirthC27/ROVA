package com.rova.core.data.account

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.discovery.DestinationSnapshots
import com.rova.core.data.discovery.DeviceAreaMemo
import com.rova.core.data.discovery.NetworkExploreRepository
import com.rova.core.data.preferences.hostPreferencesDataStore
import com.rova.core.data.presence.ConsentWithdrawals
import com.rova.core.data.presence.FakeWithdrawalScheduler
import com.rova.core.data.presence.VenuePresence
import com.rova.core.data.presence.VenuePresenceSetup
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.Coordinates
import com.rova.core.model.SupportCategory
import com.rova.core.model.SupportRequest
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.network.service.ExploreService
import com.rova.core.network.service.ProfileService
import com.rova.core.network.service.SupportService
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.toList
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

@RunWith(RobolectricTestRunner::class)
class AccountRepositoriesTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness
    private lateinit var preferences: RovaPreferencesDataSource
    private val memo = DeviceAreaMemo()

    private var withdrawals = 0
    private val presence = object : VenuePresence {
        override suspend fun setup() = DataResult.Success(VenuePresenceSetup(null, false))
        override suspend fun authorize(disclosureVersion: String) = setup()
        override fun onAppStart() = Unit
        override fun onAppForeground() = Unit
        override fun onPermissionsChanged() = Unit
        override suspend fun withdraw() {
            withdrawals++
        }
    }

    @Before
    fun setUp() {
        server = MockWebServer()
        server.start()
    }

    @After
    fun tearDown() {
        if (::harness.isInitialized) harness.close()
        server.close()
    }

    private fun TestScope.newProfileRepository(): NetworkProfileRepository {
        val h = DataTestHarness(server, backgroundScope).also { harness = it }
        preferences = RovaPreferencesDataSource(hostPreferencesDataStore(backgroundScope, File(tmp.root, "prefs.preferences_pb")))
        val withdrawals =
            ConsentWithdrawals({ h.service<ProfileService>() }, preferences, h.tokenSource, FakeWithdrawalScheduler(), h.cache)
        return NetworkProfileRepository(h.service<ProfileService>(), h.cache, preferences, memo, { presence }, withdrawals)
    }

    @Test
    fun successfulPreferenceSyncDropsTheSavedExploreFeed() = runTest {
        val repository = newProfileRepository()
        val explore = NetworkExploreRepository(harness.service<ExploreService>(), harness.cache, DestinationSnapshots(harness.cache), memo)
        val southGoa = AreaSelection.Manual(Area("place-south-goa", "South Goa", "Goa", center = Coordinates(15.2, 74.1), bounds = null))
        server.enqueue(json(200, Fixtures.explore("d1")))
        explore.explore(southGoa)
        assertTrue(explore.observeExplore(southGoa).toList().single().fromCache) // fresh copy: no request
        assertEquals(1, server.requestCount)

        server.enqueue(json(200, Fixtures.preferences(theme = "mountain", appearance = "dark")))
        assertTrue(repository.syncPreferences(UserPreferences(VisualTheme.MOUNTAIN, Appearance.DARK, crowdContributionConsent = false)) is DataResult.Success)
        server.enqueue(json(200, Fixtures.explore("d2")))

        val emissions = explore.observeExplore(southGoa).toList()

        assertEquals(1, emissions.size)
        assertFalse(emissions[0].fromCache)
        assertEquals(listOf("d2"), (emissions[0].result as DataResult.Success).data.nearbyFavourites.map { it.id })
        assertEquals(3, server.requestCount)
    }

    @Test
    fun observeProfileFollowsTheCachedMe() = runTest {
        val repository = newProfileRepository()
        repository.observeProfile().test {
            assertNull(awaitItem())

            server.enqueue(json(200, Fixtures.me(name = "Asha")))
            assertEquals("Asha", (repository.refreshProfile() as DataResult.Success).data.displayName)
            assertEquals("Asha", awaitItem()?.displayName)

            server.enqueue(json(200, Fixtures.me(name = "Asha K")))
            assertEquals("Asha K", (repository.updateDisplayName("  Asha K ") as DataResult.Success).data.displayName)
            assertEquals("Asha K", awaitItem()?.displayName)
            cancelAndIgnoreRemainingEvents()
        }
        harness.takeRequest()
        val patch = harness.takeRequest()
        assertEquals("PATCH", patch.method)
        assertEquals("{\"display_name\":\"Asha K\"}", patch.body!!.utf8())

        harness.offline = true
        assertEquals("Asha K", (repository.refreshProfile() as DataResult.Success).data.displayName)
        assertTrue((repository.updateDisplayName("   ") as DataResult.Failure).error is RovaError.Validation)
    }

    @Test
    fun syncPreferencesSendsThemeAndAppearanceOnly() = runTest {
        val repository = newProfileRepository()
        server.enqueue(json(200, Fixtures.preferences(theme = "mountain", appearance = "dark")))
        val local = UserPreferences(VisualTheme.MOUNTAIN, Appearance.DARK, crowdContributionConsent = true)

        val result = (repository.syncPreferences(local) as DataResult.Success).data

        assertEquals(local, result)
        val body = harness.takeRequest().body!!.utf8()
        assertEquals("{\"travel_theme\":\"mountain\",\"appearance\":\"dark\"}", body)
        assertFalse(body.contains("consent"))
    }

    @Test
    fun consentRevocationAppliesLocallyEvenOfflineGrantOnlyAfterTheServer() = runTest {
        val repository = newProfileRepository()
        preferences.setCrowdContributionConsent(true)
        harness.offline = true

        assertEquals(DataResult.Failure(RovaError.Offline), repository.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, false, "2026-12"))
        // Venue monitoring stops on the device even when the request cannot be sent.
        assertEquals(1, withdrawals)
        assertFalse(preferences.data.first().crowdContributionConsent)
        assertTrue(preferences.data.first().contributionRevoked)
        assertEquals(1, preferences.pendingWithdrawals.first().size)

        assertEquals(DataResult.Failure(RovaError.Offline), repository.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, true, "2026-12"))
        assertFalse(preferences.data.first().crowdContributionConsent)

        harness.offline = false
        // The withdrawal the server never received goes first, then the new grant.
        server.enqueue(json(200, """{"required_disclosure_version":null,"purposes":[],"updated_at":null,"disclosure_version":"2026-12","status":"revoked","crowd_contribution_active":false}"""))
        server.enqueue(json(200, """{"required_disclosure_version":null,"purposes":[],"updated_at":null,"disclosure_version":"2026-12","status":"granted","crowd_contribution_active":true}"""))
        server.enqueue(json(200, Fixtures.me(contributionGranted = true)))
        val profile = (repository.setConsent(ConsentPurpose.LOCATION_CONTRIBUTION, true, "2026-12") as DataResult.Success).data
        assertTrue(profile.consent(ConsentPurpose.LOCATION_CONTRIBUTION)!!.granted)
        assertTrue(preferences.data.first().crowdContributionConsent)
        assertFalse(preferences.data.first().contributionRevoked)
        assertTrue(preferences.pendingWithdrawals.first().isEmpty())
        assertEquals("{\"granted\":false,\"disclosure_version\":\"2026-12\"}", harness.takeRequest().body!!.utf8())
        val put = harness.takeRequest()
        assertEquals("/api/v1/me/location-authorization", put.url.encodedPath)
        assertEquals("{\"granted\":true,\"disclosure_version\":\"2026-12\"}", put.body!!.utf8())

        assertTrue((repository.setConsent(ConsentPurpose.CROWD_ALERTS, true, "") as DataResult.Failure).error is RovaError.Validation)
    }

    @Test
    fun photoUploadIsNotConfiguredAndDeletionConfirms() = runTest {
        val repository = newProfileRepository()
        assertEquals(DataResult.Failure(RovaError.NotConfigured("profile_photo_upload")), repository.updatePhoto("content://x"))
        assertEquals(0, server.requestCount)

        server.enqueue(json(200, Fixtures.me()))
        repository.refreshProfile()
        harness.takeRequest()
        server.enqueue(json(200, """{"deleted":true,"subscription_notice":"Cancel your Google Play subscription."}"""))
        assertEquals("Cancel your Google Play subscription.", (repository.deleteAccount() as DataResult.Success).data.subscriptionNotice)
        assertEquals(1, withdrawals)
        assertEquals("{\"confirm\":\"DELETE\"}", harness.takeRequest().body!!.utf8())
        assertNull(repository.observeProfile().first())

        server.enqueue(json(200, """{"generated_at":"2026-12-17T10:00:00Z","data":{"user":{"id":"u1"}}}"""))
        assertTrue((repository.exportData() as DataResult.Success).data.json.contains("u1"))
    }

    @Test
    fun supportSubmitUsesIdempotencyKeyAndContactIsCached() = runTest {
        val h = DataTestHarness(server, backgroundScope).also { harness = it }
        val repository = NetworkSupportRepository(h.service<SupportService>(), h.cache)
        server.enqueue(json(201, """{"id":"s1","status":"open","created_at":"2026-12-17T10:00:00Z"}"""))
        val ticket = repository.submit(SupportRequest("Map", "Download stuck", contactEmail = null, category = SupportCategory.MAPS), "support-key-1")
        assertEquals("s1", (ticket as DataResult.Success).data.id)
        assertEquals("support-key-1", h.takeRequest().headers["Idempotency-Key"])

        server.enqueue(json(200, Fixtures.CONTACT))
        assertEquals("help@rova.example", (repository.contact() as DataResult.Success).data.supportEmail)
        h.offline = true
        assertNull((repository.contact() as DataResult.Success).data.travelAgencyEmail)

        h.offline = false
        server.enqueue(error(429, "rate_limited"))
        val limited = repository.submit(SupportRequest("Map", "Again", contactEmail = null), null) as DataResult.Failure
        assertTrue(limited.error is RovaError.RateLimited)
    }
}
