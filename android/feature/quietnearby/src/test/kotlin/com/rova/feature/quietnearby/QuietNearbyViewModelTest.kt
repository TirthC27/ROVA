package com.rova.feature.quietnearby

import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.location.LocationFix
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdFetch
import com.rova.core.model.CrowdLevel
import com.rova.core.model.QuietAlternative
import com.rova.core.model.QuietNearbyAvailability
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.QuietReason
import com.rova.core.model.QuietReasonCode
import com.rova.core.model.QuietVerification
import com.rova.core.session.SessionState
import com.rova.core.testing.MainDispatcherRule
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.NonCancellable
import kotlinx.coroutines.delay
import kotlinx.coroutines.test.advanceTimeBy
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.withContext
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import java.util.Optional

class QuietNearbyViewModelTest {
    @get:Rule val main = MainDispatcherRule()

    private val explore = FakeExplore()
    private val crowd = FakeCrowd()
    private val destinations = FakeDestinations()
    private val wishlist = FakeWishlist()
    private val prefs = FakePrefs()
    private val location = FakeLocation()
    private val session = FakeSession()
    private var demo: Optional<DemoControls> = Optional.empty()

    private fun vm() = QuietNearbyViewModel(explore, crowd, destinations, wishlist, prefs, location, session, demo)

    private val palolem = summary("hero", "Palolem Beach", crowd = crowd(CrowdLevel.HIGH))
    private val agonda = summary("fav1", "Agonda Beach", crowd = CrowdCondition.unavailable("fav1", "insufficient_sample"))
    private val manualArea = Area("p-kushavati", "Kushavati", "Goa", Coordinates(15.0, 74.0), null)

    private fun alt(id: String, verification: QuietVerification, crowd: CrowdCondition?, photo: com.rova.core.model.Photo? = bareUrlPhoto) =
        QuietAlternative(
            destination = summary(id, "Place $id", crowd = crowd, photo = photo).copy(distanceMeters = null),
            relativeReductionPercent = null,
            extraTravelMinutes = null,
            verification = verification,
            reasons = listOf(
                QuietReason(QuietReasonCode.LESS_CROWDED, "Less crowded than Palolem Beach right now"),
                QuietReason(QuietReasonCode.NEARBY, "3 km from Palolem Beach"),
            ),
            distanceFromOriginMeters = 3000.0,
        )

    private fun quiet(availability: QuietNearbyAvailability, vararg alternatives: QuietAlternative) = DataResult.Success(
        QuietNearbyResult(
            reference = null, alternatives = alternatives.toList(), insufficientEvidence = availability == QuietNearbyAvailability.UNVERIFIED_ONLY,
            originDestinationId = "hero", originCrowd = crowd(CrowdLevel.MODERATE), availability = availability,
        ),
    )

    @Test
    fun `no saved area and no location fix asks for an area and sends nothing`() = runTest {
        location.fix = LocationFix.PermissionMissing
        val vm = vm()
        assertTrue(vm.state.value.areaRequired)
        assertTrue(explore.requests.isEmpty())
        assertTrue(crowd.quietRequests.isEmpty())
    }

