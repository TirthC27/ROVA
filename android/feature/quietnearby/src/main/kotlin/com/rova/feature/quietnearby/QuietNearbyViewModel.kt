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
import com.rova.core.data.repository.RefreshPolicy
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
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Job
import kotlinx.coroutines.async
import kotlinx.coroutines.awaitAll
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.last
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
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
    /** Shown only with its credit (CC-20); otherwise use an illustrated category thumbnail. */
    val photo: Photo?,
    val category: String? = null,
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

enum class QuietNearbyMessage { WISHLIST_FAILED, ALERT_CONSENT_REQUIRED, ALERT_FAILED, NO_NAVIGATION_APP, REFRESH_FAILED }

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
    private var loadToken = 0L
    /** Area of the content on screen. */
    private var shownArea: AreaSelection? = null
    private var alertsJob: Job? = null

    /** Set after the first load that reached Quiet Nearby: later automatic reloads are cache-only. */
    private var hasLoaded = false

    init {
        viewModelScope.launch {
            preferences.areaSelection.distinctUntilChanged().collect {
                load(RefreshPolicy.IfStale, chosen = it, fetch = if (hasLoaded) CrowdFetch.CACHE else CrowdFetch.DEMAND)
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

    fun retry() = load(RefreshPolicy.Always)

    /** Pull to refresh and reconnect. A call during a refresh joins it. */
    fun refresh() {
        if (_state.value.isRefreshing) return
        load(RefreshPolicy.Always, refreshing = true)
    }

    /** [fetch] applies to the hero only. Prefetched carousel pages are always cache-only. */
    private fun load(
        policy: RefreshPolicy,
        refreshing: Boolean = false,
        chosen: AreaSelection? = null,
        fetch: CrowdFetch = CrowdFetch.DEMAND,
    ) {
        val token = ++loadToken
        loadJob?.cancel()
        _state.update {
            if (refreshing) it.copy(isRefreshing = true)
            else it.copy(
                content = if (it.content is UiState.Content) it.content else UiState.Loading,
                areaRequired = false,
                isRefreshing = false,
            )
        }
        loadJob = viewModelScope.launch {
            try {
                runLoad(token, policy, refreshing, chosen ?: preferences.areaSelection.first(), fetch)
            } finally {
                // A superseded load leaves the newer one's indicator alone.
                if (token == loadToken) _state.update { it.copy(isRefreshing = false) }
            }
        }
    }

    private suspend fun runLoad(token: Long, policy: RefreshPolicy, refreshing: Boolean, selection: AreaSelection, fetch: CrowdFetch) {
        // Background-safe: content of this selection that is on screen survives a failed refresh.
        val keepsContent = refreshing && _state.value.content.shownData() != null &&
            when (val shown = shownArea) {
                is AreaSelection.DeviceLocation -> selection == AreaSelection.None
                else -> shown == selection
            }
        val area = if (selection == AreaSelection.None) deviceArea() else selection
        if (area == null) {
            publish(token) {
                if (keepsContent) it.copy(message = QuietNearbyMessage.REFRESH_FAILED)
                else it.copy(areaRequired = true, content = UiState.Loading)
            }
            return
        }
        val simulated = area is AreaSelection.DeviceLocation &&
            demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)

        val sourced = explore.observeExplore(area, policy).last()
        val feedResult = sourced.result
        if (feedResult is DataResult.Failure) {
            val error = feedResult.error
            publish(token) { current ->
                when {
                    keepsContent && !error.removesContent() && error != RovaError.Offline ->
                        current.copy(message = QuietNearbyMessage.REFRESH_FAILED)
                    error.isLocationRequired() -> current.copy(areaRequired = true)
                    else -> current.copy(content = failureState(current.content, error))
                }
            }
            return
        }
        // A saved copy served because the refresh failed is no newer than the screen, and it has no
        // device distances (ADR-A271): keep what is shown.
        if (keepsContent && sourced.refreshError != null) {
            publish(token) { it.copy(message = QuietNearbyMessage.REFRESH_FAILED) }
            return
        }
        val feed = (feedResult as DataResult.Success).data
        val nearby = feed.nearbyFavouriteItems()
        // The reference hero is a photo card: prefer the top-ranked favourite with a credited
        // photo, otherwise the top favourite (shown with the honest "photo unavailable" state).
        val hero = nearby.firstOrNull { it.coverPhoto?.hasCredit() == true } ?: nearby.firstOrNull()
        val quiet = crowd.quietNearby(area, hero?.id, fetch)
        if (quiet is DataResult.Success) hasLoaded = true
        if (token != loadToken) return

        // A refresh keeps the pages and credited photos already on screen until replacements arrive.
        val previous = if (keepsContent) _state.value.content.shownData() else null
        val known = previous?.creditedPhotos().orEmpty() + nearby.mapNotNull { place ->
            place.coverPhoto?.takeIf { it.hasCredit() }?.let { place.id to it }
        }
        val built = buildContent(
            areaName = feed.place?.name ?: (area as? AreaSelection.Manual)?.area?.name ?: feed.area?.name,
            simulated = simulated,
            hero = hero,
            favourites = nearby.filter { it.id != hero?.id },
            quiet = quiet,
            feedAttributions = feed.attributions,
        ).withKnownPhotos(known)
        // The first page follows the same rule as the others: a failed lookup keeps what the refresh
        // already had for this place, unless the data is gone. Kept levels still expire on screen.
        val heldHero = hero?.takeIf { quiet is DataResult.Failure && !quiet.error.removesContent() }
            ?.let { previous?.pagesFor(listOf(it))?.get(it.id) }
        val firstPage = if (heldHero == null) built else built.copy(
            alternatives = heldHero.alternatives,
            alternativesStatus = heldHero.alternativesStatus,
        )
        val content = firstPage.copy(pages = previous?.pagesFor(firstPage.carousel().drop(1)).orEmpty())
        shownArea = area
        _state.update {
            it.copy(
                content = if (content.hero == null && content.alternatives.isEmpty()) UiState.Empty
                else UiState.Content(content, feedResult.freshness),
                areaRequired = false,
                isRefreshing = false,
                message = if (heldHero != null) QuietNearbyMessage.REFRESH_FAILED else it.message,
            )
        }

        coroutineScope {
            // One lookup per distinct place, shared by all pages and cancelled with this load.
            val lookups = mutableMapOf<EntityId, Deferred<Photo?>>()
            val limit = Semaphore(MAX_PHOTO_LOOKUPS)
            suspend fun withPhotos(page: QuietNearbyContent): QuietNearbyContent {
                val pending = page.alternatives.filter { it.photo == null }
                    .associate { item -> item.id to lookups.getOrPut(item.id) { async { creditedPhoto(item.id, limit) } } }
                return page.copy(alternatives = page.alternatives.map { it.copy(photo = it.photo ?: pending[it.id]?.await()) })
            }

            val first = withPhotos(content)
            publishPage(token, first)
            val others = first.carousel().drop(1).map { place ->
                async {
                    val result = crowd.quietNearby(area, place.id, CrowdFetch.CACHE)
                    // A failed page keeps what a refresh already had, unless the data is gone.
                    if (result is DataResult.Failure && !result.error.removesContent() && place.id in content.pages) {
                        null
                    } else {
                        withPhotos(
                            buildContent(
                                areaName = first.areaName,
                                simulated = simulated,
                                hero = place,
                                favourites = nearby.filter { it.id != place.id },
                                quiet = result,
                                feedAttributions = feed.attributions,
                            ).withKnownPhotos(known),
                        )
                    }
                }
            }.awaitAll()
            publish(token) { current ->
                val shown = current.content as? UiState.Content ?: return@publish current
                val pages = others.filterNotNull().associateBy { checkNotNull(it.hero).id }
                current.copy(
                    content = shown.copy(data = shown.data.copy(pages = shown.data.pages + pages)),
                    message = if (null in others) QuietNearbyMessage.REFRESH_FAILED else current.message,
                )
            }
        }
    }

    /** Applies [change] only while the load tagged [token] is the current one. */
    private inline fun publish(token: Long, change: (QuietNearbyUiState) -> QuietNearbyUiState) {
        if (token == loadToken) _state.update(change)
    }

    private suspend fun deviceArea(): AreaSelection? = when (val fix = location.currentLocation()) {
        is LocationFix.Available -> AreaSelection.DeviceLocation(fix.coordinates, fix.accuracyMeters)
        else -> null
    }

    /**
     * Alternatives carry a bare `primary_photo_url` without attribution (CC-20). A credited photo
     * comes from data the app already has, else from the destination detail; without one the card
     * keeps `PhotoUnavailable`.
     */
    private suspend fun creditedPhoto(id: EntityId, limit: Semaphore): Photo? =
        destinations.cachedPhoto(id)?.takeIf { it.hasCredit() } ?: limit.withPermit {
            val detail = destinations.observeDestination(id).first()
            (detail as? DataResult.Success)?.data?.let { d ->
                (listOfNotNull(d.primaryPhoto) + d.photos).firstOrNull { it.hasCredit() }
            }
        }

    private fun publishPage(token: Long, page: QuietNearbyContent) {
        val id = page.hero?.id ?: return
        publish(token) { current ->
            val data = (current.content as? UiState.Content)?.data ?: return@publish current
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
        const val MAX_ALTERNATIVES = 10
        const val MAX_PHOTO_LOOKUPS = 3
    }
}

private fun RovaError.isLocationRequired(): Boolean =
    this is RovaError.Validation && code == QuietNearbyViewModel.LOCATION_REQUIRED

internal fun QuietNearbyContent.carousel(): List<DestinationSummary> =
    (listOfNotNull(hero) + favourites.filter { it.coverPhoto?.hasCredit() == true }).distinctBy { it.id }.take(3)

/** Credited photos already shown on any page, by destination. */
private fun QuietNearbyContent.creditedPhotos(): Map<EntityId, Photo> =
    (listOf(this) + pages.values).flatMap { it.alternatives }
        .mapNotNull { item -> item.photo?.takeIf { it.hasCredit() }?.let { item.id to it } }
        .toMap()

private fun QuietNearbyContent.withKnownPhotos(known: Map<EntityId, Photo>): QuietNearbyContent =
    copy(alternatives = alternatives.map { it.copy(photo = it.photo ?: known[it.id]) })

/** The content already held for [heroes], including a former first page; other pages are dropped. */
private fun QuietNearbyContent.pagesFor(heroes: List<DestinationSummary>): Map<EntityId, QuietNearbyContent> {
    val held = pages + listOfNotNull(hero?.let { it.id to copy(pages = emptyMap()) })
    return heroes.mapNotNull { place -> held[place.id]?.let { place.id to it } }.toMap()
}

private fun <T> UiState<T>.shownData(): T? = when (this) {
    is UiState.Content -> data
    is UiState.Offline -> cached
    else -> null
}

/** Deleted or no longer authorized data is never kept on screen. */
private fun RovaError.removesContent(): Boolean =
    this == RovaError.NotFound || this is RovaError.Forbidden || this == RovaError.SessionExpired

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
        category = destination.category,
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
