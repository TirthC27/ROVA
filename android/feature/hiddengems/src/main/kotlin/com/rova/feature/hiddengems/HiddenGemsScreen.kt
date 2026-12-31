package com.rova.feature.hiddengems

import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.VectorConverter
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.detectDragGestures
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.BoxScope
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.filled.Bookmark
import androidx.compose.material.icons.outlined.ArrowDownward
import androidx.compose.material.icons.outlined.ArrowUpward
import androidx.compose.material.icons.outlined.BookmarkBorder
import androidx.compose.material.icons.outlined.Info
import androidx.compose.material3.AlertDialog
import androidx.compose.material.icons.outlined.MyLocation
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.CustomAccessibilityAction
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.customActions
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.font.FontStyle
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.compose.AsyncImage
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.HiddenGem
import com.rova.core.model.Photo
import com.rova.core.model.PlusFeature
import com.rova.core.navigation.DestinationRoute
import com.rova.core.navigation.PlusUpgradeRoute
import com.rova.core.navigation.RovaNavigator
import com.rova.core.navigation.SignInRoute
import com.rova.core.ui.UiStateContent
import com.rova.core.ui.VenueDataCredit
import kotlinx.coroutines.delay
import kotlinx.coroutines.launch
import java.util.Locale
import kotlin.math.abs

internal fun distanceKm(meters: Double): String = String.format(Locale.getDefault(), "%.1f", meters / 1000.0)

internal const val PHOTO_CREDIT_TAG = "hidden-gems-photo-credit"

/**
 * Credit lines of a licensed photo, as on the destination page: the attribution text, then the
 * licence when the text does not already name it. Empty when the server sent no credit.
 */
internal fun Photo.creditLines(): List<String> {
    val attribution = (credit?.text ?: attribution)?.takeIf { it.isNotBlank() }
    val license = (credit?.licenseName ?: license)?.takeIf { it.isNotBlank() }
    return listOfNotNull(attribution, license?.takeUnless { attribution?.contains(it) == true })
}

/** The gem's photo only when it carries a credit (A-INV-04, CC-20); otherwise none is shown. */
internal fun HiddenGem.creditedPhoto(): Photo? = destination.coverPhoto?.takeIf { it.creditLines().isNotEmpty() }

@Composable
fun HiddenGemsScreen(navigator: RovaNavigator, viewModel: HiddenGemsViewModel = hiltViewModel()) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    val openUpgrade = { navigator.navigate(PlusUpgradeRoute(PlusFeature.HIDDEN_GEMS.name)) }
    LaunchedEffect(state.promptUpgrade) {
        if (state.promptUpgrade) {
            viewModel.onUpgradePromptShown()
            openUpgrade()
        }
    }
    RovaBackground(illustrated = true) {
        Column(Modifier.fillMaxSize()) {
            TopBar(state, onBack = navigator::back, onToggleSaved = viewModel::toggleFrontSaved)
            Text(
                buildAnnotatedString {
                    append(stringResource(R.string.hidden_gems_title_line1))
                    append("\n")
                    withStyle(SpanStyle(color = if (RovaTheme.colors.isDark) RovaTheme.colors.textPrimary else RovaTheme.colors.primary)) { append(stringResource(R.string.hidden_gems_title_line2)) }
                },
                style = RovaTheme.typography.display,
                color = RovaTheme.colors.textPrimary,
                modifier = Modifier.padding(horizontal = 26.dp).semantics { heading() },
            )
            state.message?.let { message ->
                RovaStatusBanner(
                    text = stringResource(message.textRes()),
                    kind = if (message == GemsMessage.SAVE_FAILED) StateViewKind.ERROR else StateViewKind.EMPTY,
                )
                LaunchedEffect(message) {
                    delay(2_500)
                    viewModel.messageShown()
                }
            }
            when {
                state.locked -> RovaStateView(
                    kind = StateViewKind.EMPTY,
                    title = stringResource(R.string.hidden_gems_locked_title),
                    message = stringResource(R.string.hidden_gems_locked_message),
                    actionLabel = stringResource(R.string.hidden_gems_locked_action),
                    onAction = openUpgrade,
                )
                state.areaRequired -> RovaStateView(
                    kind = StateViewKind.PERMISSION_DENIED,
                    title = stringResource(R.string.hidden_gems_area_required_title),
                    message = stringResource(R.string.hidden_gems_area_required_message),
                    actionLabel = stringResource(R.string.hidden_gems_retry),
                    onAction = viewModel::load,
                )
                else -> UiStateContent(
                    state = state.gems,
                    onRetry = viewModel::load,
                    onSignIn = { navigator.navigate(SignInRoute) },
                    emptyMessage = stringResource(R.string.hidden_gems_empty),
                    modifier = Modifier.weight(1f),
                ) { _ ->
                    GemStack(
                        state = state,
                        onOpen = { navigator.navigate(DestinationRoute(it.destination.id)) },
                        onSkip = viewModel::skip,
                        onSave = viewModel::save,
                        onUnsave = viewModel::unsave,
                        onRestart = viewModel::restart,
                    )
                }
            }
        }
    }
}

