package com.rova.feature.localawareness

import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Consent
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.Coordinates
import com.rova.core.model.DataExport
import com.rova.core.model.EntityId
import com.rova.core.model.LocalAwarenessCategory
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.model.LocalAwarenessTipFeed
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.model.VoteValue
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import java.time.Instant
import java.time.temporal.ChronoUnit

internal val GOA = Coordinates(15.0, 74.0)
internal val CATEGORIES = listOf(
    LocalAwarenessCategory(LocalAwarenessCategoryCode.TRANSPORT, "Transport"),
    LocalAwarenessCategory(LocalAwarenessCategoryCode.EXPENSES, "Expenses"),
    LocalAwarenessCategory(LocalAwarenessCategoryCode.FOOD, "Food"),
)

internal fun tip(
    id: String,
    mine: Boolean = false,
    votes: TipVotes = TipVotes(2, 1, null),
    validUntil: Instant = Instant.now().plus(10, ChronoUnit.DAYS),
) = LocalAwarenessTip(
    id = id,
    category = CATEGORIES[0],
    title = "Tip $id",
    body = "Body $id",
    locationLabel = "Margao station",
    location = GOA,
    place = null,
    destinationId = null,
    photoUrl = null,
    authorDisplayName = "Asha",
    locationVerified = true,
    votes = votes,
    createdAt = Instant.now().minus(2, ChronoUnit.HOURS),
    validUntil = validUntil,
    isMine = mine,
)

internal fun manualArea(id: String = "place-1", name: String = "Kushavati") =
    AreaSelection.Manual(Area(id, name, null, GOA, null))

internal class FakeLocalAwareness : LocalAwarenessRepository {
    val feedCalls = mutableListOf<Triple<AreaSelection, Set<LocalAwarenessCategoryCode>, String?>>()
    var pages: MutableMap<String?, DataResult<LocalAwarenessTipFeed>> = mutableMapOf()
    val tips = mutableMapOf<EntityId, LocalAwarenessTip>()
    var voteResult: DataResult<TipVotes>? = null
    val voteCalls = mutableListOf<String>()
    var flagResult: DataResult<Unit> = DataResult.Success(Unit)
    val flags = mutableListOf<Pair<EntityId, TipFlagReason>>()
    var deleteResult: DataResult<Unit> = DataResult.Success(Unit)
    val deleted = mutableListOf<EntityId>()
    var postResult: DataResult<LocalAwarenessTip> = DataResult.Success(tip("new", mine = true))
    val posts = mutableListOf<Pair<LocalAwarenessTipDraft, String?>>()

    fun page(items: List<LocalAwarenessTip>, next: String? = null, cursor: String? = null) {
        pages[cursor] = DataResult.Success(LocalAwarenessTipFeed(CATEGORIES, items, next, "community_reports"))
        items.forEach { tips[it.id] = it }
    }

    override suspend fun feed(area: AreaSelection, categories: Set<LocalAwarenessCategoryCode>, cursor: String?): DataResult<LocalAwarenessTipFeed> {
        feedCalls += Triple(area, categories, cursor)
        return pages[cursor] ?: DataResult.Failure(RovaError.NotFound)
    }

    override suspend fun tip(id: EntityId): DataResult<LocalAwarenessTip> =
        tips[id]?.let { DataResult.Success(it) } ?: DataResult.Failure(RovaError.NotFound)

    override suspend fun post(draft: LocalAwarenessTipDraft, idempotencyKey: String?): DataResult<LocalAwarenessTip> {
        posts += draft to idempotencyKey
        return postResult
    }

    override suspend fun vote(tipId: EntityId, value: VoteValue): DataResult<TipVotes> {
        voteCalls += "vote:$tipId:$value"
        return voteResult ?: DataResult.Success(TipVotes(if (value == VoteValue.UP) 3 else 2, if (value == VoteValue.DOWN) 2 else 1, value))
    }

