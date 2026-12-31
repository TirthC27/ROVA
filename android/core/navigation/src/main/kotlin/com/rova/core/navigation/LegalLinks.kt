package com.rova.core.navigation

/**
 * Public legal pages on the official website (docs/BLOCKERS.md A-INV-01). They open in the browser and need no
 * sign-in, so they are reachable before an account exists (sign-in) and from Settings.
 */
object LegalLinks {
    const val SITE = "https://its-rova.app"
    const val TERMS = "$SITE/terms"
    const val PRIVACY = "$SITE/privacy"
    const val REFUNDS = "$SITE/refunds"
    const val COMMUNITY_GUIDELINES = "$SITE/community-guidelines"
    const val DELETE_ACCOUNT = "$SITE/delete-account"
    const val CONTACT = "$SITE/contact"
}
