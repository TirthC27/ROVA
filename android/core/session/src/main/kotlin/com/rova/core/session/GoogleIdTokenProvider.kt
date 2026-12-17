package com.rova.core.session

import android.content.Context
import dagger.BindsOptionalOf
import dagger.Module
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent

/**
 * Obtains a Google ID token for `POST /api/v1/auth/google`.
 *
 * Environment-specific binding (ADR-A013):
 * - LIVE: Credential Manager + Google ID (feature/auth), bound in `app/src/live`.
 * - DEMO: no Google call; demo test accounts come from [DemoAccountDirectory].
 */
interface GoogleIdTokenProvider {
    /** [activityContext] must be an Activity context (Credential Manager shows UI). */
    suspend fun requestIdToken(activityContext: Context): GoogleIdTokenResult
}

sealed interface GoogleIdTokenResult {
    data class Success(val idToken: String) : GoogleIdTokenResult

    data object Cancelled : GoogleIdTokenResult

    /** No Google account on the device. */
    data object NoAccount : GoogleIdTokenResult

    /** OAuth web client ID missing in this build (A-AUTH-01). */
    data object NotConfigured : GoogleIdTokenResult

    data class Failure(val message: String?) : GoogleIdTokenResult
}

/** A demo test account. Fictional people; DEMO mode only. */
data class DemoAccount(
    val id: String,
    val displayName: String,
    val description: String,
    val isPlus: Boolean,
    val isCreator: Boolean,
)

/**
 * DEMO-only directory of test accounts that sign in through the same `POST /auth/google`
 * contract with a demo token accepted only by the in-app demo backend. Bound by :core:demo;
 * `Optional.empty()` in LIVE builds.
 */
interface DemoAccountDirectory {
    val accounts: List<DemoAccount>

    /** A token the demo backend accepts as `id_token`; meaningless to any real server. */
    fun idTokenFor(accountId: String): String
}

@Module
@InstallIn(SingletonComponent::class)
abstract class DemoAccountDirectoryOptionalModule {
    @BindsOptionalOf
    abstract fun optionalDemoAccountDirectory(): DemoAccountDirectory
}
