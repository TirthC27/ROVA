package com.rova.feature.creator

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Check
import androidx.compose.material3.Icon
import androidx.compose.material3.OutlinedIconButton
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.feature.creator.art.FORM_HEADER
import com.rova.feature.creator.art.FormArt
import com.rova.feature.creator.art.STAGE
import com.rova.feature.creator.art.Vignette
import com.rova.feature.creator.art.formFooter
import com.rova.feature.creator.art.formFooterHeight
import com.rova.feature.creator.art.formHeader
import com.rova.feature.creator.art.softSides

private enum class Stage(val label: Int, val heading: Int) {
    Details(R.string.creator_form_details, R.string.creator_form_personal),
    Social(R.string.creator_form_social, R.string.creator_form_social_title),
    Review(R.string.creator_form_review, R.string.creator_form_review_title),
}

@Composable
internal fun CreatorApplicationFormContent(
    state: CreatorApplicationUiState,
    viewModel: CreatorApplicationViewModel,
    reveal: () -> Float,
    close: () -> Unit,
    openTerms: (String) -> Unit,
) {
    var stage by rememberSaveable { mutableStateOf(Stage.Details) }
    var attempted by rememberSaveable { mutableStateOf(false) }
    val focus = LocalFocusManager.current
    fun goTo(next: Stage) {
        focus.clearFocus()
        attempted = false
        stage = next
    }
    fun back() {
        if (stage == Stage.Details) close() else goTo(Stage.entries[stage.ordinal - 1])
    }
    fun advance() {
        val invalid = state.form.errors().any {
            when (it) {
                ApplicationField.FULL_NAME, ApplicationField.EMAIL -> stage == Stage.Details
                ApplicationField.TERMS -> false
                else -> stage == Stage.Social
            }
        }
        val rejected = state.serverFieldErrors.keys.any {
            (it == "full_name" || it == "contact_email") == (stage == Stage.Details)
        }
        if (invalid || rejected) {
            attempted = true
        } else {
            goTo(if (stage == Stage.Details) Stage.Social else Stage.Review)
        }
    }
    BackHandler(enabled = stage != Stage.Details) { back() }
    LaunchedEffect(state.serverFieldErrors) {
        val fields = state.serverFieldErrors.keys
        if (fields.isNotEmpty()) {
            goTo(if ("full_name" in fields || "contact_email" in fields) Stage.Details else Stage.Social)
        }
    }

    val colors = RovaTheme.colors
    val fontScale = LocalDensity.current.fontScale
    val errors = if (attempted) state.form.errors() else state.fieldErrors
    Column(
        Modifier.fillMaxSize().graphicsLayer {
            val shown = reveal()
            alpha = shown
            translationY = size.height * .3f * (1f - shown)
        }.background(colors.background).safeDrawingPadding(),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val inset = (maxWidth * .052f).coerceIn(16.dp, 28.dp)
            val compact = maxHeight < 560.dp
            val narrow = maxWidth / fontScale < 330.dp
            val shortProgress = maxWidth / fontScale < 300.dp
            val scroll = key(stage) { rememberScrollState() }
            var fieldsHeight by remember(stage) { mutableIntStateOf(0) }
            val scene = FormArt.entries[stage.ordinal]
            val artWidth = minOf(maxWidth, 560.dp)
            val wide = maxWidth > artWidth
            val clusterHeight = artWidth * (formFooterHeight(scene) / STAGE)
            // The cluster only appears where it fits whole below the last field: never behind a field,
            // never cropped to a sliver, and out of the way while the keyboard is open.
            val free = maxHeight - with(LocalDensity.current) { fieldsHeight.toDp() }
            val showCluster = fieldsHeight > 0 && free >= clusterHeight + 8.dp
            Box(Modifier.fillMaxWidth().verticalScroll(scroll).heightIn(min = maxHeight)) {
                // Two separate clusters of painted objects: behind the title, and in the free space
                // below the last field. The page itself is the native background throughout.
                key(stage) {
                    Box(Modifier.align(Alignment.TopCenter).width(artWidth), Alignment.TopEnd) {
                        // Stays above the progress labels at any width.
                        val headerWidth = minOf(artWidth, 420.dp)
                        Vignette("header-$stage", Modifier.width(headerWidth).height(headerWidth * (FORM_HEADER / STAGE)).softSides(wide, colors.background)) { formHeader(it, scene) }
                    }
                    if (showCluster) Vignette("footer-$stage", Modifier.align(Alignment.BottomCenter).width(artWidth).height(clusterHeight).softSides(wide, colors.background)) { formFooter(it, scene) }
                }
                Column(
                    Modifier.fillMaxWidth().onSizeChanged { fieldsHeight = it.height }.padding(bottom = 16.dp),
                    horizontalAlignment = Alignment.CenterHorizontally,
                ) {
                    Column(Modifier.widthIn(max = 560.dp).fillMaxWidth()) {
                        CreatorHeader(close = true, back = close)
                        Column(Modifier.padding(horizontal = inset)) {
                            Text(
                                buildAnnotatedString {
                                    append(stringResource(R.string.creator_apply_title_line1))
                                    append(" ")
                                    withStyle(SpanStyle(color = if (colors.isDark) colors.textPrimary else colors.primaryStrong)) {
                                        append(stringResource(R.string.creator_apply_title_line2))
                                    }
                                },
                                style = if (narrow) RovaTheme.typography.headline
                                    else RovaTheme.typography.headline.copy(fontSize = 30.sp, lineHeight = 37.sp),
                                color = colors.textPrimary,
                                modifier = Modifier.semantics { heading() },
                            )
                            Text(
                                stringResource(R.string.creator_apply_subtitle),
                                style = RovaTheme.typography.bodySmall,
                                color = colors.textSecondary,
                            )
                            Spacer(Modifier.height(if (compact) 14.dp else 24.dp))
                            FormProgress(stage, shortProgress)
                            Spacer(Modifier.height(if (compact) 14.dp else 24.dp))
                            Text(
                                stringResource(stage.heading),
                                style = RovaTheme.typography.title,
                                color = colors.textPrimary,
                                modifier = Modifier.semantics { heading() },
                            )
                            Spacer(Modifier.height(if (compact) 10.dp else 16.dp))
                            when (stage) {
                                Stage.Details -> {
                                    if (state.termsVersion == null && state.terms !is UiState.Loading) {
                                        FormError(stringResource(R.string.creator_terms_not_published))
                                    }
                                    PersonalFields(state, viewModel, errors, ::advance)
                                }
                                Stage.Social -> SocialFields(state, viewModel, errors, ::advance)
                                Stage.Review -> ApplicationReview(
                                    state, narrow, openTerms, viewModel::onTermsAccepted,
                                    editDetails = { goTo(Stage.Details) },
                                    editSocial = { goTo(Stage.Social) },
                                )
                            }
                        }
                    }
                }
            }
        }
        BoxWithConstraints(Modifier.widthIn(max = 560.dp).fillMaxWidth().padding(16.dp, 10.dp)) {
            val review = stage == Stage.Review
            val iconOnly = maxWidth / fontScale < if (review) 330.dp else 290.dp
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                val backLabel = stringResource(R.string.creator_form_back)
                if (iconOnly) {
                    OutlinedIconButton(onClick = ::back, modifier = Modifier.size(48.dp)) {
                        Icon(Icons.AutoMirrored.Filled.ArrowBack, backLabel, tint = colors.textAccent)
                    }
                } else {
                    RovaSecondaryButton(backLabel, ::back, leadingIcon = Icons.AutoMirrored.Filled.ArrowBack)
                }
                if (review) {
                    RovaPrimaryButton(
                        stringResource(R.string.creator_submit), viewModel::submit,
                        modifier = Modifier.weight(1f), enabled = state.canSubmit,
                    )
                } else {
                    RovaPrimaryButton(
                        stringResource(R.string.creator_form_continue), ::advance,
                        modifier = Modifier.weight(1f),
                        trailingIcon = if (iconOnly) null else Icons.AutoMirrored.Filled.ArrowForward,
                    )
                }
            }
        }
    }
}

