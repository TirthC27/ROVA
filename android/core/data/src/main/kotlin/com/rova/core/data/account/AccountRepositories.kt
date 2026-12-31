package com.rova.core.data.account

import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.cache.CacheKeys
import com.rova.core.data.cache.CachedReads
import com.rova.core.data.cache.mapSafely
import com.rova.core.data.discovery.DeviceAreaMemo
import com.rova.core.data.presence.ConsentWithdrawals
import com.rova.core.data.presence.VenuePresence
import com.rova.core.network.dto.LocationAuthorizationUpdateDto
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.SupportRepository
import com.rova.core.datastore.RovaPreferencesDataSource
import com.rova.core.model.AccountDeletion
import com.rova.core.model.AccountPreferences
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.DataExport
import com.rova.core.model.SupportContact
import com.rova.core.model.SupportRequest
import com.rova.core.model.SupportTicket
import com.rova.core.model.UserPreferences
import com.rova.core.model.UserProfile
import com.rova.core.network.call.ApiErrorCodes
import com.rova.core.network.call.safeApiCall
import com.rova.core.network.dto.ContactInfoDto
import com.rova.core.network.dto.DeleteAccountRequestDto
import com.rova.core.network.dto.MeDto
import com.rova.core.network.dto.MeUpdateDto
import com.rova.core.network.dto.PreferencesDto
import com.rova.core.network.mapper.consentUpdate
import com.rova.core.network.mapper.displayNameUpdate
import com.rova.core.network.mapper.onboardingCompletedUpdate
import com.rova.core.network.mapper.toDomain
import com.rova.core.network.mapper.toDto
import com.rova.core.network.mapper.toPreferencesUpdate
import com.rova.core.network.mapper.toUserPreferences
import com.rova.core.network.service.ProfileService
import com.rova.core.network.service.SupportService
import dagger.Lazy
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.distinctUntilChanged
import kotlinx.coroutines.flow.map
import javax.inject.Inject
import javax.inject.Singleton

/** Validation failure returned without a request. */
internal fun invalidInput(field: String, message: String): DataResult.Failure = DataResult.Failure(
    RovaError.Validation(message = message, fieldErrors = mapOf(field to message), code = ApiErrorCodes.VALIDATION_FAILED),
)

/** Contract `Idempotency-Key`: 8..128 printable ASCII characters (API_ROUTES.md). Null lets the client generate one. */
internal fun invalidIdempotencyKey(key: String?): DataResult.Failure? =
    if (key == null || IDEMPOTENCY_KEY.matches(key)) null else invalidInput("Idempotency-Key", "Idempotency key must be 8 to 128 ASCII characters.")

private val IDEMPOTENCY_KEY = Regex("^[\\x21-\\x7E]{8,128}$")

/**
 * `/me` and friends (ADR-A279). [observeProfile] reads the cached `/me` (`profile/me`); every call
 * that returns `Me` refreshes that copy. Exports are never cached. Account deletion only drops
 * the profile copy: the full wipe is `DataCleanup.onAccountDeleted`, run by the session hook.
 */
