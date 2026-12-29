package com.rova.feature.creator

import androidx.activity.compose.BackHandler
import com.rova.core.designsystem.component.RovaSkeleton
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.rotate
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.graphics.*
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.layout.layout
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.*
import androidx.compose.ui.text.*
import androidx.compose.ui.text.font.*
import androidx.compose.ui.unit.*
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import com.rova.feature.creator.art.*

// Lettering and touch targets use the artwork's 891-wide space. All layers share a single scale.
internal class Scene(val width: Dp, val alpine: Boolean, val night: Boolean) {
    fun u(value: Int) = width * (value / 891f)
    fun u(value: Float) = width * (value / STAGE)
    val height = u(PROGRAMME_HEIGHT)
    val winter = alpine && night
    fun Modifier.at(x: Int, y: Int, w: Int, h: Int) =
        offset(u(x), u(y)).size(u(w), u(h))
}

@Composable
internal fun ProgrammeStory(
    capacity: String?,
    threshold: String?,
    back: () -> Unit,
    showApply: Boolean,
    canApply: Boolean,
    apply: () -> Unit,
    terms: (() -> Unit)?,
    status: @Composable () -> Unit,
) {
    val colors = RovaTheme.colors
    val alpine = RovaTheme.visualTheme == VisualTheme.MOUNTAIN
    val scroll = rememberScrollState()
    val largeText = LocalDensity.current.fontScale > 1.15f
    var selected by remember { mutableIntStateOf(-1) }
    BackHandler(selected >= 0) { selected = -1 }
    LaunchedEffect(scroll.isScrollInProgress) {
        if (scroll.isScrollInProgress) selected = -1
    }
    val mood = rememberMood()
    // Scenery runs on behind the navigation bar; only controls and text keep clear of it.
    val barHeight = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
    val dismiss = if (selected < 0) Modifier else Modifier.pointerInput(Unit) {
        // Handle unconsumed taps in the host window as well as Popup outside events.
        detectTapGestures { selected = -1 }
    }
    // The landscape header lies over the top of the sky. Larger type keeps its list clear of the ridges.
    val headerPad = if (largeText) FrameHeaderHeight else FrameHeaderSolid
    // The status column already keeps clear of the navigation bar, so the footer then needs no bar fill.
    var hasStatus by remember { mutableStateOf(false) }
    Box(Modifier.fillMaxSize()) {
    Column(Modifier.fillMaxSize().padding(top = headerPad).then(dismiss)) {
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth(), contentAlignment = Alignment.TopCenter) {
            // Fill tall handsets by trimming only the outer foliage. Never stretch the landscape.
            val viewport = maxHeight
            val ratio = PROGRAMME_HEIGHT / STAGE
            // Scale from the full height, so the header shifts the scenery down without shrinking it.
            val artWidth = ((maxHeight + headerPad) / ratio).coerceIn(maxWidth, maxWidth * 1.075f)
            val scene = Scene(minOf(artWidth, 540.dp), alpine, colors.isDark)
            val wide = maxWidth > scene.width
            Column(Modifier.width(scene.width).verticalScroll(scroll), horizontalAlignment = Alignment.CenterHorizontally) {
                if (largeText) {
                    Column(Modifier.padding(horizontal = 20.dp, vertical = 8.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                        Text(programTitle(if (colors.isDark) colors.textPrimary else colors.primaryStrong), style = RovaTheme.typography.headline,
                            color = colors.textPrimary, modifier = Modifier.semantics { heading() })
                        Text(stringResource(R.string.creator_tagline), color = colors.textPrimary)
                        if (capacity == null) RovaSkeleton(Modifier.width(175.dp).height(22.dp))
                        else Text(stringResource(R.string.creator_spots, capacity), color = colors.textAccent, fontWeight = FontWeight.Bold)
                        Text(stringResource(R.string.creator_benefit_plus), color = colors.textPrimary)
                        Text(stringResource(R.string.creator_benefit_trip), color = colors.textPrimary)
                    }
                }
                with(scene) {
                    // Larger type reflows above the scenery. Scroll past the empty sky in that mode.
                    val trim = if (largeText) u(192) else 0.dp
                    // A short handset can lose the foreground below the dog, without
                    // shrinking the type, signs or controls. Scroll when even that won't fit.
                    val minHeight = minOf(height, u(1500) + 68.dp + barHeight)
                    val end = if (largeText) height else viewport.coerceIn(minHeight, height)
                    // A handset taller than the scenery gets a little more open sky, so the ground still
                    // reaches the bottom of the screen.
                    if (!largeText) Spacer(Modifier.height((viewport - height).coerceIn(0.dp, 96.dp)))
                    Box(Modifier.fillMaxWidth().height(end - trim).clipToBounds()) {
                        val pixels = with(LocalDensity.current) { width.roundToPx() }
                        val art = rememberStageArt("programme", pixels, mood) { programme(mood) }
                        val readyArt = art.takeIf { threshold != null }
                        val reveal = rememberReveal(readyArt)
                        val showingSkeleton by remember(reveal) { derivedStateOf { reveal.value < 1f } }
                        val lights = rememberSceneLights()
                        Box(Modifier.requiredSize(width, height).offset(y = (height - end - trim) / 2)) {
                            if (showingSkeleton) StorySkeleton(reveal)
                            Stage(readyArt, reveal, Modifier.matchParentSize().softSides(wide, colors.background).testTag("creator-landscape")) { group ->
                                // In large type the benefits are a list above the scenery, without their icons.
                                if (group == "benefits") (if (largeText) 0f else 1f)
                                else lights.firstOrNull { it.group == group }?.level?.value ?: 1f
                            }
                            if (!largeText) ProgrammeDetails(capacity, reveal)
                            val ink = colors.textPrimary
                            Lettering(stringResource(R.string.creator_how), 236, 830, 241, 43, ink, italic = true, heading = true)
                            if (art != null && threshold != null) {
                                LightSwitches(lights)
                                TrailSigns(threshold, selected, reveal) { selected = it }
                            }
                        }
                        if (largeText) {
                            Box(Modifier.fillMaxWidth().height(u(142)).background(Brush.verticalGradient(
                                0f to colors.background, .45f to colors.background, 1f to colors.background.copy(alpha = 0f),
                            )))
                        }
                        LandscapeFooter(if (hasStatus) 0.dp else barHeight, Modifier.align(Alignment.BottomCenter))
                        if (showApply) {
                            Box(Modifier.align(Alignment.BottomCenter).navigationBarsPadding()
                                .padding(bottom = minOf(u(41), (end - barHeight - u(1500) - 52.dp).coerceAtLeast(8.dp)))) {
                                WoodenApply(canApply, apply)
                            }
                        }
                    }
                }
                if (terms != null) {
                    TextButton(onClick = terms) { Text(stringResource(R.string.creator_terms_link), color = colors.textAccent) }
                }
            }
        }
        // Status and withdrawal must remain visible even when the artwork scrolls.
        Column(Modifier.clearOfBar(barHeight).onSizeChanged { hasStatus = it.height > 0 }.fillMaxWidth().heightIn(max = 192.dp).verticalScroll(rememberScrollState())
            .padding(horizontal = 20.dp)) { status() }
    }
    LandscapeHeader(back)
    }
}

