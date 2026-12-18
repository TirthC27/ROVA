package com.rova.feature.notifications

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.model.AppNotification
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdLevel
import com.rova.core.model.EntityId
import com.rova.core.model.NotificationPreferences
import com.rova.core.model.NotificationType
import com.rova.core.model.Page
import com.rova.core.navigation.DestinationRoute
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flowOf
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.lang.reflect.Proxy
import java.time.Instant
import java.time.LocalDate
import java.time.ZoneOffset

private inline fun <reified T : Any> unused(): T = Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, method, _ ->
    throw UnsupportedOperationException("Not used in this test: ${method.name}")
} as T

private fun note(id: String, read: Boolean = false, link: String? = null, at: Instant = Instant.parse("2026-12-18T10:24:00Z")) =
    AppNotification(id, NotificationType.CROWD_ALERT, "Crowd update", "Palolem Beach is busy", at, if (read) Instant.EPOCH else null, link)

private class FakeNotifications(
    val pages: Map<String?, DataResult<Page<AppNotification>>> = mapOf(null to DataResult.Success(Page(listOf(note("n1")), null))),
    var markAllResult: DataResult<Unit> = DataResult.Success(Unit),
    var prefs: DataResult<NotificationPreferences> = DataResult.Success(defaultPrefs),
    var updateResult: ((NotificationPreferences) -> DataResult<NotificationPreferences>)? = null,
) : NotificationRepository {
    val calls = mutableListOf<String>()
    val updates = mutableListOf<NotificationPreferences>()
    override suspend fun inbox(cursor: String?, unreadOnly: Boolean): DataResult<Page<AppNotification>> {
        calls += "inbox:$cursor"
        return pages[cursor] ?: DataResult.Failure(RovaError.NotFound)
    }
    override fun observeUnreadCount(): Flow<Int> = flowOf(0)
    override suspend fun markRead(id: EntityId): DataResult<Unit> = DataResult.Success(Unit).also { calls += "markRead:$id" }
    override suspend fun markAllRead(): DataResult<Unit> = markAllResult.also { calls += "markAllRead" }
    override suspend fun preferences(): DataResult<NotificationPreferences> = prefs
    override suspend fun updatePreferences(preferences: NotificationPreferences): DataResult<NotificationPreferences> {
        updates += preferences
        return updateResult?.invoke(preferences) ?: DataResult.Success(preferences)
    }
    override suspend fun registerPushToken(token: String, provider: String): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun unregisterPushToken(token: String): DataResult<Unit> = DataResult.Success(Unit)
}

private val defaultPrefs = NotificationPreferences(
    pushEnabled = true,
    crowdAlerts = true,
    communityActivity = false,
    creatorUpdates = false,
    subscriptionUpdates = true,
    quietHoursStart = "22:00",
    quietHoursEnd = "07:00",
    timezone = "Asia/Kolkata",
)

class NotificationsViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    @Test fun loadsTheFirstPageAndAppendsTheNext() {
        val repo = FakeNotifications(
            pages = mapOf(
                null to DataResult.Success(Page(listOf(note("n1"), note("n2", read = true)), "c2")),
                "c2" to DataResult.Success(Page(listOf(note("n2", read = true), note("n3")), null)),
            ),
        )
        val vm = NotificationsViewModel(repo)
        assertEquals("c2", vm.state.value.nextCursor)
        assertTrue(vm.state.value.canLoadMore)
        vm.loadMore()
        assertEquals(listOf("n1", "n2", "n3"), vm.state.value.items.map { it.id })
        assertNull(vm.state.value.nextCursor)
        assertEquals(listOf("inbox:null", "inbox:c2"), repo.calls)
    }

    @Test fun loadMoreFailureKeepsLoadedRows() {
        val repo = FakeNotifications(pages = mapOf(null to DataResult.Success(Page(listOf(note("n1")), "c2"))))
        val vm = NotificationsViewModel(repo)
        vm.loadMore()
        assertEquals(listOf("n1"), vm.state.value.items.map { it.id })
        assertEquals(InboxMessage.LOAD_MORE_FAILED, vm.state.value.message)
    }

    @Test fun emptyAndOfflineStates() {
        assertEquals(UiState.Empty, NotificationsViewModel(FakeNotifications(pages = mapOf(null to DataResult.Success(Page(emptyList(), null))))).state.value.inbox)
        assertTrue(NotificationsViewModel(FakeNotifications(pages = mapOf(null to DataResult.Failure(RovaError.Offline)))).state.value.inbox is UiState.Offline)
        assertEquals(UiState.SessionExpired, NotificationsViewModel(FakeNotifications(pages = mapOf(null to DataResult.Failure(RovaError.SessionExpired)))).state.value.inbox)
    }

    @Test fun markAllReadClearsEveryUnreadItem() {
        val repo = FakeNotifications(pages = mapOf(null to DataResult.Success(Page(listOf(note("n1"), note("n2")), null))))
        val vm = NotificationsViewModel(repo)
        assertTrue(vm.state.value.hasUnread)
        vm.markAllRead()
        assertFalse(vm.state.value.hasUnread)
        assertTrue("markAllRead" in repo.calls)
    }

    @Test fun markAllReadFailureKeepsUnreadAndReports() {
        val repo = FakeNotifications(markAllResult = DataResult.Failure(RovaError.Offline))
        val vm = NotificationsViewModel(repo)
        vm.markAllRead()
        assertTrue(vm.state.value.hasUnread)
        assertEquals(InboxMessage.OFFLINE, vm.state.value.message)
    }

    @Test fun tapMarksReadThenOpensTheParsedDeepLink() {
        val repo = FakeNotifications(pages = mapOf(null to DataResult.Success(Page(listOf(note("n1", link = "rova://destinations/cola-beach")), null))))
        val vm = NotificationsViewModel(repo)
        vm.open(vm.state.value.items.single())
        assertEquals(listOf("inbox:null", "markRead:n1"), repo.calls)
        assertTrue(vm.state.value.items.single().isRead)
        assertEquals(DestinationRoute("cola-beach"), vm.state.value.destination)
        vm.onNavigated()
        assertNull(vm.state.value.destination)
    }

    @Test fun invalidLinkMarksReadAndStaysOnTheInbox() {
        val repo = FakeNotifications(pages = mapOf(null to DataResult.Success(Page(listOf(note("n1", link = "https://evil.example/x")), null))))
        val vm = NotificationsViewModel(repo)
        vm.open(vm.state.value.items.single())
        assertTrue("markRead:n1" in repo.calls)
        assertNull(vm.state.value.destination)
        assertEquals(InboxMessage.LINK_UNAVAILABLE, vm.state.value.message)
    }

    @Test fun readItemIsNotMarkedAgain() {
        val repo = FakeNotifications(pages = mapOf(null to DataResult.Success(Page(listOf(note("n1", read = true, link = "rova://quiet-nearby")), null))))
        val vm = NotificationsViewModel(repo)
        vm.open(vm.state.value.items.single())
        assertFalse(repo.calls.any { it.startsWith("markRead") })
    }

    @Test fun groupsTodayAndEarlierByLocalDate() {
        val today = LocalDate.parse("2026-12-18")
        val sections = sectionsOf(
            listOf(note("old", at = Instant.parse("2026-12-17T08:00:00Z")), note("new", at = Instant.parse("2026-12-18T10:00:00Z"))),
            today,
            ZoneOffset.UTC,
        )
        assertEquals(listOf(InboxSection.TODAY, InboxSection.EARLIER), sections.map { it.first })
        assertEquals("new", sections[0].second.single().id)
    }
}

