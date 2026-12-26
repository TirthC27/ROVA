package com.rova.feature.settings

import com.rova.core.common.config.AppConfig
import com.rova.core.common.config.BillingChannelKind
import com.rova.core.common.config.BuildEnvironment
import com.rova.core.common.config.PushProviderKind
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.presence.VenuePresence
import com.rova.core.data.presence.VenuePresenceSetup
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.entitlements.PlusGate
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.Appearance
import com.rova.core.model.Area
import com.rova.core.model.AreaSelection
import com.rova.core.model.Consent
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.EntitlementSource
import com.rova.core.model.Entitlements
import com.rova.core.model.OnboardingProgress
import com.rova.core.model.PlusFeature
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.model.VisualTheme
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.emptyFlow
import kotlinx.coroutines.flow.update
import java.time.Instant

internal class CallLog {
    val calls = mutableListOf<String>()
}

internal fun config(version: String = "1.4.0") = AppConfig(
    environment = BuildEnvironment.DEBUG,
    apiBaseUrl = null,
    googleWebClientId = null,
    mapStyleUrl = null,
    terrainSourceUrl = null,
    billingChannel = BillingChannelKind.NONE,
    pushProvider = PushProviderKind.NONE,
    supportEmail = null,
    agencyContactEmail = null,
    versionName = version,
)

internal fun profile(consents: List<Consent> = emptyList()) = UserProfile("u1", "Asha", "asha@x.org", null, null, consents = consents)

internal class FakePreferences(private val log: CallLog) : UserPreferencesRepository {
    val prefs = MutableStateFlow(UserPreferences(VisualTheme.BEACH, Appearance.SYSTEM, crowdContributionConsent = false))
    override val preferences: Flow<UserPreferences> = prefs
    override val onboarding: Flow<OnboardingProgress> = MutableStateFlow(OnboardingProgress.Initial)
    override val areaSelection: Flow<AreaSelection> = emptyFlow()
    override suspend fun setVisualTheme(theme: VisualTheme) {
        log.calls += "setVisualTheme:$theme"
        prefs.update { it.copy(visualTheme = theme) }
    }
    override suspend fun setAppearance(appearance: Appearance) {
        log.calls += "setAppearance:$appearance"
        prefs.update { it.copy(appearance = appearance) }
    }
    override suspend fun setCrowdContributionConsent(granted: Boolean) {
        log.calls += "localConsent:$granted"
        prefs.update { it.copy(crowdContributionConsent = granted) }
    }
    override suspend fun setManualArea(area: Area?) = Unit
    override suspend fun markIntroCompleted() = Unit
    override suspend fun markNameConfirmed() = Unit
    override suspend fun markThemeChosen() = Unit
    override suspend fun markPermissionsExplained() = Unit
    override suspend fun resetIntro() {
        log.calls += "resetIntro"
    }
    override suspend fun clearAll() = Unit
}

internal class FakeProfiles(
    private val log: CallLog,
    var cached: UserProfile? = profile(),
    var refreshed: DataResult<UserProfile> = DataResult.Success(profile()),
    var syncResult: DataResult<UserPreferences>? = null,
    var consentResult: ((ConsentPurpose, Boolean) -> DataResult<UserProfile>)? = null,
    var exportResult: DataResult<DataExport> = DataResult.Success(DataExport(Instant.EPOCH, "{\"me\":{}}")),
    var deleteResult: DataResult<AccountDeletion> = DataResult.Success(AccountDeletion(null)),
) : ProfileRepository {
    val synced = mutableListOf<UserPreferences>()
    val consents = mutableListOf<Triple<ConsentPurpose, Boolean, String>>()
    override fun observeProfile(): Flow<UserProfile?> = MutableStateFlow(cached)
    override suspend fun refreshProfile(): DataResult<UserProfile> = refreshed
    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> = DataResult.Failure(RovaError.Offline)
    override suspend fun completeOnboarding(): DataResult<UserProfile> = DataResult.Failure(RovaError.Offline)
    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> = DataResult.Failure(RovaError.NotConfigured("photo"))
    override suspend fun accountPreferences(): DataResult<AccountPreferences> = DataResult.Failure(RovaError.Offline)
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> {
        log.calls += "syncPreferences"
        synced += preferences
        return syncResult ?: DataResult.Success(preferences)
    }
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> {
        log.calls += "setConsent:$purpose:$granted"
        consents += Triple(purpose, granted, policyVersion)
        return consentResult?.invoke(purpose, granted)
            ?: DataResult.Success(profile(listOf(Consent(purpose, granted, policyVersion, Instant.EPOCH))))
    }
    override suspend fun exportData(): DataResult<DataExport> = exportResult.also { log.calls += "exportData" }
    override suspend fun deleteAccount(): DataResult<AccountDeletion> = deleteResult.also { log.calls += "deleteAccount" }
}

internal class FakeSession(private val log: CallLog) : SessionRepository {
    override val state: StateFlow<SessionState> = MutableStateFlow(SessionState.SignedIn("u1", "Asha", "asha@x.org"))
    override suspend fun restore() = Unit
    override suspend fun signInWithGoogle(idToken: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun signInWithDemoAccount(accountKey: String): DataResult<SessionState.SignedIn> = DataResult.Failure(RovaError.Offline)
    override suspend fun logout(): DataResult<Unit> = DataResult.Success(Unit).also { log.calls += "logout" }
    override suspend fun onAccountDeleted() {
        log.calls += "onAccountDeleted"
    }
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

internal class FakeDemoControls(private val log: CallLog) : DemoControls {
    private val simulated = MutableStateFlow(true)
    override val simulatedLocationEnabled: StateFlow<Boolean> = simulated
    override suspend fun setSimulatedLocationEnabled(enabled: Boolean) {
        log.calls += "simulated:$enabled"
        simulated.value = enabled
    }
    override suspend fun resetDemoData() {
        log.calls += "resetDemoData"
    }
    override val datasetLabel: String = "Goa demo dataset v1"
}

internal class FakeVenuePresence : VenuePresence {
    override val withdrawalPending = MutableStateFlow(false)
    override suspend fun setup(): DataResult<VenuePresenceSetup> = DataResult.Success(VenuePresenceSetup(null, false))
    override suspend fun authorize(disclosureVersion: String) = setup()
    override fun onAppStart() = Unit
    override fun onAppForeground() = Unit
    override fun onPermissionsChanged() = Unit
    override suspend fun withdraw() = Unit
}