private fun GemsMessage.textRes(): Int = when (this) {
    GemsMessage.SAVED -> R.string.hidden_gems_saved
    GemsMessage.UNSAVED -> R.string.hidden_gems_unsaved
    GemsMessage.NOT_SAVED -> R.string.hidden_gems_not_saved
    GemsMessage.SAVE_FAILED -> R.string.hidden_gems_save_failed
}

/** Back arrow and the save toggle for the front card (reference heart; bookmark for app consistency). */
@Composable
private fun TopBar(state: HiddenGemsUiState, onBack: () -> Unit, onToggleSaved: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 8.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        IconButton(onClick = onBack) {
            Icon(Icons.AutoMirrored.Outlined.ArrowBack, contentDescription = stringResource(R.string.hidden_gems_back), tint = RovaTheme.colors.textPrimary)
        }
        Spacer(Modifier.weight(1f))
        val front = state.front
        if (front != null) {
            val saved = front.destination.id in state.savedIds
            IconButton(onClick = onToggleSaved) {
                Icon(
                    if (saved) Icons.Filled.Bookmark else Icons.Outlined.BookmarkBorder,
                    contentDescription = stringResource(if (saved) R.string.hidden_gems_unsave_cd else R.string.hidden_gems_save_cd, front.destination.name),
                    tint = RovaTheme.colors.textPrimary,
                )
            }
        }
    }
}

@Composable
private fun GemStack(
    state: HiddenGemsUiState,
    onOpen: (HiddenGem) -> Unit,
    onSkip: () -> Unit,
    onSave: () -> Unit,
    onUnsave: () -> Unit,
    onRestart: () -> Unit,
) {
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.padding(horizontal = 30.dp, vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.MyLocation, contentDescription = null, tint = RovaTheme.colors.textPrimary, modifier = Modifier.size(22.dp))
            Spacer(Modifier.size(10.dp))
            Text(state.manualAreaName ?: stringResource(R.string.hidden_gems_near_you), style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
        }
        Box(Modifier.weight(1f).fillMaxWidth().padding(horizontal = 14.dp, vertical = 8.dp)) {
            val front = state.front
            when {
                front != null -> {
                    state.next?.let { BackCard(it) }
                    // key: a fresh drag state per card, so the next card never inherits an offset.
                    androidx.compose.runtime.key(front.id) {
                        FrontCard(front, onOpen = { onOpen(front) }, onSkip = onSkip, onSave = onSave, onUnsave = onUnsave)
                    }
                }
                state.loadingMore -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                else -> EndOfStack(onRestart)
            }
        }
        ActionRow(enabled = state.front != null, onSkip = onSkip, onSave = onSave, onUnsave = onUnsave)
        // Gems are OpenStreetMap venues shown without a map, so the venue credit is required here
        // (docs/backend/venues/OSM_LICENSING.md §5): one line per server source, OpenStreetMap once.
        VenueDataCredit(
            Modifier.fillMaxWidth().padding(start = 30.dp, end = 30.dp, bottom = 12.dp),
            attributions = state.attributions,
        )
    }
}

