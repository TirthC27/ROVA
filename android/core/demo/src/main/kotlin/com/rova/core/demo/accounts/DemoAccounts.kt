package com.rova.core.demo.accounts

import com.rova.core.session.DemoAccount
import com.rova.core.session.DemoAccountDirectory
import com.rova.core.session.GoogleIdTokenProvider
import com.rova.core.session.GoogleIdTokenResult
import android.content.Context
import javax.inject.Inject

/**
 * The three fictional demo test accounts (ADR-A405). They sign in through the same
 * `POST /api/v1/auth/google` contract with the token `demo-id-token:<accountId>`, which only
 * the in-app demo backend accepts. No external credentials are involved.
 */
object DemoAccounts {
    const val TOKEN_PREFIX = "demo-id-token:"

    val FREE_TRAVELLER = DemoAccount(
        id = "demo-traveller-free",
        displayName = "Asha Naik",
        description = "Free traveller in South Goa: wishlist, footprints, crowd alert and a pending creator application. No ROVA Plus.",
        isPlus = false,
        isCreator = false,
    )
    val PLUS_SUBSCRIBER = DemoAccount(
        id = "demo-plus-subscriber",
        displayName = "Rohan Mehta",
        description = "ROVA Plus monthly subscriber (India, simulated purchase): Hidden Gems, crowd predictions, 3D terrain gate.",
        isPlus = true,
        isCreator = false,
    )
    val CREATOR = DemoAccount(
        id = "demo-creator",
        displayName = "Meera Desai",
        description = "Approved creator with complimentary ROVA Plus: referral code ROVA-MEERA, 37 verified referrals, points ledger.",
        isPlus = true,
        isCreator = true,
    )

    val ALL: List<DemoAccount> = listOf(FREE_TRAVELLER, PLUS_SUBSCRIBER, CREATOR)

    fun idTokenFor(accountId: String): String = TOKEN_PREFIX + accountId

    /** The demo account id carried by a demo ID token, or null for any other token. */
    fun accountIdFrom(idToken: String): String? =
        idToken.takeIf { it.startsWith(TOKEN_PREFIX) }?.removePrefix(TOKEN_PREFIX)?.takeIf { id -> ALL.any { it.id == id } }
}

class DemoAccountDirectoryImpl @Inject constructor() : DemoAccountDirectory {
    override val accounts: List<DemoAccount> = DemoAccounts.ALL
    override fun idTokenFor(accountId: String): String {
        require(DemoAccounts.ALL.any { it.id == accountId }) { "Unknown demo account $accountId" }
        return DemoAccounts.idTokenFor(accountId)
    }
}

/**
 * DEMO binding of [GoogleIdTokenProvider]: Google sign-in is never configured in demo mode. The
 * sign-in screen offers the demo account picker ([DemoAccountDirectory]) instead.
 */
class DemoGoogleIdTokenProvider @Inject constructor() : GoogleIdTokenProvider {
    override suspend fun requestIdToken(activityContext: Context): GoogleIdTokenResult = GoogleIdTokenResult.NotConfigured
}
