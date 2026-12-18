package com.rova.feature.support

import androidx.lifecycle.SavedStateHandle
import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.SupportRepository
import com.rova.core.model.SupportCategory
import com.rova.core.model.SupportContact
import com.rova.core.model.SupportRequest
import com.rova.core.model.SupportTicket
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.time.Instant

private class FakeSupport(
    var contactResult: DataResult<SupportContact> = DataResult.Success(
        SupportContact("help@rova.example", null, listOf("How do offline maps work?", "How are crowds estimated?")),
    ),
    var submitResults: MutableList<DataResult<SupportTicket>> = mutableListOf(DataResult.Success(SupportTicket("t-1", Instant.EPOCH))),
) : SupportRepository {
    val submitted = mutableListOf<Pair<SupportRequest, String?>>()
    override suspend fun submit(request: SupportRequest, idempotencyKey: String?): DataResult<SupportTicket> {
        submitted += request to idempotencyKey
        return if (submitResults.size > 1) submitResults.removeAt(0) else submitResults.first()
    }
    override suspend fun contact(): DataResult<SupportContact> = contactResult
}

private class FakeSession(signedIn: Boolean) : SessionRepository {
    override val state: StateFlow<SessionState> =
        MutableStateFlow(if (signedIn) SessionState.SignedIn("u1", "Asha", "asha@x.org") else SessionState.SignedOut)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
}

private fun config() = AppConfig(
    BuildEnvironment.DEBUG, null, null, null, null, BillingChannelKind.NONE, PushProviderKind.NONE, null, null, versionName = "1.4.0",
)

class HelpSupportViewModelTest {
    @get:Rule val mainDispatcherRule = MainDispatcherRule()

    private fun model(support: FakeSupport = FakeSupport(), signedIn: Boolean = true, saved: SavedStateHandle = SavedStateHandle()) =
        HelpSupportViewModel(support, FakeSession(signedIn), config(), saved)

    @Test fun loadsServerTopicsAndAddressesWithNullAsNotConfigured() {
        val vm = model()
        val contact = (vm.state.value.contact as UiState.Content).data
        assertEquals("help@rova.example", contact.supportEmail)
        assertNull(contact.travelAgencyEmail)
        assertEquals(2, vm.state.value.topics.size)
        assertEquals("1.4.0", vm.state.value.versionName)
    }

    @Test fun searchFiltersTopicsLocally() {
        val vm = model()
        vm.onQueryChange("crowds")
        assertEquals(listOf("How are crowds estimated?"), vm.state.value.topics)
    }

    @Test fun contactFailureIsAnHonestState() {
        val vm = model(FakeSupport(contactResult = DataResult.Failure(RovaError.Offline)))
        assertTrue(vm.state.value.contact is UiState.Offline)
        assertTrue(vm.state.value.topics.isEmpty())
    }

    @Test fun invalidFormShowsErrorsAndSendsNothing() {
        val support = FakeSupport()
        val vm = model(support)
        vm.onSubjectChange("Hi")
        vm.onMessageChange("short")
        vm.submit()
        assertEquals(setOf(SupportFormError.SUBJECT, SupportFormError.MESSAGE), vm.state.value.formErrors)
        assertTrue(support.submitted.isEmpty())
    }

    @Test fun signedOutUsersMustGiveAnEmail() {
        val support = FakeSupport()
        val vm = model(support, signedIn = false)
        vm.onSubjectChange("Map download")
        vm.onMessageChange("The South Goa map stops at 40 percent.")
        vm.submit()
        assertEquals(setOf(SupportFormError.EMAIL), vm.state.value.formErrors)
        vm.onEmailChange("traveller@example.org")
        vm.submit()
        assertEquals("traveller@example.org", support.submitted.single().first.contactEmail)
    }

    @Test fun submitSendsTrimmedFieldsWithVersionAndResetsTheForm() {
        val support = FakeSupport()
        val vm = model(support)
        vm.onCategoryChange(SupportCategory.MAPS)
        vm.onSubjectChange("  Map download ")
        vm.onMessageChange(" The South Goa map stops at 40 percent. ")
        vm.submit()
        val (request, key) = support.submitted.single()
        assertEquals("Map download", request.subject)
        assertEquals("The South Goa map stops at 40 percent.", request.message)
        assertEquals(SupportCategory.MAPS, request.category)
        assertEquals("1.4.0", request.appVersion)
        assertNull(request.contactEmail)
        assertTrue(!key.isNullOrBlank())
        assertEquals(SubmitResult.SENT, vm.state.value.result)
        assertEquals("t-1", vm.state.value.ticketId)
        assertEquals("", vm.state.value.form.subject)
    }

    @Test fun retryOfTheSameDraftReusesTheIdempotencyKeyAndAnEditGetsANewOne() {
        val support = FakeSupport(submitResults = mutableListOf(DataResult.Failure(RovaError.Offline), DataResult.Failure(RovaError.Offline)))
        val vm = model(support)
        vm.onSubjectChange("Map download")
        vm.onMessageChange("The South Goa map stops at 40 percent.")
        vm.submit()
        assertEquals(SubmitResult.OFFLINE, vm.state.value.result)
        vm.submit()
        assertEquals(support.submitted[0].second, support.submitted[1].second)
        vm.onMessageChange("The South Goa map stops at 50 percent.")
        vm.submit()
        assertNotEquals(support.submitted[1].second, support.submitted[2].second)
    }

    @Test fun rateLimitedIsReported() {
        val vm = model(FakeSupport(submitResults = mutableListOf(DataResult.Failure(RovaError.RateLimited(60)))))
        vm.onSubjectChange("Map download")
        vm.onMessageChange("The South Goa map stops at 40 percent.")
        vm.submit()
        assertEquals(SubmitResult.RATE_LIMITED, vm.state.value.result)
    }

    @Test fun draftSurvivesProcessDeath() {
        val saved = SavedStateHandle(mapOf(HelpSupportViewModel.KEY_SUBJECT to "Saved subject"))
        assertEquals("Saved subject", model(saved = saved).state.value.form.subject)
    }
}
