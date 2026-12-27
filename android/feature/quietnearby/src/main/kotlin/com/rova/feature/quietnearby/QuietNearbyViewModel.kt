package com.rova.feature.quietnearby

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdFetch
import com.rova.core.model.CrowdLevel
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSectionKey
import com.rova.core.model.Freshness
import com.rova.core.model.Photo
import com.rova.core.model.QuietAlternative
import com.rova.core.model.QuietNearbyAvailability
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.QuietReasonCode
import com.rova.core.model.QuietVerification
import com.rova.core.model.displayState
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.time.Instant
import java.util.Optional
import javax.inject.Inject

/**
 * Label of an alternative, taken from the contract's `verification`. Only [QUIETER] may be called
 * quieter or less crowded; [UNVERIFIED] places are nearby options without current crowd evidence.
 */
enum class AlternativeLabel { QUIETER, LOW_NOW, UNVERIFIED }

data class AlternativeItem(
    val id: EntityId,
    val name: String,
    val label: AlternativeLabel,
    /** Server `reasons[].text` only. "Less crowded" reasons appear only for [AlternativeLabel.QUIETER]. */
    val reasons: List<String>,
    val crowd: CrowdCondition?,
    /** `distance_m`: from the user's permitted location, when the request carried one. */
    val distanceMeters: Double?,
    /** `distance_from_origin_m`: from the reference (hero) place. */
    val distanceFromReferenceMeters: Double?,
    /** Shown only with its credit (CC-20); null renders `PhotoUnavailable`. */
    val photo: Photo?,
    /** The "less crowded" entries of [reasons]; dropped once the evidence expires. */
    val lessCrowdedReasons: Set<String> = emptySet(),
) {
    /** An alternative whose current evidence has expired is shown as unverified, whatever it was. */
    fun at(now: Instant): AlternativeItem =
        if (label == AlternativeLabel.UNVERIFIED || crowd.displayState(now).currentLevel != null) this
        else copy(label = AlternativeLabel.UNVERIFIED, reasons = reasons - lessCrowdedReasons)
}

/** Contract `QuietNearbyResponse.availability`, plus [UNAVAILABLE] when the request failed. */
enum class AlternativesStatus { AVAILABLE, UNVERIFIED_ONLY, NONE, UNAVAILABLE }

data class QuietNearbyContent(
    /** `place.name` from the server, or the manual area name. Never hard-coded. */
    val areaName: String?,
    /** True when the area is the demo build's labelled simulated location fix. */
    val simulatedLocation: Boolean,
    /** Interim hero source (A-INV-12): the first Nearby Favourite. */
    val hero: DestinationSummary?,
    /** `origin_crowd` when it belongs to the hero, otherwise the hero summary's crowd. */
    val heroCrowd: CrowdCondition?,
    val alternatives: List<AlternativeItem>,
    val alternativesStatus: AlternativesStatus,
    val favourites: List<DestinationSummary>,
    val pages: Map<EntityId, QuietNearbyContent> = emptyMap(),
    /**
     * Data sources of what this page shows: the `/explore` feed (hero and favourites) plus the
     * `/quiet-nearby` response (alternatives, contract 0.7.0), duplicates removed. Empty keeps the
     * static OpenStreetMap credit.
     */
    val attributions: List<Attribution> = emptyList(),
)

enum class QuietNearbyMessage { WISHLIST_FAILED, ALERT_CONSENT_REQUIRED, ALERT_FAILED, NO_NAVIGATION_APP }

enum class AlertsStatus { HIDDEN, LOADING, READY, UNAVAILABLE }

data class QuietNearbyUiState(
    val content: UiState<QuietNearbyContent> = UiState.Loading,
    /** No saved area and no location fix: ask the user, never assume a location. */
    val areaRequired: Boolean = false,
    val isRefreshing: Boolean = false,
    val signedIn: Boolean = false,
    val savedIds: Set<EntityId> = emptySet(),
    val wishlistPending: Set<EntityId> = emptySet(),
    /** Crowd alert controls are shown to signed-in users only. */
    val alertsStatus: AlertsStatus = AlertsStatus.HIDDEN,
    val alerts: List<CrowdAlertSubscription> = emptyList(),
    val alertPending: Boolean = false,
    val signInPrompt: Boolean = false,
    val message: QuietNearbyMessage? = null,
) {
    fun isSaved(id: EntityId): Boolean = id in savedIds

    /** The "tell me when it becomes quiet" subscription (`trigger_level = low`) for [destinationId]. */
    fun quietAlertFor(destinationId: EntityId): CrowdAlertSubscription? =
        alerts.firstOrNull { it.destinationId == destinationId && it.threshold == CrowdLevel.LOW }
}

