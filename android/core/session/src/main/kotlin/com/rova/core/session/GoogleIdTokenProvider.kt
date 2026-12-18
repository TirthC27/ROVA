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

/**
 * DEMO-only directory of the demo backend's test accounts (`GET /environment`). Sign in with
 * `SessionRepository.signInWithDemoAccount(option.key)`. Bound by :core:demo; `Optional.empty()`
 * in LIVE builds, so no demo sign-in UI can appear there.
 */
interface DemoAccountDirectory {
    suspend fun accounts(): com.rova.core.common.result.DataResult<List<com.rova.core.model.DemoAccountOption>>
}
@Module
@InstallIn(SingletonComponent::class)
abstract class DemoAccountDirectoryOptionalModule {
    @BindsOptionalOf
    abstract fun optionalDemoAccountDirectory(): DemoAccountDirectory
}
