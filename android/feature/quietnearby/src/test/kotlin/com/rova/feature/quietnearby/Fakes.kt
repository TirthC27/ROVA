package com.rova.feature.quietnearby

import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.Sourced
import com.rova.core.data.repository.RefreshPolicy
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.ExploreRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Attribution
import com.rova.core.model.CommunityBand
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdAlertSubscription
import com.rova.core.model.CrowdBasis
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdFetch
import com.rova.core.model.CrowdForecast
import com.rova.core.model.CrowdHeatCell
import com.rova.core.model.CrowdLevel
import com.rova.core.model.Destination
import com.rova.core.model.DestinationSummary
import com.rova.core.model.EntityId
import com.rova.core.model.Entitlements
import com.rova.core.model.ExploreFeed
import com.rova.core.model.ExploreSection
import com.rova.core.model.ExploreSectionKey
import com.rova.core.model.GeoBounds
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.Page
import com.rova.core.model.Photo
import com.rova.core.model.PlaceRef
import com.rova.core.model.PlusFeature
import com.rova.core.model.PredictionDay
import com.rova.core.model.QuietNearbyResult
import com.rova.core.model.RankingBasis
import com.rova.core.model.SectionAvailability
import com.rova.core.model.SectionAvailabilityStatus
import com.rova.core.model.UserPreferences
import com.rova.core.model.VisualTheme
import com.rova.core.model.WishlistItem
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.CompletableDeferred
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.filterNotNull
import kotlinx.coroutines.flow.flow
import java.time.Instant

internal val NOW: Instant = Instant.now()

internal fun crowd(level: CrowdLevel, basis: CrowdBasis = CrowdBasis.SIMULATED) = CrowdCondition(
    classification = CrowdClassification.ESTIMATED,
    level = level,
    confidence = ConfidenceLevel.MEDIUM,
    occupancyPercent = null,
    asOf = NOW.minusSeconds(300),
    validUntil = NOW.plusSeconds(3600),
    basis = basis,
)

internal val creditedPhoto = Photo(
    url = "https://example.org/p.jpg", width = 10, height = 10, attribution = "Jane Doe, CC BY-SA 4.0",
    license = "CC BY-SA 4.0", altText = null,
    credit = Attribution("Wikimedia Commons", "CC BY-SA 4.0", null, "Jane Doe, CC BY-SA 4.0", null),
)
internal val bareUrlPhoto = Photo(url = "https://example.org/bare.jpg", width = null, height = null, attribution = null, license = null, altText = null)

internal fun summary(id: String, name: String, crowd: CrowdCondition? = CrowdCondition.Unavailable, photo: Photo? = creditedPhoto) = DestinationSummary(
    id = id, name = name, regionName = null, location = Coordinates(15.0, 74.0), coverPhoto = photo, crowd = crowd,
    distanceMeters = 1200.0, travelMinutes = null,
    place = PlaceRef("p-kushavati", "Kushavati", "Goa", "IN", "district"),
)

internal fun feed(vararg items: DestinationSummary) = ExploreFeed(
    area = null, featured = null, nearbyFavourites = emptyList(), discovery = emptyList(),
    localAwarenessPreview = emptyList(), communityFootprintsPreview = null,
    place = PlaceRef("p-kushavati", "Kushavati", "Goa", "IN", "district"),
    sections = listOf(
        ExploreSection(
            ExploreSectionKey.NEARBY_FAVOURITES, "Nearby Favourites", RankingBasis.COMMUNITY_FAVOURITES,
            SectionAvailability(SectionAvailabilityStatus.AVAILABLE, null), items.toList(),
        ),
    ),
)

internal fun destination(id: String, name: String, timezone: String? = null, photo: Photo? = null) = Destination(
    id = id, name = name, regionName = null, description = null, location = null, photos = emptyList(),
    crowd = CrowdCondition.Unavailable, bestTimeText = null, isWishlisted = false, related = emptyList(), updatedAt = null,
    primaryPhoto = photo,
    openingHours = com.rova.core.model.OpeningHours.Unknown.copy(timezone = timezone),
)