    @Test
    fun `saved area is used before any location fix`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem, agonda))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        assertEquals(0, location.calls)
        assertEquals(AreaSelection.Manual(manualArea), explore.requests.single())
        val content = (vm.state.value.content as UiState.Content).data
        assertEquals("Kushavati", content.areaName)
        assertFalse(content.simulatedLocation)
    }

    @Test
    fun `demo location fix is labelled simulated`() = runTest {
        location.fix = LocationFix.Available(Coordinates(15.0, 74.0), 20f, 0L)
        demo = Optional.of(FakeDemoControls(simulated = true))
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        assertTrue(explore.requests.single() is AreaSelection.DeviceLocation)
        assertTrue((vm.state.value.content as UiState.Content).data.simulatedLocation)
    }

    @Test
    fun `each photo page requests its own alternatives and keeps its own crowd`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem, agonda))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        val content = (vm.state.value.content as UiState.Content).data
        assertEquals("hero", content.hero?.id)
        assertEquals(listOf("fav1"), content.favourites.map { it.id })
        assertEquals(listOf("hero", "fav1"), crowd.quietRequests.map { it.second })
        assertEquals(listOf("hero", "fav1"), content.carousel().map { it.id })
        val second = content.pages.getValue("fav1")
        assertEquals("fav1", second.hero?.id)
        assertEquals(agonda.crowd, second.heroCrowd)
        assertEquals(listOf("hero"), second.favourites.map { it.id })
        // origin_crowd belongs to the hero, so it is the badge value.
        assertEquals(CrowdLevel.MODERATE, content.heroCrowd?.level)
        assertEquals(AlternativesStatus.NONE, content.alternativesStatus)
    }

    @Test
    fun `only the hero demands, and only on first load, refresh and retry`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem, agonda))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        assertEquals(listOf(CrowdFetch.DEMAND, CrowdFetch.CACHE), crowd.quietFetches)
        prefs.area.value = AreaSelection.Manual(manualArea.copy(name = "Elsewhere"))
        assertEquals(listOf(CrowdFetch.CACHE, CrowdFetch.CACHE), crowd.quietFetches.drop(2))
        vm.refresh()
        assertEquals(listOf(CrowdFetch.DEMAND, CrowdFetch.CACHE), crowd.quietFetches.drop(4))
        vm.retry()
        assertEquals(listOf(CrowdFetch.DEMAND, CrowdFetch.CACHE), crowd.quietFetches.drop(6))
    }

    @Test
    fun `expired verified alternatives read as unverified`() {
        listOf(QuietVerification.VERIFIED_QUIETER, QuietVerification.VERIFIED_LOW).forEach { verification ->
            val item = alt("a1", verification, crowd(CrowdLevel.LOW)).toItem(NOW)
            assertEquals(item, item.at(NOW))
            val expired = item.at(NOW.plusSeconds(3600))
            assertEquals(AlternativeLabel.UNVERIFIED, expired.label)
            assertFalse(expired.reasons.any { it.startsWith("Less crowded") })
        }
    }

    @Test
    fun `venue credit combines explore and quiet nearby attributions without duplicates`() = runTest {
        val osm = Attribution("OpenStreetMap", "ODbL 1.0", null, "© OpenStreetMap contributors", null)
        val wiki = Attribution("Wikidata", "CC0 1.0", null, "Wikidata", null)
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem, agonda).copy(attributions = listOf(osm)))
        crowd.quiet = DataResult.Success(
            (quiet(QuietNearbyAvailability.AVAILABLE, alt("a1", QuietVerification.VERIFIED_LOW, crowd(CrowdLevel.LOW))).data)
                .copy(attributions = listOf(osm, wiki)),
        )
        val content = (vm().state.value.content as UiState.Content).data
        assertEquals(listOf(osm, wiki), content.attributions)
        assertEquals(listOf(osm, wiki), content.pages.getValue("fav1").attributions)
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        explore.result = DataResult.Success(feed(palolem, agonda))
        assertEquals(emptyList<Attribution>(), (vm().state.value.content as UiState.Content).data.attributions)
    }

    @Test
    fun `alternatives keep contract verification and never call unverified places less crowded`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(
            QuietNearbyAvailability.AVAILABLE,
            alt("a1", QuietVerification.VERIFIED_QUIETER, crowd(CrowdLevel.LOW)),
            alt("a2", QuietVerification.UNVERIFIED, CrowdCondition.unavailable("a2", "no_recent_data")),
            // verified_low without usable evidence on the alternative is downgraded.
            alt("a3", QuietVerification.VERIFIED_LOW, CrowdCondition.Unavailable),
        )
        val vm = vm()
        val alts = (vm.state.value.content as UiState.Content).data.alternatives
        assertEquals(listOf(AlternativeLabel.QUIETER, AlternativeLabel.UNVERIFIED, AlternativeLabel.UNVERIFIED), alts.map { it.label })
        assertTrue(alts[0].reasons.any { it.startsWith("Less crowded") })
        assertFalse(alts[1].reasons.any { it.startsWith("Less crowded") })
        assertFalse(alts[2].reasons.any { it.startsWith("Less crowded") })
        assertEquals(listOf("3 km from Palolem Beach"), alts[1].reasons)
        // No client distance from the user is invented; only the server's distance from the hero.
        assertNull(alts[0].distanceMeters)
        assertEquals(3000.0, alts[0].distanceFromReferenceMeters!!, 0.0)
    }

    @Test
    fun `bare photo urls without credit are not shown unless the detail has a credited photo`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        destinations.details["a1"] = DataResult.Success(destination("a1", "Place a1", photo = creditedPhoto))
        crowd.quiet = quiet(
            QuietNearbyAvailability.AVAILABLE,
            alt("a1", QuietVerification.VERIFIED_QUIETER, crowd(CrowdLevel.LOW)),
            alt("a2", QuietVerification.VERIFIED_LOW, crowd(CrowdLevel.LOW)),
        )
        val vm = vm()
        val alts = (vm.state.value.content as UiState.Content).data.alternatives
        assertEquals(creditedPhoto, alts[0].photo)
        assertNull(alts[1].photo)
        assertEquals(AlternativeLabel.LOW_NOW, alts[1].label)
    }

    @Test
    fun `unverified only and failed quiet nearby are reported honestly`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.UNVERIFIED_ONLY, alt("a2", QuietVerification.UNVERIFIED, CrowdCondition.Unavailable))
        val vm = vm()
        assertEquals(AlternativesStatus.UNVERIFIED_ONLY, (vm.state.value.content as UiState.Content).data.alternativesStatus)

        crowd.quiet = DataResult.Failure(RovaError.Server(503, null, null, null))
        vm.retry()
        val content = (vm.state.value.content as UiState.Content).data
        assertEquals(AlternativesStatus.UNAVAILABLE, content.alternativesStatus)
        assertEquals("hero", content.hero?.id)
    }

    @Test
    fun `no places and no alternatives is empty, location_required asks for an area`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed())
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        assertEquals(UiState.Empty, vm.state.value.content)

        explore.result = DataResult.Failure(RovaError.Validation(message = null, code = "location_required"))
        vm.retry()
        assertTrue(vm.state.value.areaRequired)
    }

    @Test
    fun `offline keeps cached content and other errors map to state views`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.retry()
        assertEquals("hero", (vm.state.value.content as UiState.Offline).cached?.hero?.id)
        explore.result = DataResult.Failure(RovaError.NotConfigured("api"))
        vm.retry()
        assertEquals(UiState.NotConfigured("api"), vm.state.value.content)
    }

    @Test
    fun `crowd alert is hidden when signed out and needs crowd_alerts consent`() = runTest {
        session.state.value = SessionState.SignedOut
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val vm = vm()
        assertEquals(AlertsStatus.HIDDEN, vm.state.value.alertsStatus)
        vm.toggleQuietAlert("hero")
        assertTrue(crowd.subscribeRequests.isEmpty())

        session.state.value = SessionState.SignedIn("u1", null, null)
        assertEquals(AlertsStatus.LOADING, vm.state.value.alertsStatus)
        crowd.alerts.value = DataResult.Success(emptyList())
        assertEquals(AlertsStatus.READY, vm.state.value.alertsStatus)

        crowd.subscribeResult = DataResult.Failure(RovaError.Forbidden("consent_required", "Consent required"))
        vm.toggleQuietAlert("hero")
        assertEquals("hero" to CrowdLevel.LOW, crowd.subscribeRequests.single())
        assertEquals(QuietNearbyMessage.ALERT_CONSENT_REQUIRED, vm.state.value.message)
        assertNull(vm.state.value.quietAlertFor("hero"))
        assertFalse(vm.state.value.alertPending)
    }

    @Test
    fun `crowd alert subscribes with trigger low and unsubscribes the existing one`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        crowd.alerts.value = DataResult.Success(emptyList())
        val vm = vm()
        val sub = CrowdAlertSubscription("s1", "hero", "Palolem Beach", CrowdLevel.LOW, enabled = true)
        crowd.subscribeResult = DataResult.Success(sub)
        vm.toggleQuietAlert("hero")
        assertEquals(sub, vm.state.value.quietAlertFor("hero"))
        vm.toggleQuietAlert("hero")
        assertEquals(listOf("s1"), crowd.unsubscribeRequests)
        assertNull(vm.state.value.quietAlertFor("hero"))
        // Alerts that cannot be listed disable the toggle instead of guessing its state.
        session.state.value = SessionState.SignedOut
        crowd.alerts.value = null
        val vm2 = QuietNearbyViewModel(explore, crowd, destinations, wishlist, prefs, location, FakeSession(), demo)
        assertEquals(AlertsStatus.LOADING, vm2.state.value.alertsStatus)
    }

    @Test
    fun `bookmark is optimistic, rolls back on failure and asks signed-out users to sign in`() = runTest {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem))
        crowd.quiet = quiet(QuietNearbyAvailability.NO_CANDIDATES)
        val gate = CompletableDeferred<DataResult<Unit>>()
        wishlist.next = gate
        val vm = vm()
        vm.toggleWishlist("hero")
        assertTrue(vm.state.value.isSaved("hero"))
        gate.complete(DataResult.Failure(RovaError.Server(500, null, null, null)))
        assertFalse(vm.state.value.isSaved("hero"))
        assertEquals(QuietNearbyMessage.WISHLIST_FAILED, vm.state.value.message)

        session.state.value = SessionState.SignedOut
        vm.toggleWishlist("hero")
        assertTrue(vm.state.value.signInPrompt)
        assertEquals(listOf("add:hero"), wishlist.ops)
    }

    // Three carousel pages with overlapping alternatives (P1-05, M-03).

    private val second = summary("b", "Butterfly Beach")
    private val third = summary("c", "Cola Beach")
    private var alternativesOf = mapOf("hero" to listOf("a1", "a2", "a3", "a4"), "b" to listOf("a1", "a2", "a5"), "c" to listOf("a3", "a5", "a6"))

    private fun quietIds(ids: List<String>) = quiet(
        QuietNearbyAvailability.AVAILABLE,
        *ids.map { alt(it, QuietVerification.UNVERIFIED, CrowdCondition.Unavailable, photo = null) }.toTypedArray(),
    )

    private fun threePages() {
        prefs.area.value = AreaSelection.Manual(manualArea)
        explore.result = DataResult.Success(feed(palolem, second, third))
        crowd.handler = { id -> quietIds(alternativesOf[id].orEmpty()) }
        (1..9).forEach { destinations.details["a$it"] = DataResult.Success(destination("a$it", "Place a$it", photo = creditedPhoto)) }
    }

    private val QuietNearbyViewModel.content get() = (state.value.content as UiState.Content).data
    private fun QuietNearbyContent.ids() = alternatives.map { it.id }

    @Test
    fun `first open looks each distinct place up once with at most three in flight`() = runTest {
        threePages()
        val gate = CompletableDeferred<Unit>()
        destinations.before = { gate.await() }
        val vm = vm()
        assertEquals(3, destinations.inFlight)
        gate.complete(Unit)
        runCurrent()
        assertEquals(3, destinations.maxInFlight)
        assertEquals(listOf("a1", "a2", "a3", "a4", "a5", "a6"), destinations.lookups.sorted())
        // First-open request count: 1 explore read, 3 quiet-nearby, 6 detail lookups.
        assertEquals(1, explore.requests.size)
        assertEquals(3, crowd.quietRequests.size)
        assertEquals(setOf("b", "c"), vm.content.pages.keys)
        assertTrue(vm.content.alternatives.all { it.photo == creditedPhoto })
        assertTrue(vm.content.pages.values.all { page -> page.alternatives.all { it.photo == creditedPhoto } })
    }

    @Test
    fun `a photo the app already has needs no detail lookup`() = runTest {
        threePages()
        (1..6).forEach { destinations.cached["a$it"] = creditedPhoto }
        val vm = vm()
        assertTrue(destinations.lookups.isEmpty())
        assertTrue(vm.content.alternatives.all { it.photo == creditedPhoto })
    }

    @Test
    fun `first load reuses a valid feed while refresh and retry ask the network`() = runTest {
        threePages()
        val vm = vm()
        vm.refresh()
        vm.retry()
        assertEquals(listOf(RefreshPolicy.IfStale, RefreshPolicy.Always, RefreshPolicy.Always), explore.policies)
    }

    @Test
    fun `page one is published before the other pages finish`() = runTest {
        threePages()
        val gate = CompletableDeferred<Unit>()
        destinations.before = { if (it == "a5") gate.await() }
        val vm = vm()
        assertTrue(vm.content.alternatives.all { it.photo == creditedPhoto })
        assertTrue(vm.content.pages.isEmpty())
        gate.complete(Unit)
        runCurrent()
        assertEquals(setOf("b", "c"), vm.content.pages.keys)
    }

    @Test
    fun `a new load cancels outstanding photo lookups`() = runTest {
        threePages()
        destinations.before = { CompletableDeferred<Unit>().await() }
        val vm = vm()
        assertEquals(3, destinations.inFlight)
        destinations.before = null
        vm.retry()
        runCurrent()
        assertEquals(3, destinations.cancelled)
        assertEquals(0, destinations.inFlight)
    }

    @Test
    fun `photo arrival keeps the server order`() = runTest {
        threePages()
        destinations.details.remove("a1")
        val vm = vm()
        assertEquals(listOf("a1", "a2", "a3", "a4"), vm.content.ids())
        assertNull(vm.content.alternatives.first().photo)
    }

    // C2: the indicator follows the refresh.

    @Test
    fun `indicator stays until the refreshed content is published`() = runTest {
        threePages()
        val vm = vm()
        val feedGate = CompletableDeferred<Unit>()
        val quietGate = CompletableDeferred<Unit>()
        explore.before = { feedGate.await() }
        crowd.handler = { id -> quietGate.await(); quietIds(alternativesOf[id].orEmpty()) }
        vm.refresh()
        assertTrue(vm.state.value.isRefreshing)
        assertTrue(vm.state.value.content is UiState.Content)
        feedGate.complete(Unit)
        runCurrent()
        assertTrue(vm.state.value.isRefreshing)
        quietGate.complete(Unit)
        runCurrent()
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `indicator clears after a failed feed or quiet nearby call`() = runTest {
        threePages()
        val vm = vm()
        explore.result = DataResult.Failure(RovaError.Server(500, null, null, null))
        vm.refresh()
        assertFalse(vm.state.value.isRefreshing)

        explore.result = DataResult.Success(feed(palolem, second, third))
        crowd.handler = { DataResult.Failure(RovaError.Server(500, null, null, null)) }
        vm.refresh()
        assertFalse(vm.state.value.isRefreshing)
        // Every page, the first one included, keeps what was on screen.
        assertEquals(listOf("a1", "a2", "a3", "a4"), vm.content.ids())
        assertEquals(AlternativesStatus.AVAILABLE, vm.content.alternativesStatus)
        assertEquals(listOf("a1", "a2", "a5"), vm.content.pages.getValue("b").ids())
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
    }

    @Test
    fun `a cancelled refresh clears the indicator and never clears a newer one`() = runTest {
        threePages()
        val vm = vm()
        val shown = vm.content
        val old = CompletableDeferred<Unit>()
        explore.before = { withContext(NonCancellable) { old.await() } }
        vm.refresh()
        explore.before = { CompletableDeferred<Unit>().await() }
        prefs.area.value = AreaSelection.Manual(manualArea.copy(id = "p-other"))
        runCurrent()
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(shown, vm.content)
        vm.refresh()
        old.complete(Unit)
        runCurrent()
        assertTrue(vm.state.value.isRefreshing)
    }

    @Test
    fun `concurrent refresh requests send one set of requests`() = runTest {
        threePages()
        val vm = vm()
        val gate = CompletableDeferred<Unit>()
        explore.before = { gate.await() }
        repeat(3) { vm.refresh() }
        gate.complete(Unit)
        runCurrent()
        assertEquals(2, explore.requests.size)
        assertEquals(6, crowd.quietRequests.size)
    }

    @Test
    fun `a slow failing refresh keeps the indicator until the failure`() = runTest {
        threePages()
        val vm = vm()
        explore.before = { delay(60_000) }
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.refresh()
        advanceTimeBy(59_999)
        assertTrue(vm.state.value.isRefreshing)
        advanceTimeBy(2)
        assertFalse(vm.state.value.isRefreshing)
        assertEquals("hero", (vm.state.value.content as UiState.Offline).cached?.hero?.id)
    }

    // Background-safe failures (P-02, M-02).

    private fun deviceSelection() {
        threePages()
        prefs.area.value = AreaSelection.None
        location.fix = LocationFix.Available(Coordinates(15.0, 74.0), 20f, 0L)
    }

    @Test
    fun `refresh without a fix keeps the content while retry asks for an area`() = runTest {
        deviceSelection()
        val vm = vm()
        val shown = vm.content
        location.fix = LocationFix.Unavailable
        vm.refresh()
        assertEquals(shown, vm.content)
        assertFalse(vm.state.value.areaRequired)
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
        vm.retry()
        assertTrue(vm.state.value.areaRequired)
    }

    @Test
    fun `refresh failures keep content unless it is gone or offline`() = runTest {
        threePages()
        val vm = vm()
        val shown = vm.content
        explore.result = DataResult.Failure(RovaError.Validation(message = null, code = "location_required"))
        vm.refresh()
        assertEquals(shown, vm.content)
        assertFalse(vm.state.value.areaRequired)
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.refresh()
        assertEquals(shown, (vm.state.value.content as UiState.Offline).cached)
        explore.result = DataResult.Failure(RovaError.NotFound)
        vm.refresh()
        assertFalse(vm.state.value.content is UiState.Content || vm.state.value.content is UiState.Offline)
    }

    @Test
    fun `offline saved content survives a refresh without a fix`() = runTest {
        deviceSelection()
        val vm = vm()
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.retry()
        val offline = vm.state.value.content as UiState.Offline
        location.fix = LocationFix.Unavailable
        vm.refresh()
        assertEquals(offline, vm.state.value.content)
        assertFalse(vm.state.value.areaRequired)
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
    }

    @Test
    fun `saved content after being offline is replaced by a successful refresh`() = runTest {
        threePages()
        val vm = vm()
        explore.result = DataResult.Failure(RovaError.Offline)
        vm.retry()
        assertTrue(vm.state.value.content is UiState.Offline)
        explore.result = DataResult.Success(feed(palolem, second, third))
        alternativesOf = alternativesOf + ("hero" to listOf("a7"))
        vm.refresh()
        assertTrue(vm.state.value.content is UiState.Content)
        assertEquals(listOf("a7"), vm.content.ids())
        assertFalse(vm.state.value.isRefreshing)
        assertNull(vm.state.value.message)
    }

    @Test
    fun `a refresh answered by the saved copy keeps the screen and says so`() = runTest {
        threePages()
        val vm = vm()
        val shown = vm.content
        val requests = crowd.quietRequests.size
        explore.refreshError = RovaError.Offline
        // The saved copy carries no device distances (ADR-A271).
        explore.result = DataResult.Success(feed(palolem.copy(distanceMeters = null), second, third))
        vm.refresh()
        assertEquals(shown, vm.content)
        assertEquals(requests, crowd.quietRequests.size)
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
    }

    @Test
    fun `a first page whose data is gone is not kept`() = runTest {
        threePages()
        val vm = vm()
        crowd.handler = { id ->
            if (id == "hero") DataResult.Failure(RovaError.NotFound) else quietIds(alternativesOf[id].orEmpty())
        }
        vm.refresh()
        assertTrue(vm.content.alternatives.isEmpty())
        assertEquals(AlternativesStatus.UNAVAILABLE, vm.content.alternativesStatus)
    }

    // M-03: refresh with pages on screen.

    @Test
    fun `refresh keeps loaded pages and photos without new lookups`() = runTest {
        threePages()
        val vm = vm()
        vm.toggleWishlist("a1")
        val shown = vm.content
        val lookups = destinations.lookups.size
        val gate = CompletableDeferred<Unit>()
        crowd.handler = { id -> if (id != "hero") gate.await(); quietIds(alternativesOf[id].orEmpty()) }
        vm.refresh()
        assertFalse(vm.state.value.isRefreshing)
        assertEquals(shown, vm.content)
        gate.complete(Unit)
        runCurrent()
        assertEquals(shown, vm.content)
        assertEquals(lookups, destinations.lookups.size)
        assertTrue(vm.state.value.isSaved("a1"))
        assertNull(vm.state.value.message)
    }

    @Test
    fun `a failed later page keeps its previous content and says so`() = runTest {
        threePages()
        val vm = vm()
        vm.toggleWishlist("a1")
        val before = vm.content.pages.getValue("b")
        alternativesOf = alternativesOf + ("c" to listOf("a7"))
        crowd.handler = { id ->
            if (id == "b") DataResult.Failure(RovaError.Offline) else quietIds(alternativesOf[id].orEmpty())
        }
        vm.refresh()
        assertEquals(before, vm.content.pages.getValue("b"))
        assertEquals(listOf("a7"), vm.content.pages.getValue("c").ids())
        assertEquals(QuietNearbyMessage.REFRESH_FAILED, vm.state.value.message)
        assertTrue(vm.state.value.isSaved("a1"))
    }

    @Test
    fun `refresh during pagination finishes with one consistent set of pages`() = runTest {
        threePages()
        val gate = CompletableDeferred<Unit>()
        crowd.handler = { id -> if (id != "hero") gate.await(); quietIds(alternativesOf[id].orEmpty()) }
        val vm = vm()
        assertTrue(vm.content.pages.isEmpty())
        vm.refresh()
        gate.complete(Unit)
        runCurrent()
        assertEquals(setOf("b", "c"), vm.content.pages.keys)
        assertEquals(listOf("a1", "a2", "a3", "a4"), vm.content.ids())
        assertFalse(vm.state.value.isRefreshing)
    }

    @Test
    fun `a late page from an older load is ignored`() = runTest {
        threePages()
        val old = CompletableDeferred<Unit>()
        crowd.handler = { id ->
            if (id != "b") quietIds(alternativesOf[id].orEmpty())
            else withContext(NonCancellable) { old.await(); quietIds(listOf("a9")) }
        }
        val vm = vm()
        crowd.handler = { id -> quietIds(alternativesOf[id].orEmpty()) }
        vm.refresh()
        old.complete(Unit)
        runCurrent()
        assertEquals(listOf("a1", "a2", "a5"), vm.content.pages.getValue("b").ids())
    }

    @Test
    fun `changed recommendations are reconciled in server order`() = runTest {
        threePages()
        val vm = vm()
        val lookups = destinations.lookups.size
        alternativesOf = alternativesOf + ("hero" to listOf("a7", "a3", "a1"))
        vm.refresh()
        assertEquals(listOf("a7", "a3", "a1"), vm.content.ids())
        assertTrue(vm.content.alternatives.all { it.photo == creditedPhoto })
        assertEquals(listOf("a7"), destinations.lookups.drop(lookups))
    }

    @Test
    fun `pages of places that left the carousel are dropped`() = runTest {
        threePages()
        val vm = vm()
        explore.result = DataResult.Success(feed(palolem, second, summary("d", "Dona Paula")))
        alternativesOf = alternativesOf + ("d" to listOf("a8"))
        val gate = CompletableDeferred<Unit>()
        crowd.handler = { id -> if (id != "hero") gate.await(); quietIds(alternativesOf[id].orEmpty()) }
        vm.refresh()
        assertEquals(setOf("b"), vm.content.pages.keys)
        gate.complete(Unit)
        runCurrent()
        assertEquals(setOf("b", "d"), vm.content.pages.keys)
        assertEquals(listOf("a8"), vm.content.pages.getValue("d").ids())
    }

    @Test
    fun `unavailable crowd never yields a level and simulated basis is flagged`() {
        val facts = crowdFacts(CrowdCondition.unavailable("x", "insufficient_sample").copy(level = CrowdLevel.LOW))
        assertNull(facts.level)
        assertNull(facts.confidence)
        assertEquals("insufficient_sample", facts.unavailableReason)
        val sim = crowdFacts(crowd(CrowdLevel.LOW))
        assertEquals(CrowdLevel.LOW, sim.level)
        assertTrue(sim.simulated)
        assertFalse(sim.stale)
        val old = crowdFacts(crowd(CrowdLevel.LOW).copy(validUntil = NOW.minusSeconds(10)))
        assertTrue(old.stale)
        assertNull(old.level)
    }
}
