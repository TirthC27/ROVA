package com.rova.core.demo.accounts

import android.content.Context
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.core.session.GoogleIdTokenResult
import javax.inject.Inject

/**
 * Google sign-in is not configured on the demo backend (`503 google_sign_in_not_configured`), so
 * the demo flavour never calls Credential Manager. Demo sign-in uses the demo account picker.
 */
class DemoGoogleIdTokenProvider @Inject constructor() : GoogleIdTokenProvider {
    override suspend fun requestIdToken(activityContext: Context): GoogleIdTokenResult = GoogleIdTokenResult.NotConfigured
}