private class FakeCrowd(alerts: List<CrowdAlertSubscription>, var unsubscribeResult: DataResult<Unit> = DataResult.Success(Unit)) :
    CrowdRepository by unused<CrowdRepository>() {
    val flow = MutableStateFlow<DataResult<List<CrowdAlertSubscription>>>(DataResult.Success(alerts))
    val removed = mutableListOf<EntityId>()
    override fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>> = flow
    override suspend fun unsubscribeAlert(subscriptionId: EntityId): DataResult<Unit> {
        removed += subscriptionId
        return unsubscribeResult
    }
}

class NotificationPreferencesViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private val alert = CrowdAlertSubscription("a1", "cola", "Cola Beach", CrowdLevel.LOW, enabled = true)

    @Test fun loadsPreferencesAndAlerts() {
        val vm = NotificationPreferencesViewModel(FakeNotifications(), FakeCrowd(listOf(alert)))
        assertEquals(defaultPrefs, (vm.state.value.preferences as UiState.Content).data)
        assertEquals(listOf(alert), vm.state.value.alerts)
    }

    @Test fun toggleSendsTheFullDesiredStateKeepingQuietHours() {
        val repo = FakeNotifications()
        val vm = NotificationPreferencesViewModel(repo, FakeCrowd(emptyList()))
        vm.setToggle(NotificationToggle.COMMUNITY, true)
        val sent = repo.updates.single()
        assertEquals(defaultPrefs.copy(communityActivity = true), sent)
        assertEquals("22:00", sent.quietHoursStart)
        assertTrue((vm.state.value.preferences as UiState.Content).data.communityActivity)
    }

    @Test fun failedUpdateRevertsTheSwitch() {
        val repo = FakeNotifications(updateResult = { DataResult.Failure(RovaError.Server(500, null, null, null)) })
        val vm = NotificationPreferencesViewModel(repo, FakeCrowd(emptyList()))
        vm.setToggle(NotificationToggle.PUSH, false)
        assertTrue((vm.state.value.preferences as UiState.Content).data.pushEnabled)
        assertEquals(PreferencesMessage.SAVE_FAILED, vm.state.value.message)
    }

    @Test fun removeAlertUnsubscribesAndRestoresOnFailure() {
        val crowd = FakeCrowd(listOf(alert), unsubscribeResult = DataResult.Failure(RovaError.Offline))
        val vm = NotificationPreferencesViewModel(FakeNotifications(), crowd)
        vm.removeAlert(alert)
        assertEquals(listOf("a1"), crowd.removed)
        assertEquals(listOf(alert), vm.state.value.alerts)
        assertEquals(PreferencesMessage.ALERT_REMOVE_FAILED, vm.state.value.message)
    }

    @Test fun loadFailureShowsAnHonestState() {
        val vm = NotificationPreferencesViewModel(FakeNotifications(prefs = DataResult.Failure(RovaError.Offline)), FakeCrowd(emptyList()))
        assertTrue(vm.state.value.preferences is UiState.Offline)
    }
}
