package com.rova.feature.profile

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.FootprintRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.WishlistRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.EntitlementSource
import com.rova.core.model.Entitlements
import com.rova.core.model.EntityId
import com.rova.core.model.Footprint
import com.rova.core.model.Page
import com.rova.core.model.PlusFeature
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.WishlistItem
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import java.lang.reflect.Proxy
import java.time.Instant

/** Interface stub whose methods fail loudly; fakes delegate to it and override what a test uses. */
internal inline fun <reified T : Any> unused(): T = Proxy.newProxyInstance(T::class.java.classLoader, arrayOf(T::class.java)) { _, method, _ ->
    throw UnsupportedOperationException("Not used in this test: ${method.name}")
} as T

internal fun profile(name: String? = "Asha Kumar", email: String? = "asha.k@gmail.com") =
    UserProfile("u1", name, email, null, null)

internal class FakeProfiles(
    var cached: UserProfile? = profile(),
    var refreshed: DataResult<UserProfile> = DataResult.Success(profile()),
    var updateResult: (String) -> DataResult<UserProfile> = { DataResult.Success(profile(it)) },
) : ProfileRepository {
    val flow = MutableStateFlow(cached)
    val savedNames = mutableListOf<String>()
    override fun observeProfile(): Flow<UserProfile?> = flow
    override suspend fun refreshProfile(): DataResult<UserProfile> = refreshed
    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> {
        savedNames += name
        return updateResult(name)
    }
    override suspend fun completeOnboarding(): DataResult<UserProfile> = DataResult.Failure(RovaError.NotFound)
    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> = DataResult.Failure(RovaError.NotConfigured("profile_photo_upload"))
    override suspend fun accountPreferences(): DataResult<AccountPreferences> = DataResult.Failure(RovaError.Offline)
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> = DataResult.Success(preferences)
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> = DataResult.Failure(RovaError.Offline)
    override suspend fun exportData(): DataResult<DataExport> = DataResult.Failure(RovaError.Offline)
    override suspend fun deleteAccount(): DataResult<AccountDeletion> = DataResult.Failure(RovaError.Offline)
}

internal class FakeWishlist(items: List<WishlistItem> = emptyList()) : WishlistRepository by unused<WishlistRepository>() {
    val flow = MutableStateFlow(items)
    override fun observeWishlist(): Flow<List<WishlistItem>> = flow
    override fun observeIsWishlisted(destinationId: EntityId): Flow<Boolean> = emptyFlow()
}

internal class FakeFootprints(var page: DataResult<Page<Footprint>> = DataResult.Success(Page(emptyList(), null))) :
    FootprintRepository by unused<FootprintRepository>() {
    override suspend fun mine(cursor: String?): DataResult<Page<Footprint>> = page
}

internal class FakePlusGate(plus: Boolean = false) : PlusGate {
    override val entitlements: StateFlow<Entitlements?> = MutableStateFlow(
        Entitlements(
            features = if (plus) setOf(PlusFeature.entries.first()) else emptySet(),
            source = if (plus) EntitlementSource.SUBSCRIPTION else EntitlementSource.NONE,
            expiresAt = null,
            offlineValidUntil = null,
            fetchedAt = Instant.EPOCH,
        ),
    )
    override fun access(feature: PlusFeature): Flow<FeatureAccess> = emptyFlow()
    override suspend fun refresh(): DataResult<Entitlements> = DataResult.Failure(RovaError.Offline)
}

internal class FakeSession(initial: SessionState = SessionState.SignedIn("u1", "Asha Kumar", "asha.k@gmail.com")) : SessionRepository {
    val mutable = MutableStateFlow(initial)
    override val state: StateFlow<SessionState> = mutable
    var logouts = 0
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun logout(): DataResult<Unit> {
        logouts++
        mutable.value = SessionState.SignedOut
        return DataResult.Success(Unit)
    }
    override suspend fun onAccountDeleted() = Unit
}
