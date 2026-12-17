package com.rova.core.data.notifications

import app.cash.turbine.test
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.testing.DataTestHarness
import com.rova.core.data.testing.Fixtures
import com.rova.core.data.testing.error
import com.rova.core.data.testing.json
import com.rova.core.data.testing.noContent
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.NotificationType
import com.rova.core.network.service.NotificationsService
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import mockwebserver3.MockWebServer
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner

@RunWith(RobolectricTestRunner::class)
class NotificationRepositoryTest {
    private lateinit var server: MockWebServer
    private lateinit var harness: DataTestHarness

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

    private fun TestScope.newRepository(): CachedNotificationRepository {
        val h = DataTestHarness(server, backgroundScope).also { harness = it }
        return CachedNotificationRepository(
            service = h.service<NotificationsService>(),
            dao = h.database.notificationDao(),
            syncState = h.database.syncStateDao(),
            cache = h.cache,
            triggers = h.triggers,
            clock = h.dataClock,
        )
    }

    @Test
    fun unreadCountFollowsTheServerCountAndLocalReads() = runTest {
        val repository = newRepository()
        repository.observeUnreadCount().test {
            assertEquals(0, awaitItem())

            server.enqueue(json(200, Fixtures.notificationPage(Fixtures.notification("n1"), Fixtures.notification("n2"), unread = 7, next = "c2")))
            val page = repository.inbox() as DataResult.Success
            assertEquals("/api/v1/notifications", harness.takeRequest().url.encodedPath)
            assertEquals(listOf("n1", "n2"), page.data.items.map { it.id })
            assertEquals("c2", page.data.nextCursor)
            assertEquals(NotificationType.CROWD_ALERT, page.data.items.first().type)
            assertEquals("d1", page.data.items.first().payload["destination_id"])
            // The server count covers unloaded pages too.
            awaitUntil(7)

            server.enqueue(noContent())
            assertEquals(DataResult.Success(Unit), repository.markRead("n1"))
            assertEquals("/api/v1/notifications/n1/read", harness.takeRequest().url.encodedPath)
            awaitUntil(6)

            server.enqueue(noContent())
            assertEquals(DataResult.Success(Unit), repository.markAllRead())
            assertEquals("/api/v1/notifications/read-all", harness.takeRequest().url.encodedPath)
            awaitUntil(0)
            cancelAndIgnoreRemainingEvents()
        }
    }

    /** Room flows may pass through intermediate values; wait for the expected one. */
    private suspend fun app.cash.turbine.ReceiveTurbine<Int>.awaitUntil(expected: Int) {
        var value = awaitItem()
        while (value != expected) value = awaitItem()
    }

    @Test
    fun offlineReadIsQueuedReplayedAndNotCountedTwice() = runTest {
        val repository = newRepository()
        server.enqueue(json(200, Fixtures.notificationPage(Fixtures.notification("n1"), Fixtures.notification("n2"), unread = 2)))
        repository.inbox()
        harness.takeRequest()

        harness.offline = true
        assertEquals(DataResult.Success(Unit), repository.markRead("n1"))
        assertEquals(1, harness.scheduler.requests.get())
        assertTrue(harness.database.notificationDao().get("n1")!!.localReadPending)

        // Offline inbox: the cached first page, stale, with the local read applied.
        val offline = repository.inbox() as DataResult.Success
        assertTrue(offline.data.items.first { it.id == "n1" }.isRead)
        assertNotNull(offline.freshness.validUntil)
        repository.observeUnreadCount().test {
            assertEquals(1, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }

        // Back online: the queued receipt is sent before the page, and the server count (which
        // already includes it) is used.
        harness.offline = false
        server.enqueue(noContent())
        server.enqueue(json(200, Fixtures.notificationPage(Fixtures.notification("n1", read = true), Fixtures.notification("n2"), unread = 1)))
        repository.inbox()
        assertEquals("/api/v1/notifications/n1/read", harness.takeRequest().url.encodedPath)
        assertEquals("/api/v1/notifications", harness.takeRequest().url.encodedPath)
        assertFalse(harness.database.notificationDao().get("n1")!!.localReadPending)
        repository.observeUnreadCount().test {
            assertEquals(1, awaitItem())
            cancelAndIgnoreRemainingEvents()
        }
    }

    @Test
    fun offlineInboxWithoutAnyFetchIsOfflineAndErrorsMap() = runTest {
        val repository = newRepository()
        harness.offline = true
        assertEquals(DataResult.Failure(RovaError.Offline), repository.inbox())
        assertEquals(DataResult.Failure(RovaError.Offline), repository.markRead("unknown"))

        harness.offline = false
        server.enqueue(error(401, "invalid_token"))
        assertEquals(DataResult.Failure(RovaError.SessionExpired), repository.inbox(unreadOnly = true))
        assertEquals("true", harness.takeRequest().url.queryParameter("unread_only"))
    }

    @Test
    fun preferencesAreCachedAndUpdatesSendEveryField() = runTest {
        val repository = newRepository()
        server.enqueue(json(200, Fixtures.NOTIFICATION_PREFS))
        val prefs = (repository.preferences() as DataResult.Success).data
        harness.takeRequest()
        assertEquals("Asia/Kolkata", prefs.timezone)

        val changed = prefs.copy(communityActivity = true, quietHoursStart = null, quietHoursEnd = null)
        server.enqueue(json(200, Fixtures.NOTIFICATION_PREFS.replace("\"community_activity\":false", "\"community_activity\":true")))
        assertTrue((repository.updatePreferences(changed) as DataResult.Success).data.communityActivity)
        val body = harness.takeRequest().body!!.utf8()
        assertTrue(body.contains("\"quiet_hours_start\":null"))
        assertTrue(body.contains("\"push_enabled\":true"))

        harness.offline = true
        assertTrue((repository.preferences() as DataResult.Success<NotificationPreferences>).data.communityActivity)
    }

    @Test
    fun pushTokenValidationHappensBeforeAnyRequest() = runTest {
        val repository = newRepository()
        assertTrue((repository.registerPushToken("t".repeat(40), provider = "apns") as DataResult.Failure).error is RovaError.Validation)
        assertTrue((repository.registerPushToken("short", provider = "fcm") as DataResult.Failure).error is RovaError.Validation)
        assertEquals(0, server.requestCount)

        server.enqueue(noContent())
        assertEquals(DataResult.Success(Unit), repository.registerPushToken("t".repeat(40), provider = "fcm"))
        val request = harness.takeRequest()
        assertEquals("PUT", request.method)
        assertTrue(request.body!!.utf8().contains("\"token\":\"tttttttttttttttttttttttttttttttttttttttt\""))
    }
}
