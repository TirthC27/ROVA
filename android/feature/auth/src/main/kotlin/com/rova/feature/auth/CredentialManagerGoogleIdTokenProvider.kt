package com.rova.feature.auth

import android.content.Context
import androidx.credentials.CredentialManager
import androidx.credentials.CustomCredential
import androidx.credentials.GetCredentialRequest
import androidx.credentials.exceptions.GetCredentialCancellationException
import androidx.credentials.exceptions.GetCredentialException
import androidx.credentials.exceptions.NoCredentialException
import com.google.android.libraries.identity.googleid.GetGoogleIdOption
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential
import com.google.android.libraries.identity.googleid.GoogleIdTokenParsingException
import com.rova.core.common.config.AppConfig
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.core.session.GoogleIdTokenResult
import javax.inject.Inject
import kotlin.coroutines.cancellation.CancellationException

/**
 * LIVE Google sign-in through Credential Manager + Google ID. Bound in `app/src/live`
 * (ADR-A013). Without an OAuth web client ID (`rova.auth.googleWebClientId`, A-AUTH-01 / B-01)
 * it reports [GoogleIdTokenResult.NotConfigured] without showing any UI.
 */
class CredentialManagerGoogleIdTokenProvider @Inject constructor(
    private val appConfig: AppConfig,
) : GoogleIdTokenProvider {

    override suspend fun requestIdToken(activityContext: Context): GoogleIdTokenResult {
        val clientId = appConfig.googleWebClientId?.takeIf { it.isNotBlank() }
            ?: return GoogleIdTokenResult.NotConfigured
        val option = GetGoogleIdOption.Builder()
            .setFilterByAuthorizedAccounts(false)
            .setServerClientId(clientId)
            .setAutoSelectEnabled(false)
            .build()
        val request = GetCredentialRequest.Builder().addCredentialOption(option).build()
        return try {
            val credential = CredentialManager.create(activityContext).getCredential(activityContext, request).credential
            if (credential is CustomCredential && credential.type == GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL) {
                GoogleIdTokenResult.Success(GoogleIdTokenCredential.createFrom(credential.data).idToken)
            } else {
                GoogleIdTokenResult.Failure("unexpected_credential_type")
            }
        } catch (e: CancellationException) {
            throw e
        } catch (_: GetCredentialCancellationException) {
            GoogleIdTokenResult.Cancelled
        } catch (_: NoCredentialException) {
            GoogleIdTokenResult.NoAccount
        } catch (e: GetCredentialException) {
            GoogleIdTokenResult.Failure(e.type)
        } catch (_: GoogleIdTokenParsingException) {
            GoogleIdTokenResult.Failure("invalid_google_id_token")
        }
    }
}
