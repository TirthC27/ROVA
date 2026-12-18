package com.rova.feature.localawareness

import com.rova.core.common.result.RovaError
import com.rova.core.model.TipVotes
import com.rova.core.model.VoteValue

/** One-off messages shown in a snackbar. [serverText] carries the contract error message when one exists. */
enum class TipNoticeKind {
    VOTE_FAILED,
    OFFLINE,
    REMOVED,
    OWN_TIP,
    RATE_LIMITED,
    FLAGGED,
    FLAG_FAILED,
    DELETED,
    DELETE_FAILED,
    POSTED,
    POST_FAILED,
    LOCATION_NOT_VERIFIED,
    CONSENT_FAILED,
}

data class TipNotice(val kind: TipNoticeKind, val serverText: String? = null)

internal object ErrorCodes {
    const val LOCATION_REQUIRED = "location_required"
    const val LOCATION_NOT_VERIFIED = "location_not_verified"
    const val CONSENT_REQUIRED = "consent_required"
    const val CANNOT_VOTE_OWN = "cannot_vote_own"
}

internal fun RovaError.code(): String? = when (this) {
    is RovaError.Validation -> code
    is RovaError.Forbidden -> code
    is RovaError.Server -> code
    else -> null
}

internal fun RovaError.serverMessage(): String? = when (this) {
    is RovaError.Validation -> message
    is RovaError.Forbidden -> message
    else -> null
}

/** Notice for a failed vote, flag or delete. Session expiry is handled by the caller. */
internal fun RovaError.toActionNotice(fallback: TipNoticeKind): TipNotice = when {
    this == RovaError.Offline -> TipNotice(TipNoticeKind.OFFLINE)
    this == RovaError.NotFound -> TipNotice(TipNoticeKind.REMOVED)
    this is RovaError.RateLimited -> TipNotice(TipNoticeKind.RATE_LIMITED)
    code() == ErrorCodes.CANNOT_VOTE_OWN -> TipNotice(TipNoticeKind.OWN_TIP)
    else -> TipNotice(fallback, serverMessage())
}

/** Optimistic vote counts for tapping [value]: the same value again removes the vote. */
internal fun TipVotes.toggled(value: VoteValue): TipVotes {
    val removing = myVote == value
    var up = up
    var down = down
    when (myVote) {
        VoteValue.UP -> up -= 1
        VoteValue.DOWN -> down -= 1
        null -> Unit
    }
    if (!removing) {
        when (value) {
            VoteValue.UP -> up += 1
            VoteValue.DOWN -> down += 1
        }
    }
    return TipVotes(up = up.coerceAtLeast(0), down = down.coerceAtLeast(0), myVote = if (removing) null else value)
}