internal class FakeExplore : ExploreRepository {
    var result: DataResult<ExploreFeed> = DataResult.Failure(RovaError.NotFound)
    val requests = mutableListOf<AreaSelection>()
    val policies = mutableListOf<RefreshPolicy>()
    /** Runs before a read answers; suspend here to hold the request open. */
    var before: (suspend () -> Unit)? = null
    /** Set to answer like a saved copy served after the network failed. */
    var refreshError: RovaError? = null
    override suspend fun explore(area: AreaSelection): DataResult<ExploreFeed> {
        requests += area
        before?.invoke()
        return result
    }
    override fun observeExplore(area: AreaSelection, refresh: RefreshPolicy): Flow<Sourced<ExploreFeed>> = flow {
        policies += refresh
        emit(Sourced(explore(area), fromCache = false, revalidateAt = null, refreshError = refreshError))
    }
}

internal class FakeCrowd : CrowdRepository {
    var quiet: DataResult<QuietNearbyResult> = DataResult.Failure(RovaError.NotFound)
    val quietRequests = mutableListOf<Pair<AreaSelection, String?>>()
    var forecastResult: DataResult<CrowdForecast> = DataResult.Failure(RovaError.NotFound)
    val forecastRequests = mutableListOf<Pair<String, PredictionDay>>()
    var conditionsResult: DataResult<Map<String, CrowdCondition>> = DataResult.Failure(RovaError.Offline)
    val alerts = MutableStateFlow<DataResult<List<CrowdAlertSubscription>>?>(null)
    var subscribeResult: DataResult<CrowdAlertSubscription> = DataResult.Failure(RovaError.NotFound)
    val subscribeRequests = mutableListOf<Pair<String, CrowdLevel>>()
    var unsubscribeResult: DataResult<Unit> = DataResult.Success(Unit)
    val unsubscribeRequests = mutableListOf<String>()

    override suspend fun conditions(destinationIds: List<String>): DataResult<Map<String, CrowdCondition>> = conditionsResult
    override suspend fun conditionsIn(bounds: GeoBounds): DataResult<Map<String, CrowdCondition>> = DataResult.Failure(RovaError.Offline)
    override suspend fun heatmap(bounds: GeoBounds): DataResult<List<CrowdHeatCell>> = DataResult.Failure(RovaError.Offline)
    /** Per-reference answers (and gates); [quiet] when null. */
    var handler: (suspend (String?) -> DataResult<QuietNearbyResult>)? = null
    val quietFetches = mutableListOf<CrowdFetch>()
    var demandResult: DataResult<CrowdCondition> = DataResult.Failure(RovaError.Offline)
    val demandRequests = mutableListOf<String>()
    var communityResult: DataResult<CommunityBand?> = DataResult.Success(null)
    override suspend fun requestCondition(destinationId: String): DataResult<CrowdCondition> {
        demandRequests += destinationId
        return demandResult
    }
    override suspend fun communityPresence(destinationId: String): DataResult<CommunityBand?> = communityResult
    override suspend fun quietNearby(area: AreaSelection, referenceDestinationId: String?, fetch: CrowdFetch): DataResult<QuietNearbyResult> {
        quietRequests += area to referenceDestinationId
        quietFetches += fetch
        return handler?.invoke(referenceDestinationId) ?: quiet
    }
    override suspend fun forecast(destinationId: String, day: PredictionDay): DataResult<CrowdForecast> {
        forecastRequests += destinationId to day
        return forecastResult
    }
    override fun observeAlertSubscriptions(): Flow<DataResult<List<CrowdAlertSubscription>>> = alerts.filterNotNull()
    override suspend fun subscribeAlert(destinationId: String, threshold: CrowdLevel): DataResult<CrowdAlertSubscription> {
        subscribeRequests += destinationId to threshold
        return subscribeResult
    }
    override suspend fun unsubscribeAlert(subscriptionId: String): DataResult<Unit> {
        unsubscribeRequests += subscriptionId
        return unsubscribeResult
    }
}