@Composable
private fun FormProgress(stage: Stage, small: Boolean) {
    val colors = RovaTheme.colors
    val step = stringResource(R.string.creator_form_step, stage.ordinal + 1)
    if (small) {
        Text(step, style = RovaTheme.typography.label, color = colors.textAccent)
        Spacer(Modifier.height(6.dp))
    }
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        Stage.entries.forEach { item ->
            val active = item == stage
            val complete = item < stage
            val status = stringResource(
                when {
                    complete -> R.string.creator_form_completed
                    active -> R.string.creator_form_current
                    else -> R.string.creator_form_upcoming
                },
            )
            val label = stringResource(item.label)
            Column(
                Modifier.weight(if (item == Stage.Social) 1.35f else 1f).clearAndSetSemantics {
                    contentDescription = label
                    stateDescription = status
                },
            ) {
                Box(
                    Modifier.fillMaxWidth().height(4.dp).background(
                        when {
                            active -> colors.primaryStrong
                            complete -> colors.primaryStrong.copy(alpha = .55f)
                            else -> colors.outline
                        },
                        RoundedCornerShape(2.dp),
                    ),
                )
                if (!small) {
                    Row(Modifier.padding(top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
                        if (complete) {
                            Icon(Icons.Default.Check, null, Modifier.size(16.dp), tint = colors.primaryStrong)
                            Spacer(Modifier.width(3.dp))
                        }
                        Text(
                            label,
                            style = if (active) RovaTheme.typography.label else RovaTheme.typography.bodySmall,
                            color = if (active || complete) colors.primaryStrong else colors.textSecondary,
                        )
                    }
                }
            }
        }
    }
}