@HiltViewModel
class QuietNearbyViewModel @Inject constructor(
    private val explore: ExploreRepository,
    private val crowd: CrowdRepository,
    private val destinations: DestinationRepository,
    private val wishlist: WishlistRepository,
    private val preferences: UserPreferencesRepository,
    private val location: LocationProvider,
    private val session: SessionRepository,
    private val demoControls: Optional<DemoControls>,
) : ViewModel() {

    private val _state = MutableStateFlow(QuietNearbyUiState())
    val state: StateFlow<QuietNearbyUiState> = _state.asStateFlow()

    private var loadJob: Job? = null
    private var alertsJob: Job? = null

    /** Set after the first load that reached Quiet Nearby: later automatic reloads are cache-only. */
    private var hasLoaded = false

    init {
        viewModelScope.launch {
            preferences.areaSelection.distinctUntilChanged().collect {
                load(it, refreshing = false, fetch = if (hasLoaded) CrowdFetch.CACHE else CrowdFetch.DEMAND)
            }
        }
        viewModelScope.launch {
            wishlist.observeWishlist().map { items -> items.map { it.destination.id }.toSet() }.collect { ids ->
                _state.update { current ->
                    // Keep optimistic values for places whose change is still in flight.
                    val pending = current.wishlistPending
                    val merged = (ids - pending) + (current.savedIds intersect pending)
                    current.copy(savedIds = merged)
                }
            }
        }
        viewModelScope.launch {
            session.state.map { it is SessionState.SignedIn }.distinctUntilChanged().collect { signedIn ->
                _state.update { it.copy(signedIn = signedIn) }
                if (signedIn) observeAlerts() else {
                    alertsJob?.cancel()
                    _state.update { it.copy(alertsStatus = AlertsStatus.HIDDEN, alerts = emptyList()) }
                }
            }
        }
    }

    fun retry() {
        viewModelScope.launch { load(preferences.areaSelection.first(), refreshing = false, fetch = CrowdFetch.DEMAND) }
    }

    fun refresh() {
        viewModelScope.launch { load(preferences.areaSelection.first(), refreshing = true, fetch = CrowdFetch.DEMAND) }
    }

    /** [fetch] applies to the hero only. Prefetched carousel pages are always cache-only. */
    private fun load(selection: AreaSelection, refreshing: Boolean, fetch: CrowdFetch) {
        loadJob?.cancel()
        loadJob = viewModelScope.launch {
            _state.update {
                if (refreshing) it.copy(isRefreshing = true)
                else it.copy(content = if (it.content is UiState.Content) it.content else UiState.Loading, areaRequired = false)
            }
            val area = if (selection == AreaSelection.None) deviceArea() else selection
            if (area == null) {
                _state.update { it.copy(areaRequired = true, isRefreshing = false, content = UiState.Loading) }
                return@launch
            }
            val simulated = area is AreaSelection.DeviceLocation &&
                demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)
            val feedResult = explore.explore(area)
            if (feedResult is DataResult.Failure) {
                val error = feedResult.error
                _state.update { current ->
                    if (error.isLocationRequired()) current.copy(areaRequired = true, isRefreshing = false)
                    else current.copy(content = failureState(current.content, error), isRefreshing = false)
                }
                return@launch
            }
            val feed = (feedResult as DataResult.Success).data
            val nearby = feed.nearbyFavouriteItems()
            // The reference hero is a photo card: prefer the top-ranked favourite with a credited
            // photo, otherwise the top favourite (shown with the honest "photo unavailable" state).
            val hero = nearby.firstOrNull { it.coverPhoto?.hasCredit() == true } ?: nearby.firstOrNull()
            val quiet = crowd.quietNearby(area, hero?.id, fetch)
            if (quiet is DataResult.Success) hasLoaded = true
            val content = buildContent(
                areaName = feed.place?.name ?: (area as? AreaSelection.Manual)?.area?.name ?: feed.area?.name,
                simulated = simulated,
                hero = hero,
                favourites = nearby.filter { it.id != hero?.id },
                quiet = quiet,
                feedAttributions = feed.attributions,
            )
            _state.update {
                it.copy(
                    content = if (content.hero == null && content.alternatives.isEmpty()) UiState.Empty
                    else UiState.Content(content, feedResult.freshness),
                    areaRequired = false,
                    isRefreshing = false,
                )
            }
            val first = withPhotos(content, nearby)
            publishPage(first)
            first.carousel().drop(1).map { place ->
                async {
                    val page = buildContent(
                        areaName = first.areaName,
                        simulated = simulated,
                        hero = place,
                        favourites = nearby.filter { it.id != place.id },
                        quiet = crowd.quietNearby(area, place.id, CrowdFetch.CACHE),
                        feedAttributions = feed.attributions,
                    )
                    publishPage(withPhotos(page, nearby))
                }
            }.awaitAll()
        }
    }

    private suspend fun deviceArea(): AreaSelection? = when (val fix = location.currentLocation()) {
        is LocationFix.Available -> AreaSelection.DeviceLocation(fix.coordinates, fix.accuracyMeters)
        else -> null
    }

    /**
     * Alternatives carry a bare `primary_photo_url` without attribution (CC-20). For the shown
     * alternatives, the destination detail is read to get a credited `primary_photo`; without one
     * the card keeps `PhotoUnavailable`.
     */
    private suspend fun withPhotos(content: QuietNearbyContent, nearby: List<DestinationSummary>): QuietNearbyContent {
        val photos = nearby.associate { it.id to it.coverPhoto?.takeIf { photo -> photo.hasCredit() } }
        val missing = content.alternatives.filter { it.photo == null && photos[it.id] == null }
        val found = kotlinx.coroutines.coroutineScope {
            missing.map { item ->
                async {
                    val detail = destinations.observeDestination(item.id).first()
                    val photo = (detail as? DataResult.Success)?.data?.let { d ->
                        (listOfNotNull(d.primaryPhoto) + d.photos).firstOrNull { it.hasCredit() }
                    }
                    item.id to photo
                }
            }.awaitAll().mapNotNull { (id, photo) -> photo?.let { id to it } }.toMap()
        }
        val enriched = content.alternatives.map { item ->
            item.copy(photo = item.photo ?: photos[item.id] ?: found[item.id])
        }.sortedWith(compareBy({ it.label == AlternativeLabel.UNVERIFIED }, { it.photo == null }))
        // An already quiet origin may have no strictly quieter match. A nearby, currently
        // low favourite is a useful non-comparative option without changing verification.
        val other = if (content.alternativesStatus == AlternativesStatus.UNVERIFIED_ONLY &&
            enriched.none { it.photo != null }) content.favourites.firstOrNull { place ->
            crowdFacts(place.crowd).level == CrowdLevel.LOW && photos[place.id] != null && place.distanceMeters != null
        } else null
        if (other == null) return content.copy(alternatives = enriched)
        val low = AlternativeItem(
            id = other.id, name = other.name, label = AlternativeLabel.LOW_NOW,
            reasons = emptyList(), crowd = other.crowd, distanceMeters = other.distanceMeters,
            distanceFromReferenceMeters = null, photo = photos[other.id],
        )
        return content.copy(alternatives = listOf(low) + enriched.filterNot { it.id == other.id })
    }

    private fun publishPage(page: QuietNearbyContent) {
        val id = page.hero?.id ?: return
        _state.update { current ->
            val data = (current.content as? UiState.Content)?.data ?: return@update current
            val updated = if (data.hero?.id == id) page.copy(pages = data.pages)
                else data.copy(pages = data.pages + (id to page))
            current.copy(content = (current.content as UiState.Content).copy(data = updated))
        }
    }

    /** Optimistic bookmark toggle with rollback. Signed-out users get a sign-in prompt and nothing is sent. */
    fun toggleWishlist(destinationId: EntityId) {
        if (session.state.value !is SessionState.SignedIn) {
            _state.update { it.copy(signInPrompt = true) }
            return
        }
        val current = _state.value
        if (destinationId in current.wishlistPending) return
        val target = !current.isSaved(destinationId)
        _state.update {
            it.copy(
                savedIds = if (target) it.savedIds + destinationId else it.savedIds - destinationId,
                wishlistPending = it.wishlistPending + destinationId,
            )
        }
        viewModelScope.launch {
            val result = if (target) wishlist.add(destinationId) else wishlist.remove(destinationId)
            _state.update {
                when (result) {
                    is DataResult.Success -> it.copy(wishlistPending = it.wishlistPending - destinationId)
                    is DataResult.Failure -> it.copy(
                        savedIds = if (target) it.savedIds - destinationId else it.savedIds + destinationId,
                        wishlistPending = it.wishlistPending - destinationId,
                        message = QuietNearbyMessage.WISHLIST_FAILED,
                        signInPrompt = result.error == RovaError.SessionExpired,
                    )
                }
            }
        }
    }

    private fun observeAlerts() {
        alertsJob?.cancel()
        _state.update { it.copy(alertsStatus = AlertsStatus.LOADING) }
        alertsJob = viewModelScope.launch {
            crowd.observeAlertSubscriptions().collect { result ->
                _state.update {
                    when (result) {
                        is DataResult.Success -> it.copy(alerts = result.data, alertsStatus = AlertsStatus.READY)
                        // Without the current list the toggle could lie about its state: disable it.
                        is DataResult.Failure -> if (it.alertsStatus == AlertsStatus.READY) it else it.copy(alertsStatus = AlertsStatus.UNAVAILABLE)
                    }
                }
            }
        }
    }

    /**
     * Turns the "tell me when it becomes quiet" alert (`trigger_level = low`) on or off. The server
     * requires the `crowd_alerts` consent; a `consent_required` refusal is reported as such.
     */
    fun toggleQuietAlert(destinationId: EntityId) {
        val current = _state.value
        if (!current.signedIn || current.alertsStatus != AlertsStatus.READY || current.alertPending) return
        val existing = current.quietAlertFor(destinationId)
        _state.update { it.copy(alertPending = true) }
        viewModelScope.launch {
            if (existing != null) {
                when (val result = crowd.unsubscribeAlert(existing.id)) {
                    is DataResult.Success -> _state.update { s ->
                        s.copy(alertPending = false, alerts = s.alerts.filterNot { it.id == existing.id })
                    }
                    is DataResult.Failure -> alertFailed(result.error)
                }
            } else {
                when (val result = crowd.subscribeAlert(destinationId, CrowdLevel.LOW)) {
                    is DataResult.Success -> _state.update { s ->
                        s.copy(alertPending = false, alerts = s.alerts.filterNot { it.id == result.data.id } + result.data)
                    }
                    is DataResult.Failure -> alertFailed(result.error)
                }
            }
        }
    }

    private fun alertFailed(error: RovaError) {
        _state.update {
            it.copy(
                alertPending = false,
                message = if (error is RovaError.Forbidden && error.code == CONSENT_REQUIRED) {
                    QuietNearbyMessage.ALERT_CONSENT_REQUIRED
                } else {
                    QuietNearbyMessage.ALERT_FAILED
                },
                signInPrompt = error == RovaError.SessionExpired,
            )
        }
    }

    fun dismissSignInPrompt() = _state.update { it.copy(signInPrompt = false) }
    fun onNoNavigationApp() = _state.update { it.copy(message = QuietNearbyMessage.NO_NAVIGATION_APP) }
    fun messageShown() = _state.update { it.copy(message = null) }

    companion object {
        const val LOCATION_REQUIRED = "location_required"
        const val CONSENT_REQUIRED = "consent_required"
        const val MAX_ALTERNATIVES = 3
    }
}

