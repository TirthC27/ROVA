package com.rova.core.data.session

import com.rova.core.network.auth.AuthTokenSource
import kotlinx.coroutines.CancellationException
import javax.inject.Inject

/**
 * Whether user-scoped calls can be made. `:core:data` does not depend on `:core:session`
 * (Lane C-session may depend on `:core:data`), so it asks the network layer's
 * [AuthTokenSource], which `:core:session` binds. A signed-out device never sends user
 * mutations or background sync requests (ADR-A275).
 */
internal class AccountState @Inject constructor(private val tokenSource: AuthTokenSource) {
    suspend fun isSignedIn(): Boolean = try {
        !tokenSource.accessToken().isNullOrBlank()
    } catch (cancellation: CancellationException) {
        throw cancellation
    } catch (_: Exception) {
        false
    }
}