/** Leaves room for the navigation bar below the status text, and takes none when there is no status. */
private fun Modifier.clearOfBar(bar: Dp) = layout { measurable, constraints ->
    val child = measurable.measure(constraints)
    layout(child.width, if (child.height == 0) 0 else child.height + bar.roundToPx()) { child.place(0, 0) }
}

@Composable
private fun programTitle(accent: Color) = buildAnnotatedString {
    append(stringResource(R.string.creator_title_line1))
    append(" ")
    withStyle(SpanStyle(color = accent)) { append(stringResource(R.string.creator_title_line2)) }
}

/** Only unavailable parts get placeholders. The header, introduction and benefits stay put. */
@Composable
private fun Scene.StorySkeleton(reveal: State<Float>) {
    val loading = stringResource(R.string.creator_loading)
    Box(Modifier.fillMaxSize().testTag("creator-loading").semantics {
        contentDescription = loading
        progressBarRangeInfo = ProgressBarRangeInfo.Indeterminate
    }) {
        signSpecs.forEach { sign ->
            RovaSkeleton(Modifier.offset(u(sign.x), u(sign.y)).size(u(sign.w), u(sign.h))
                .graphicsLayer { alpha = 1f - reveal.value })
        }
    }
}

@Composable
private fun Scene.ProgrammeDetails(capacity: String?, reveal: State<Float>) {
    val colors = RovaTheme.colors
    val ink = colors.textPrimary
    // Sampled from the ink of the four illustrated postcards.
    val accent = when {
        winter -> Color(0xFFBDEF9E)
        alpine -> Color(0xFF526528)
        night -> Color(0xFFFF7051)
        else -> Color(0xFFB43D16)
    }
    val title = programTitle(if (night) ink else accent)
    Lettering(title.text, 362, 143, 596, 79, ink, heading = true, richText = title)
    val intro = stringResource(R.string.creator_story_intro).lines()
    Lettering(intro.first(), 335, 211, 483, 36, ink, serif = false)
    Lettering(intro.last(), 257, 249, 326, 36, ink, serif = false)
    if (alpine || !night) {
        val stamp = if (alpine) listOf("ROVA", "CREATOR", "PROGRAM") else listOf("TRAVEL", "WITH", "ROVA")
        // Printed on the stamp, so it arrives with it.
        Box(Modifier.fillMaxSize().graphicsLayer { alpha = reveal.value }) { stamp.forEachIndexed { i, text ->
            Lettering(text, 740 + i * 4, 163 + i * 17, text.length * 10, 16, if (alpine) Color(0xFF2F3D1C) else accent, angle = -14f)
        } }
    }
    if (capacity == null) {
        RovaSkeleton(Modifier.at(502, 297, 330, 54))
    } else {
        val spots = stringResource(R.string.creator_spots, capacity)
        Lettering(capacity, 552, 321, 112, 70, accent, italic = true)
        Lettering(spots.removePrefix(capacity).trim(), 731, 323, 229, 39, ink)
        Canvas(Modifier.at(525, 349, 300, 37)) {
            val w = size.width
            val h = size.height
            drawPath(Path().apply {
                moveTo(0f, h)
                cubicTo(w*.34f, -h*.72f, w*.79f, h*.91f, w, h*.1f)
                cubicTo(w*.81f, h*1.14f, w*.47f, -h*.46f, 0f, h)
            }, accent)
        }
    }
    val y = 438
    val plus = stringResource(R.string.creator_story_plus).lines()
    val trip = stringResource(R.string.creator_story_trip).lines()
    Lettering(plus[0], 726, y - 17, 216, 34, ink, serif = false)
    Lettering(plus[1], 693, y + 19, 152, 34, ink, serif = false)
    Lettering(trip[0], 694, y + 84, 150, 34, ink, serif = false)
    Lettering(trip[1], 732, y + 119, 226, 34, ink, serif = false)
    Lettering(trip[2], 697, y + 154, 156, 34, ink, serif = false)
}

