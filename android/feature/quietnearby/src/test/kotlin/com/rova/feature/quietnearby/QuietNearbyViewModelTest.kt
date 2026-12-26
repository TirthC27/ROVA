package com.rova.feature.quietnearby

import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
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
