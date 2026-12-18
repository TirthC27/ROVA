package com.rova.feature.localawareness

import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.ArrowDownward
import androidx.compose.material.icons.filled.ArrowUpward
import androidx.compose.material.icons.outlined.DirectionsBus
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material.icons.outlined.Restaurant
import androidx.compose.material.icons.outlined.Toll
import androidx.compose.material3.Icon
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.TipFlagReason
import com.rova.core.model.TipVotes
import com.rova.core.model.VoteValue
import java.time.Duration
import java.time.Instant
import java.time.ZoneId
import java.time.format.DateTimeFormatter
import java.time.format.FormatStyle

internal fun LocalAwarenessCategoryCode.icon(): ImageVector = when (this) {
    LocalAwarenessCategoryCode.TRANSPORT -> Icons.Outlined.DirectionsBus
    LocalAwarenessCategoryCode.EXPENSES -> Icons.Outlined.Toll
    LocalAwarenessCategoryCode.FOOD -> Icons.Outlined.Restaurant
    LocalAwarenessCategoryCode.UNKNOWN -> Icons.Outlined.Info
}

internal fun TipFlagReason.label(): Int = when (this) {
    TipFlagReason.INACCURATE -> R.string.la_flag_inaccurate
    TipFlagReason.OUTDATED -> R.string.la_flag_outdated
    TipFlagReason.OFFENSIVE -> R.string.la_flag_offensive
    TipFlagReason.SPAM -> R.string.la_flag_spam
    TipFlagReason.PERSONAL_INFO -> R.string.la_flag_personal_info
    TipFlagReason.OTHER -> R.string.la_flag_other
}

internal fun TipNoticeKind.message(): Int = when (this) {
    TipNoticeKind.VOTE_FAILED -> R.string.la_notice_vote_failed
    TipNoticeKind.OFFLINE -> R.string.la_notice_offline
    TipNoticeKind.REMOVED -> R.string.la_notice_removed
    TipNoticeKind.OWN_TIP -> R.string.la_notice_own_tip
    TipNoticeKind.RATE_LIMITED -> R.string.la_notice_rate_limited
    TipNoticeKind.FLAGGED -> R.string.la_notice_flagged
    TipNoticeKind.FLAG_FAILED -> R.string.la_notice_flag_failed
    TipNoticeKind.DELETED -> R.string.la_notice_deleted
    TipNoticeKind.DELETE_FAILED -> R.string.la_notice_delete_failed
    TipNoticeKind.POSTED -> R.string.la_notice_posted
    TipNoticeKind.POST_FAILED -> R.string.la_notice_post_failed
    TipNoticeKind.LOCATION_NOT_VERIFIED -> R.string.la_notice_location_not_verified
    TipNoticeKind.CONSENT_FAILED -> R.string.la_notice_consent_failed
}

/** Server text wins; the local string is the fallback. */
@Composable
internal fun TipNotice.text(): String = serverText?.takeIf { it.isNotBlank() } ?: stringResource(kind.message())

private val dateTime: DateTimeFormatter = DateTimeFormatter.ofLocalizedDateTime(FormatStyle.MEDIUM, FormatStyle.SHORT)
    .withZone(ZoneId.systemDefault())

internal fun formatInstant(instant: Instant): String = dateTime.format(instant)

/** Relative "x ago" from the platform formatter, falling back to the absolute time after a week. */
internal fun relativeTime(instant: Instant, now: Instant = Instant.now()): String {
    val age = Duration.between(instant, now)
    if (age.isNegative || age > Duration.ofDays(7)) return formatInstant(instant)
    return android.text.format.DateUtils.getRelativeTimeSpanString(
        instant.toEpochMilli(),
        now.toEpochMilli(),
        android.text.format.DateUtils.MINUTE_IN_MILLIS,
    ).toString()
}

/** INV-LA-01/03 vote pill: two 48 dp segments, the selected one filled lighter and announced. */
@Composable
internal fun VotePill(
    votes: TipVotes,
    enabled: Boolean,
    onVote: (VoteValue) -> Unit,
    modifier: Modifier = Modifier,
    height: Dp = 34.dp,
) {
    val colors = RovaTheme.colors
    Row(
        modifier
            .clip(RoundedCornerShape(50))
            .background(colors.primaryStrong),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        VoteSegment(VoteValue.UP, votes.myVote == VoteValue.UP, enabled, height, onVote)
        VoteSegment(VoteValue.DOWN, votes.myVote == VoteValue.DOWN, enabled, height, onVote)
    }
}

@Composable
private fun VoteSegment(value: VoteValue, selected: Boolean, enabled: Boolean, height: Dp, onVote: (VoteValue) -> Unit) {
    val description = stringResource(
        when (value) {
            VoteValue.UP -> if (selected) R.string.la_vote_up_selected else R.string.la_vote_up
            VoteValue.DOWN -> if (selected) R.string.la_vote_down_selected else R.string.la_vote_down
        },
    )
    Box(
        Modifier
            .size(width = 48.dp, height = maxOf(height, 48.dp))
            .toggleable(value = selected, enabled = enabled, role = Role.Checkbox, onValueChange = { onVote(value) })
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Box(
            Modifier
                .size(width = 48.dp, height = height)
                .background(if (selected) Color.White.copy(alpha = 0.28f) else Color.Transparent),
            contentAlignment = Alignment.Center,
        ) {
            Icon(
                imageVector = if (value == VoteValue.UP) Icons.Filled.ArrowUpward else Icons.Filled.ArrowDownward,
                contentDescription = null,
                tint = RovaTheme.colors.onPrimary.copy(alpha = if (enabled) 1f else 0.5f),
                modifier = Modifier.size(20.dp),
            )
        }
    }
}