/** Fit type to its painted location, preserving real text, font outlines and semantics. */
@Composable
internal fun Scene.Lettering(
    label: String, x: Int, y: Int, w: Int, size: Int, ink: Color,
    angle: Float = 0f, serif: Boolean = true, italic: Boolean = false, heading: Boolean = false, richText: AnnotatedString? = null,
) {
    val text = richText ?: AnnotatedString(label)
    val font = with(LocalDensity.current) { u(size).toSp() }
    Layout(modifier = Modifier.at(x - w/2, y - size, w, 2 * size).rotate(angle).then(
        if (y > 850 || size <= 25) Modifier.clearAndSetSemantics {}
        else Modifier.semantics { if (heading) heading() },
    ), content = {
        Text(text, color = ink, fontSize = font, lineHeight = font * 1.25f,
            fontFamily = if (serif) FontFamily.Serif else FontFamily.SansSerif,
            fontWeight = if (serif) FontWeight.Bold else FontWeight.Medium,
            fontStyle = if (italic) FontStyle.Italic else FontStyle.Normal, softWrap = false)
    }) { children, constraints ->
        val child = children.single().measure(Constraints())
        val fit = (constraints.maxWidth.toFloat() / child.width.coerceAtLeast(1)).coerceAtMost(1.15f)
        layout(constraints.maxWidth, constraints.maxHeight) {
            child.placeWithLayer((constraints.maxWidth - child.width) / 2, (constraints.maxHeight - child.height) / 2) {
                scaleX = fit
            }
        }
    }
}