    override suspend fun removeVote(tipId: EntityId): DataResult<TipVotes> {
        voteCalls += "remove:$tipId"
        return voteResult ?: DataResult.Success(TipVotes(2, 1, null))
    }

    override suspend fun flag(tipId: EntityId, reason: TipFlagReason): DataResult<Unit> {
        flags += tipId to reason
        return flagResult
    }

    override suspend fun delete(tipId: EntityId): DataResult<Unit> {
        deleted += tipId
        if (deleteResult is DataResult.Success) tips.remove(tipId)
        return deleteResult
    }
}

internal class FakePreferences(initial: AreaSelection) : UserPreferencesRepository {
    override val areaSelection = MutableStateFlow(initial)
    override val preferences: Flow<UserPreferences> = emptyFlow()
    override val onboarding: Flow<OnboardingProgress> = emptyFlow()
    override suspend fun setVisualTheme(theme: VisualTheme) = Unit
    override suspend fun setAppearance(appearance: Appearance) = Unit
    override suspend fun setCrowdContributionConsent(granted: Boolean) = Unit
    override suspend fun setManualArea(area: Area?) = Unit
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() = Unit
    override suspend fun clearAll() = Unit
}

internal class FakeLocation(var fix: LocationFix = LocationFix.Available(GOA, 20f, 0L)) : LocationProvider {
    var calls = 0
    override suspend fun currentLocation(timeoutMillis: Long): LocationFix {
        calls++
        return fix
    }
    override fun locationUpdates(intervalMillis: Long): Flow<LocationFix> = emptyFlow()
}

internal class FakeSession(signedIn: Boolean) : SessionRepository {
    override val state: MutableStateFlow<SessionState> =
        MutableStateFlow(if (signedIn) SessionState.SignedIn("u1", "Asha", null) else SessionState.SignedOut)
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotConfigured("google"))
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.NotConfigured("demo"))
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit)
    override suspend fun onAccountDeleted() = Unit
}

internal class FakeProfiles(consent: Boolean) : ProfileRepository {
    val profile = MutableStateFlow<UserProfile?>(profileWith(consent))
    val consentCalls = mutableListOf<Triple<ConsentPurpose, Boolean, String>>()
    var consentResult: DataResult<UserProfile>? = null

    private fun profileWith(granted: Boolean) = UserProfile(
        id = "u1",
        displayName = "Asha",
        email = null,
        photoUrl = null,
        createdAt = null,
        consents = listOf(Consent(ConsentPurpose.COMMUNITY_SHARING, granted, null, null)),
    )

    override fun observeProfile(): Flow<UserProfile?> = profile
    override suspend fun refreshProfile(): DataResult<UserProfile> = profile.value?.let { DataResult.Success(it) } ?: DataResult.Failure(RovaError.NotFound)
    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> = DataResult.Failure(RovaError.NotFound)
    override suspend fun completeOnboarding(): DataResult<UserProfile> = DataResult.Failure(RovaError.NotFound)
    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> = DataResult.Failure(RovaError.NotConfigured("profile_photo_upload"))
    override suspend fun accountPreferences(): DataResult<AccountPreferences> = DataResult.Failure(RovaError.NotFound)
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> = DataResult.Success(preferences)
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> {
        consentCalls += Triple(purpose, granted, policyVersion)
        consentResult?.let { return it }
        val updated = profileWith(granted)
        profile.value = updated
        return DataResult.Success(updated)
    }
    override suspend fun exportData(): DataResult<DataExport> = DataResult.Failure(RovaError.NotFound)
    override suspend fun deleteAccount(): DataResult<AccountDeletion> = DataResult.Failure(RovaError.NotFound)
}

internal class FakeDemoControls(simulated: Boolean) : DemoControls {
    override val simulatedLocationEnabled: StateFlow<Boolean> = MutableStateFlow(simulated)
    override suspend fun setSimulatedLocationEnabled(enabled: Boolean) = Unit
    override suspend fun resetDemoData() = Unit
    override val datasetLabel: String = "Goa demo dataset"
}
