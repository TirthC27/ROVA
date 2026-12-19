package com.rova.feature.localawareness

import com.rova.core.designsystem.displayCopy
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.layout.widthIn
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.CutCornerShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.Delete
import androidx.compose.material.icons.outlined.Flag
import androidx.compose.material.icons.outlined.LocationOn
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Verified
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.RadioButton
import androidx.compose.material3.SnackbarHost
import androidx.compose.material3.SnackbarHostState
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.TipFlagReason
import com.rova.core.model.VoteValue
import com.rova.core.ui.UiStateContent

/** INV-LA-03 polaroid, a full-screen dialog destination over the feed. */
@Composable
fun LocalAwarenessTipDialogRoute(
    onDismiss: () -> Unit,
    onSignIn: () -> Unit,
    viewModel: LocalAwarenessDetailViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val snackbar = remember { SnackbarHostState() }
    val noticeText = state.notice?.text()
    LaunchedEffect(state.notice) {
        if (noticeText != null && !state.closeRequested) {
            viewModel.onNoticeShown()
            snackbar.showSnackbar(noticeText)
        }
    }
    LaunchedEffect(state.closeRequested) { if (state.closeRequested) onDismiss() }
    LaunchedEffect(state.signInRequested) {
        if (state.signInRequested) {
            viewModel.onSignInHandled()
            onSignIn()
        }
    }
    var flagOpen by rememberSaveable { mutableStateOf(false) }
    var deleteOpen by rememberSaveable { mutableStateOf(false) }
    Box(
        Modifier
            .fillMaxSize()
            .background(Color.Black.copy(alpha = 0.35f))
            .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = onDismiss),
    ) {
        Column(
            Modifier
                .fillMaxSize()
                .statusBarsPadding()
                .verticalScroll(rememberScrollState())
                .padding(top = 56.dp, bottom = 24.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Box(
                Modifier
                    .widthIn(max = 360.dp)
                    .fillMaxWidth(0.86f)
                    .clip(CutCornerShape(14.dp))
                    .background(RovaTheme.colors.surface)
                    // Taps on the card must not dismiss.
                    .clickable(interactionSource = remember { MutableInteractionSource() }, indication = null, onClick = {}),
            ) {
                UiStateContent(state = state.tip, onRetry = viewModel::load, onSignIn = onSignIn) { tip ->
                    TicketContent(
                        tip = tip,
                        votingEnabled = !state.voting && !tip.isMine,
                        flagged = state.flagged,
                        busy = state.flagging || state.deleting,
                        onVote = viewModel::vote,
                        onFlag = { flagOpen = true },
                        onDelete = { deleteOpen = true },
                    )
                }
            }
        }
        IconButton(
            onClick = onDismiss,
            modifier = Modifier.align(Alignment.TopEnd).statusBarsPadding().padding(8.dp),
        ) {
            Box(
                Modifier.size(40.dp).clip(CircleShape).background(Color.Black.copy(alpha = 0.35f)),
                contentAlignment = Alignment.Center,
            ) {
                Icon(Icons.Filled.Close, contentDescription = stringResource(R.string.la_close), tint = Color.White)
            }
        }
        SnackbarHost(snackbar, Modifier.align(Alignment.BottomCenter))
    }
    if (flagOpen) {
        FlagDialog(
            onDismiss = { flagOpen = false },
            onSend = {
                flagOpen = false
                viewModel.flag(it)
            },
        )
    }
    if (deleteOpen) {
        RovaCompactDialog(
            title = stringResource(R.string.la_delete_title),
            onDismiss = { deleteOpen = false },
            confirmLabel = stringResource(R.string.la_delete_confirm),
            onConfirm = {
                deleteOpen = false
                viewModel.delete()
            },
            dismissLabel = stringResource(R.string.la_cancel),
        ) {
            Text(stringResource(R.string.la_delete_message), style = RovaTheme.typography.body)
        }
    }
}