@Singleton
internal class NetworkProfileRepository @Inject constructor(
    private val service: ProfileService,
    private val cache: CachedReads,
    private val preferences: RovaPreferencesDataSource,
    private val memo: DeviceAreaMemo,
    private val presence: Lazy<VenuePresence>,
    private val withdrawals: ConsentWithdrawals,
) : ProfileRepository {
    private val meKey = checkNotNull(CacheKeys.of(CacheKeys.PROFILE, "me"))
    private val preferencesKey = checkNotNull(CacheKeys.of(CacheKeys.PROFILE, "preferences"))

    override fun observeProfile(): Flow<UserProfile?> =
        cache.observe(meKey, MeDto.serializer()) { it.toDomain() }.map { it?.data }.distinctUntilChanged()

    override suspend fun refreshProfile(): DataResult<UserProfile> = cache.read(
        key = meKey,
        serializer = MeDto.serializer(),
        call = { service.getMe() },
        transform = { it.toDomain() },
    )

    override suspend fun updateDisplayName(name: String): DataResult<UserProfile> {
        val trimmed = name.trim()
        if (trimmed.isEmpty()) return invalidInput("display_name", "Enter a name.")
        return updateMe(displayNameUpdate(trimmed))
    }

    override suspend fun completeOnboarding(): DataResult<UserProfile> = updateMe(onboardingCompletedUpdate())

    override suspend fun updatePhoto(localUri: String?): DataResult<UserProfile> =
        DataResult.Failure(RovaError.NotConfigured("profile_photo_upload"))

    override suspend fun accountPreferences(): DataResult<AccountPreferences> = cache.read(
        key = preferencesKey,
        serializer = PreferencesDto.serializer(),
        call = { service.getPreferences() },
        transform = { it.toDomain() },
    )

    /**
     * Sends theme and appearance only; the consent flag never leaves through this call. On success
     * the saved explore feeds are dropped, because the server orders explore by travel theme.
     */
    override suspend fun syncPreferences(preferences: UserPreferences): DataResult<UserPreferences> {
        val result = safeApiCall({ service.updatePreferences(preferences.toPreferencesUpdate()) }) { it }
        if (result is DataResult.Success) {
            cache.put(preferencesKey, PreferencesDto.serializer(), result.data)
            cache.getDto(meKey, MeDto.serializer())?.let { me -> cache.put(meKey, MeDto.serializer(), me.copy(preferences = result.data)) }
            cache.invalidatePrefix(CacheKeys.EXPLORE)
            memo.clear()
        }
        return result.mapSafely { it.toDomain().toUserPreferences(local = preferences) }
    }

    /**
     * `PUT /me/consents/{purpose}`. For `location_contribution` the local copy follows: a
     * revocation applies on the device before the request (privacy first, even offline) and is
     * kept until the server confirms it ([ConsentWithdrawals]); a grant only after the server
     * accepted it.
     */
    override suspend fun setConsent(purpose: ConsentPurpose, granted: Boolean, policyVersion: String): DataResult<UserProfile> {
        val body = runCatching { consentUpdate(granted, policyVersion) }
            .getOrElse { return invalidInput("policy_version", "Policy version must be 1 to 32 characters.") }
        if (purpose != ConsentPurpose.LOCATION_CONTRIBUTION) {
            val result = safeApiCall({ service.setConsent(purpose.toDto(), body) }) { it }
            if (result is DataResult.Success) {
                cache.put(meKey, MeDto.serializer(), result.data)
            }
            return result.mapSafely { it.toDomain() }
        }
        // Never substitute the server's current version for the disclosure the caller presented.
        val update = LocationAuthorizationUpdateDto(granted, policyVersion)
        if (granted) {
            val result = withdrawals.grant { safeApiCall({ service.setLocationAuthorization(update) }) { it } }
            if (result is DataResult.Failure) return result
            setContributionRevoked(false)
            val refreshed = refreshProfile()
            if (refreshed is DataResult.Success) {
                setLocalContributionConsent(refreshed.data.consent(purpose)?.granted == true)
            }
            return refreshed
        }
        setLocalContributionConsent(false)
        // Kept until a grant on this device, so a failed request cannot restart monitoring.
        setContributionRevoked(true)
        // Persisted before anything else can fail, so the server still learns of it after a restart.
        val recorded = withdrawals.record(policyVersion)
        // Monitoring stops on the device before the request, so it also stops offline.
        presence.get().withdraw()
        val sent = if (recorded) {
            withdrawals.sync()
        } else {
            safeApiCall({ service.setLocationAuthorization(update) }) { }
        }
        return if (sent is DataResult.Failure) sent else refreshProfile()
    }

    override suspend fun exportData(): DataResult<DataExport> = safeApiCall({ service.exportMyData() }) { it.toDomain() }

    override suspend fun deleteAccount(): DataResult<AccountDeletion> {
        val account = withdrawals.accountId()
        val result = safeApiCall({ service.deleteAccount(DeleteAccountRequestDto.confirmed()) }) { it.toDomain() }
        if (result is DataResult.Success) {
            presence.get().withdraw()
            // Deletion removed this account's presence records; nothing is left to send for it.
            withdrawals.forget(account)
            cache.invalidatePrefix(CacheKeys.PROFILE)
        }
        return result
    }

    private suspend fun updateMe(body: MeUpdateDto): DataResult<UserProfile> {
        val result = safeApiCall({ service.updateMe(body) }) { it }
        if (result is DataResult.Success) cache.put(meKey, MeDto.serializer(), result.data)
        return result.mapSafely { it.toDomain() }
    }

    private suspend fun setLocalContributionConsent(granted: Boolean) =
        storeQuietly { preferences.setCrowdContributionConsent(granted) }

    private suspend fun setContributionRevoked(revoked: Boolean) =
        storeQuietly { preferences.setContributionRevoked(revoked) }

    private suspend fun storeQuietly(write: suspend () -> Unit) {
        try {
            write()
        } catch (cancellation: CancellationException) {
            throw cancellation
        } catch (_: Exception) {
            // Storage failure: the server state is still authoritative and returned to the caller.
        }
    }
}

/** `POST /support` (idempotent), `GET /support/contact` (cached as `support/contact`). */
@Singleton
internal class NetworkSupportRepository @Inject constructor(
    private val service: SupportService,
    private val cache: CachedReads,
) : SupportRepository {
    override suspend fun submit(request: SupportRequest, idempotencyKey: String?): DataResult<SupportTicket> {
        invalidIdempotencyKey(idempotencyKey)?.let { return it }
        return safeApiCall({ service.createSupportRequest(request.toDto(), idempotencyKey) }) { it.toDomain() }
    }

    override suspend fun contact(): DataResult<SupportContact> = cache.read(
        key = CacheKeys.of(CacheKeys.SUPPORT, "contact"),
        serializer = ContactInfoDto.serializer(),
        call = { service.getSupportContact() },
        transform = { it.toDomain() },
    )
}