private val CardShape = RoundedCornerShape(36.dp)

/** The next gem peeking out behind the front card (reference). */
@Composable
private fun BoxScope.BackCard(gem: HiddenGem) {
    Box(
        Modifier
            .matchParentSize()
            .padding(top = 18.dp, bottom = 18.dp, start = 28.dp)
            .graphicsLayer { translationX = 14.dp.toPx(); rotationZ = 2f }
            .clip(CardShape)
            .background(RovaTheme.colors.surfaceSecondary),
    ) { GemPhoto(gem) }
}

@Composable
private fun BoxScope.FrontCard(gem: HiddenGem, onOpen: () -> Unit, onSkip: () -> Unit, onSave: () -> Unit, onUnsave: () -> Unit) {
    val scope = rememberCoroutineScope()
    val offset = remember { Animatable(Offset.Zero, Offset.VectorConverter) }
    val threshold = with(LocalDensity.current) { 110.dp.toPx() }
    val skipLabel = stringResource(R.string.hidden_gems_skip)
    val saveLabel = stringResource(R.string.hidden_gems_save)
    val unsaveLabel = stringResource(R.string.hidden_gems_unsave)
    Box(
        Modifier
            .matchParentSize()
            .padding(end = 18.dp)
            .graphicsLayer {
                translationX = offset.value.x
                translationY = offset.value.y
                rotationZ = offset.value.x / 40f
            }
            .border(1.dp, Color.White.copy(alpha = 0.7f), CardShape)
            .clip(CardShape)
            .background(RovaTheme.colors.surfaceSecondary)
            .pointerInput(gem.id) {
                detectDragGestures(
                    onDragEnd = {
                        val (x, y) = offset.value
                        when {
                            x < -threshold && abs(x) > abs(y) -> onSkip()
                            y < -threshold -> onSave()
                            y > threshold -> onUnsave()
                            else -> scope.launch { offset.animateTo(Offset.Zero) }
                        }
                    },
                    onDragCancel = { scope.launch { offset.animateTo(Offset.Zero) } },
                ) { change, drag ->
                    change.consume()
                    scope.launch { offset.snapTo(offset.value + drag) }
                }
            }
            .clickable(role = Role.Button, onClickLabel = stringResource(R.string.hidden_gems_open, gem.destination.name), onClick = onOpen)
            // Gestures are optional: every swipe also exists as an accessibility action and a button.
            .semantics {
                customActions = listOf(
                    CustomAccessibilityAction(skipLabel) { onSkip(); true },
                    CustomAccessibilityAction(saveLabel) { onSave(); true },
                    CustomAccessibilityAction(unsaveLabel) { onUnsave(); true },
                )
            },
    ) {
        GemPhoto(gem)
        gem.creditedPhoto()?.let { PhotoCreditButton(it, Modifier.align(Alignment.TopEnd).padding(10.dp)) }
        Column(
            Modifier
                .align(Alignment.BottomStart)
                .fillMaxWidth()
                .background(Brush.verticalGradient(listOf(Color.Transparent, Color.Black.copy(alpha = 0.55f), Color.Black.copy(alpha = 0.78f))))
                .padding(start = 24.dp, end = 20.dp, top = 58.dp, bottom = 22.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            val onPhoto = RovaTheme.colors.onScrim
            Text(gem.destination.name, style = RovaTheme.typography.headline, color = onPhoto, modifier = Modifier.semantics { heading() })
            gem.destination.distanceMeters?.let {
                Text(stringResource(R.string.hidden_gems_distance, distanceKm(it)), style = RovaTheme.typography.body, color = onPhoto)
            }
            (gem.summary ?: gem.whyHidden)?.let {
                Text(it, style = RovaTheme.typography.body.copy(fontStyle = FontStyle.Italic), color = onPhoto, maxLines = 3, overflow = TextOverflow.Ellipsis)
            }
        }
    }
}

@Composable
private fun GemPhoto(gem: HiddenGem) {
    val photo = gem.creditedPhoto()
    if (photo != null) {
        AsyncImage(
            model = photo.thumbnailUrl ?: photo.url,
            contentDescription = gem.destination.name,
            contentScale = ContentScale.Crop,
            modifier = Modifier.fillMaxSize(),
        )
    } else {
        PhotoUnavailable(Modifier.fillMaxSize())
    }
}

/**
 * Photo credit for the front card, the same control as the destination photo pager: a small info
 * button on the photo that opens the attribution and licence. Nothing is drawn without a credit.
 */
@Composable
internal fun PhotoCreditButton(photo: Photo, modifier: Modifier = Modifier) {
    val lines = photo.creditLines()
    if (lines.isEmpty()) return
    var open by remember(photo) { mutableStateOf(false) }
    val label = stringResource(R.string.hidden_gems_photo_credit)
    IconButton(onClick = { open = true }, modifier = modifier.testTag(PHOTO_CREDIT_TAG)) {
        Icon(Icons.Outlined.Info, label, tint = Color.White,
            modifier = Modifier.background(Color(0x99000000), CircleShape).padding(5.dp))
    }
    if (open) {
        AlertDialog(
            onDismissRequest = { open = false },
            title = { Text(label) },
            text = { Text(lines.joinToString("\n"), Modifier.verticalScroll(rememberScrollState())) },
            confirmButton = { TextButton(onClick = { open = false }) { Text(stringResource(android.R.string.ok)) } },
        )
    }
}

@Composable
private fun BoxScope.EndOfStack(onRestart: () -> Unit) {
    Column(
        Modifier.align(Alignment.Center).padding(24.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Text(stringResource(R.string.hidden_gems_end_title), style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
        RovaPrimaryButton(text = stringResource(R.string.hidden_gems_restart), onClick = onRestart)
    }
}

/** Reference action bar: ← Skip | ↑ Save | ↓ Unsave, matching the swipe directions. */
@Composable
private fun ActionRow(enabled: Boolean, onSkip: () -> Unit, onSave: () -> Unit, onUnsave: () -> Unit) {
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 24.dp, vertical = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.SpaceEvenly,
    ) {
        ActionButton(Icons.AutoMirrored.Outlined.ArrowBack, stringResource(R.string.hidden_gems_skip), enabled, onSkip)
        Divider()
        ActionButton(Icons.Outlined.ArrowUpward, stringResource(R.string.hidden_gems_save), enabled, onSave)
        Divider()
        ActionButton(Icons.Outlined.ArrowDownward, stringResource(R.string.hidden_gems_unsave), enabled, onUnsave)
    }
}

@Composable
private fun Divider() {
    Box(Modifier.width(1.dp).height(28.dp).background(RovaTheme.colors.outline))
}

@Composable
private fun ActionButton(icon: ImageVector, label: String, enabled: Boolean, onClick: () -> Unit) {
    val color = if (enabled) RovaTheme.colors.textPrimary else RovaTheme.colors.textSecondary.copy(alpha = 0.5f)
    Row(
        Modifier
            .heightIn(min = 48.dp)
            .clip(RovaTheme.shapes.pill)
            .clickable(enabled = enabled, role = Role.Button, onClick = onClick)
            .padding(horizontal = 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Icon(icon, contentDescription = null, tint = color)
        Text(label, style = RovaTheme.typography.body, color = color)
    }
}