private fun RovaError.isLocationRequired(): Boolean =
    this is RovaError.Validation && code == QuietNearbyViewModel.LOCATION_REQUIRED

internal fun QuietNearbyContent.carousel(): List<DestinationSummary> =
    (listOfNotNull(hero) + favourites.filter { it.coverPhoto?.hasCredit() == true }).distinctBy { it.id }.take(3)

internal fun ExploreFeed.nearbyFavouriteItems(): List<DestinationSummary> =
    sections.firstOrNull { it.key == ExploreSectionKey.NEARBY_FAVOURITES }?.items ?: nearbyFavourites

internal fun buildContent(
    areaName: String?,
    simulated: Boolean,
    hero: DestinationSummary?,
    favourites: List<DestinationSummary>,
    quiet: DataResult<QuietNearbyResult>,
    feedAttributions: List<Attribution> = emptyList(),
): QuietNearbyContent {
    val result = (quiet as? DataResult.Success)?.data
    val status = when {
        result == null -> if ((quiet as DataResult.Failure).error.isLocationRequired()) AlternativesStatus.NONE else AlternativesStatus.UNAVAILABLE
        else -> when (result.availability) {
            QuietNearbyAvailability.AVAILABLE -> AlternativesStatus.AVAILABLE
            QuietNearbyAvailability.UNVERIFIED_ONLY -> AlternativesStatus.UNVERIFIED_ONLY
            QuietNearbyAvailability.NO_CANDIDATES -> AlternativesStatus.NONE
        }
    }
    val alternatives = result?.alternatives.orEmpty()
        .filter { it.destination.id != hero?.id }
        .take(QuietNearbyViewModel.MAX_ALTERNATIVES)
        .map { it.toItem() }
    val originCrowd = result?.originCrowd?.takeIf { hero != null && result.originDestinationId == hero.id }
    return QuietNearbyContent(
        areaName = areaName,
        simulatedLocation = simulated,
        hero = hero,
        heroCrowd = originCrowd ?: hero?.crowd,
        alternatives = alternatives,
        alternativesStatus = if (alternatives.isEmpty() && status != AlternativesStatus.UNAVAILABLE) AlternativesStatus.NONE else status,
        favourites = favourites,
        attributions = (feedAttributions + result?.attributions.orEmpty()).distinct(),
    )
}