internal class FakeDestinations : DestinationRepository {
    val details = mutableMapOf<String, DataResult<Destination>>()
    val cached = mutableMapOf<EntityId, Photo>()
    val lookups = mutableListOf<EntityId>()
    var before: (suspend (EntityId) -> Unit)? = null
    var inFlight = 0
    var maxInFlight = 0
    var cancelled = 0
    override suspend fun cachedPhoto(id: EntityId): Photo? = cached[id]
    override fun observeDestination(id: String): Flow<DataResult<Destination>> = flow {
        lookups += id
        maxInFlight = maxOf(maxInFlight, ++inFlight)
        var answered = false
        try {
            before?.invoke(id)
            answered = true
            emit(details[id] ?: DataResult.Failure(RovaError.NotFound))
        } finally {
            inFlight--
            if (!answered) cancelled++
        }
    }
    override suspend fun refresh(id: String): DataResult<Destination> = details[id] ?: DataResult.Failure(RovaError.NotFound)
    override suspend fun nearby(center: Coordinates, radiusMeters: Int?, categories: Set<String>, cursor: String?): DataResult<Page<DestinationSummary>> =
        DataResult.Failure(RovaError.Offline)
}

internal class FakeWishlist : WishlistRepository {
    val items = MutableStateFlow<List<WishlistItem>>(emptyList())
    var next: CompletableDeferred<DataResult<Unit>> = CompletableDeferred(DataResult.Success(Unit))
    val ops = mutableListOf<String>()
    override fun observeWishlist(): Flow<List<WishlistItem>> = items
    override fun observeIsWishlisted(destinationId: String): Flow<Boolean> = emptyFlow()
    override suspend fun add(destinationId: String): DataResult<Unit> { ops += "add:$destinationId"; return next.await() }
    override suspend fun remove(destinationId: String): DataResult<Unit> { ops += "remove:$destinationId"; return next.await() }
    override suspend fun sync(): DataResult<Unit> = DataResult.Success(Unit)
}

internal class FakePrefs : UserPreferencesRepository {
    val area = MutableStateFlow<AreaSelection>(AreaSelection.None)
    override val preferences: Flow<UserPreferences> = emptyFlow()
    override val onboarding: Flow<OnboardingProgress> = emptyFlow()
    override val areaSelection: Flow<AreaSelection> = area
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) {
        this.area.value = area?.let { AreaSelection.Manual(it) } ?: AreaSelection.None
    }
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}

internal class FakeLocation : LocationProvider {
    var fix: LocationFix = LocationFix.Unavailable
    var calls = 0
    override suspend fun currentLocation(timeoutMillis: Long): LocationFix {
        calls++
        return fix
    }
    override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = emptyFlow()
}

internal class FakeSession(initial: SessionState = SessionState.SignedIn("u1", "Tirth", null)) : SessionRepository {
    override val state = MutableStateFlow(initial)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotFound)
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
}

internal class FakeDemoControls(simulated: Boolean) : DemoControls {
    override val simulatedLocationEnabled: StateFlow<Boolean> = MutableStateFlow(simulated)
    override suspend fun setSimulatedLocationEnabled(enabled: Boolean) = Unit
    override suspend fun resetDemoData() = Unit
    override val datasetLabel: String = "Goa demo dataset"
}

internal class FakeGate(initial: FeatureAccess = FeatureAccess.Locked) : PlusGate {
    val access = MutableStateFlow(initial)
    var refreshCalls = 0
    val requested = mutableListOf<PlusFeature>()
    override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(null)
    override fun access(feature: PlusFeature): Flow<FeatureAccess> {
        requested += feature
        return access
    }
    override suspend fun refresh(): DataResult<Entitlements> {
        refreshCalls++
        return DataResult.Failure(RovaError.Offline)
    }
}