@Composable
private fun TicketContent(
    tip: LocalAwarenessTip,
    votingEnabled: Boolean,
    flagged: Boolean,
    busy: Boolean,
    onVote: (VoteValue) -> Unit,
    onFlag: () -> Unit,
    onDelete: () -> Unit,
) {
    val colors = RovaTheme.colors
    val credit = tip.body.substringAfter("\n\nPhoto: ", "")
    val credited = tip.photoUrl != null && credit.contains("\nhttps://commons.wikimedia.org/wiki/File:") &&
        credit.contains("\nhttps://creativecommons.org/licenses/by-sa/")
    var showCredit by remember(tip.id) { mutableStateOf(false) }
    val creditLabel = stringResource(R.string.la_photo_credit)
    if (showCredit) {
        androidx.compose.material3.AlertDialog(
            onDismissRequest = { showCredit = false },
            title = { Text(creditLabel) },
            text = { Text(credit) },
            confirmButton = { TextButton(onClick = { showCredit = false }) { Text(stringResource(android.R.string.ok)) } },
        )
    }
    Column(Modifier.padding(20.dp)) {
        Text(
            stringResource(R.string.la_title).uppercase(),
            style = RovaTheme.typography.labelSmall,
            color = colors.textSecondary,
        )
        Spacer(Modifier.height(18.dp))
        Box(Modifier.fillMaxWidth().height(if (tip.photoUrl == null) 60.dp else 214.dp).clip(RoundedCornerShape(16.dp))) {
            val photo = tip.photoUrl
            if (photo != null) {
                AsyncImage(model = photo, contentDescription = null, contentScale = androidx.compose.ui.layout.ContentScale.Crop, modifier = Modifier.fillMaxSize())
            if (credited) TextButton(
                onClick = { showCredit = true },
                modifier = Modifier.align(Alignment.BottomEnd).padding(6.dp),
                colors = androidx.compose.material3.ButtonDefaults.textButtonColors(
                    containerColor = colors.surfaceCard, contentColor = colors.textPrimary,
                ),
            ) { Text(creditLabel, style = RovaTheme.typography.labelSmall) }
            }
            RovaAvatar(displayName = tip.authorDisplayName?.displayCopy(), size = 44.dp, modifier = Modifier.padding(10.dp))
        }
        Spacer(Modifier.height(18.dp))
        Text(tip.category.label.uppercase(), style = RovaTheme.typography.labelSmall, color = colors.textSecondary)
        Spacer(Modifier.height(4.dp))
        Text(tip.title, style = RovaTheme.typography.title, color = colors.textPrimary, maxLines = 2)
        Spacer(Modifier.height(10.dp))
        MetaRow(Icons.Outlined.LocationOn, tip.locationLabel)
        MetaRow(Icons.Outlined.Schedule, stringResource(R.string.la_posted_at, relativeTime(tip.createdAt)))
        Spacer(Modifier.height(12.dp))
        HorizontalDivider(color = colors.outline)
        Spacer(Modifier.height(12.dp))
        Text(if (credited) tip.body.substringBefore("\n\nPhoto: ") else tip.body, style = RovaTheme.typography.body, color = colors.textPrimary)
        Spacer(Modifier.height(12.dp))
        Text(
            if (tip.isMine) stringResource(R.string.la_your_tip)
            else stringResource(R.string.la_contributor, tip.authorDisplayName?.displayCopy() ?: stringResource(R.string.la_contributor_unknown)),
            style = RovaTheme.typography.bodySmall,
            color = colors.textSecondary,
        )
        if (tip.locationVerified) MetaRow(Icons.Outlined.Verified, stringResource(R.string.la_location_verified))
        Text(
            stringResource(R.string.la_vote_counts, tip.votes.up, tip.votes.down),
            style = RovaTheme.typography.bodySmall,
            color = colors.textSecondary,
        )
        Spacer(Modifier.height(16.dp))
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            if (tip.isMine) {
                TextButton(onClick = onDelete, enabled = !busy) {
                    Icon(Icons.Outlined.Delete, contentDescription = null)
                    Text(stringResource(R.string.la_delete), modifier = Modifier.padding(start = 4.dp))
                }
            } else {
                TextButton(onClick = onFlag, enabled = !busy && !flagged) {
                    Icon(Icons.Outlined.Flag, contentDescription = null)
                    Text(
                        stringResource(if (flagged) R.string.la_flagged else R.string.la_flag),
                        modifier = Modifier.padding(start = 4.dp),
                    )
                }
            }
            Spacer(Modifier.weight(1f))
            VotePill(tip.votes, enabled = votingEnabled, onVote = onVote, height = 40.dp)
        }
    }
}

@Composable
private fun MetaRow(icon: androidx.compose.ui.graphics.vector.ImageVector, text: String) {
    Row(Modifier.padding(vertical = 2.dp), verticalAlignment = Alignment.CenterVertically) {
        Icon(icon, contentDescription = null, modifier = Modifier.size(18.dp), tint = RovaTheme.colors.textPrimary)
        Text(
            text,
            style = RovaTheme.typography.bodySmall,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.padding(start = 6.dp),
        )
    }
}

@Composable
private fun FlagDialog(onDismiss: () -> Unit, onSend: (TipFlagReason) -> Unit) {
    var reason by rememberSaveable { mutableStateOf<TipFlagReason?>(null) }
    RovaCompactDialog(
        title = stringResource(R.string.la_flag_title),
        onDismiss = onDismiss,
        confirmLabel = stringResource(R.string.la_flag_send),
        onConfirm = reason?.let { selected -> { onSend(selected) } },
        dismissLabel = stringResource(R.string.la_cancel),
    ) {
        Column(verticalArrangement = Arrangement.spacedBy(0.dp)) {
            TipFlagReason.entries.forEach { option ->
                Row(
                    Modifier
                        .fillMaxWidth()
                        .selectable(selected = reason == option, role = Role.RadioButton, onClick = { reason = option })
                        .padding(vertical = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    RadioButton(selected = reason == option, onClick = null)
                    Text(stringResource(option.label()), modifier = Modifier.padding(start = 8.dp))
                }
            }
        }
    }
}