/**
 * Maps an alternative without inventing anything. A verified label also needs usable current
 * evidence on the alternative itself; otherwise it is downgraded to [AlternativeLabel.UNVERIFIED].
 */
internal fun QuietAlternative.toItem(now: Instant = Instant.now()): AlternativeItem {
    val condition = destination.crowd
    val usable = condition.displayState(now).currentLevel != null
    val label = when (verification) {
        QuietVerification.VERIFIED_QUIETER -> if (usable) AlternativeLabel.QUIETER else AlternativeLabel.UNVERIFIED
        QuietVerification.VERIFIED_LOW ->
            if (usable && condition!!.level == CrowdLevel.LOW) AlternativeLabel.LOW_NOW else AlternativeLabel.UNVERIFIED
        QuietVerification.UNVERIFIED -> AlternativeLabel.UNVERIFIED
    }
    val reasonTexts = reasons
        .filter { it.code != QuietReasonCode.LESS_CROWDED || label == AlternativeLabel.QUIETER }
        // The label already says the crowd is not verified, and the card shows the distance itself.
        .filter { it.code != QuietReasonCode.UNVERIFIED_CROWD || label != AlternativeLabel.UNVERIFIED }
        .filter { it.code != QuietReasonCode.NEARBY || destination.distanceMeters == null }
        .map { it.text.trim() }
        .filter { it.isNotEmpty() }
        .distinct()
    return AlternativeItem(
        id = destination.id,
        name = destination.name,
        label = label,
        reasons = reasonTexts,
        crowd = condition,
        distanceMeters = destination.distanceMeters,
        distanceFromReferenceMeters = distanceFromOriginMeters,
        photo = destination.coverPhoto?.takeIf { it.hasCredit() },
        lessCrowdedReasons = reasons.filter { it.code == QuietReasonCode.LESS_CROWDED }.map { it.text.trim() }.toSet(),
    )
}

private fun <T> failureState(previous: UiState<T>, error: RovaError): UiState<T> {
    val cached = (previous as? UiState.Content)?.data ?: (previous as? UiState.Offline)?.cached
    return if (error == RovaError.Offline) {
        UiState.Offline(cached, (previous as? UiState.Content)?.freshness ?: Freshness.Unknown)
    } else {
        error.toUiState()
    }
}
