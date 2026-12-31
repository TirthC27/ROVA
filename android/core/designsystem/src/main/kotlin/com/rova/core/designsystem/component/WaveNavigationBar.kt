package com.rova.core.designsystem.component

import androidx.compose.animation.core.AnimationSpec
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.spring
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.navigationBars
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.windowInsetsPadding
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.text.BasicText
import androidx.compose.material3.ripple
import androidx.compose.runtime.Composable
import androidx.compose.runtime.Immutable
import androidx.compose.runtime.ReadOnlyComposable
import androidx.compose.runtime.State
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.CacheDrawScope
import androidx.compose.ui.draw.DrawResult
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.ClipOp
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.drawscope.DrawScope
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.lerp
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.VectorPainter
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.LayoutDirection
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.ceil
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.sin

/** Decorative hairline drawn with [RovaNavigationBar]: Mountain ridge or Beach shoreline. */
enum class RovaNavigationContour { MountainRidge, Shoreline, None }

/** Colours of [RovaNavigationBar]. The theming layer supplies these from Rova theme tokens. */
@Immutable
data class RovaNavigationBarColors(
    /** The bar fill below the wave edge. */
    val container: Color,
    /** The floating selected circle. */
    val indicator: Color,
    /** Icon inside the circle. */
    val selectedIcon: Color,
    /** Icons resting on the bar. */
    val unselectedIcon: Color,
    val selectedLabel: Color,
    val unselectedLabel: Color,
    /** Hairline contour (ridge or shoreline). Pass a translucent colour for a subtler line. */
    val contour: Color,
)

/** One tab. [label] is always shown and is the accessible name of the tab. */
@Immutable
data class RovaNavigationDestination(val label: String, val icon: ImageVector)

object RovaNavigationBarDefaults {
    /** Diameter of the floating selected circle. */
    val IndicatorDiameter: Dp = IndicatorRadius * 2

    /**
     * Height of the band at the top of the bar where the wave edge rests (its baseline). Above
     * the baseline the bar is transparent except for the circle, the shoulders of the valley and
     * the Beach shoreline, so screen content may be laid out under this band.
     */
    val Overhang: Dp = BaselineY

    /**
     * Colour roles for the active theme, all from existing Rova tokens. The selected circle uses
     * the app's selected-state pair (primaryStrong / onPrimary, as in the segmented control). The
     * decorative contour uses the theme's illustration colour: foliage in Mountain, water in Beach.
     */
    @Composable
    @ReadOnlyComposable
    fun colors(
        container: Color = RovaTheme.colors.surfaceCard,
        indicator: Color = RovaTheme.colors.primaryStrong,
        selectedIcon: Color = RovaTheme.colors.onPrimary,
        unselectedIcon: Color = RovaTheme.colors.textPrimary,
        selectedLabel: Color = RovaTheme.colors.textPrimary,
        unselectedLabel: Color = RovaTheme.colors.textPrimary,
        contour: Color = accent().copy(alpha = if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) 0.45f else 0.7f),
    ): RovaNavigationBarColors = RovaNavigationBarColors(
        container = container,
        indicator = indicator,
        selectedIcon = selectedIcon,
        unselectedIcon = unselectedIcon,
        selectedLabel = selectedLabel,
        unselectedLabel = unselectedLabel,
        contour = contour,
    )

    /** Ridge for Mountain, shoreline for Beach. */
    @Composable
    @ReadOnlyComposable
    fun contour(): RovaNavigationContour = when (RovaTheme.visualTheme) {
        VisualTheme.MOUNTAIN -> RovaNavigationContour.MountainRidge
        VisualTheme.BEACH -> RovaNavigationContour.Shoreline
    }

    @Composable
    @ReadOnlyComposable
    private fun accent(): Color = when (RovaTheme.visualTheme) {
        VisualTheme.MOUNTAIN -> RovaTheme.colors.illustrationFoliage
        VisualTheme.BEACH -> RovaTheme.colors.illustrationWater
    }
}

/**
 * Bottom bar from the approved Mountain/Beach navigation mockup: one flat fill whose top edge is a
 * continuous Bézier wave with a rounded valley under the selected tab, a compact floating circle
 * resting in the valley (screen background shows in the gap) and stationary labels on one
 * baseline. The valley, its shoulders and the circle share one spring-animated position, so they
 * move together and rapid taps simply retarget the spring. Everything is drawn with Canvas/Path
 * and vector icons; animation is read in the draw phase only (no recomposition per frame) and the
 * layout never depends on the selection. Applies [windowInsets] itself and fills behind them.
 */
@Composable
fun RovaNavigationBar(
    destinations: List<RovaNavigationDestination>,
    selectedIndex: Int,
    onSelect: (Int) -> Unit,
    modifier: Modifier = Modifier,
    colors: RovaNavigationBarColors = RovaNavigationBarDefaults.colors(),
    contour: RovaNavigationContour = RovaNavigationBarDefaults.contour(),
    windowInsets: WindowInsets = WindowInsets.navigationBars,
) {
    val count = destinations.size
    if (count == 0) return
    val selected = selectedIndex.coerceIn(0, count - 1)
    val spec: AnimationSpec<Float> = if (RovaTheme.motion.reducedMotion) snap() else IndicatorSpring
    val position = animateFloatAsState(selected.toFloat(), spec, label = "navIndicatorPosition")
    // Per-tab selection weight: drives the icon carried in the circle and the label colour.
    val selection = List(count) { index ->
        animateFloatAsState(if (index == selected) 1f else 0f, spec, label = "navSelection")
    }
    val painters = List(count) { index -> rememberVectorPainter(destinations[index].icon) }
    val wave = WaveState(position, selection)
    val labelStyle = RovaTheme.typography.labelSmall.copy(textAlign = TextAlign.Center)

    Box(modifier.fillMaxWidth().windowInsetsPadding(windowInsets)) {
        Row(
            Modifier
                .fillMaxWidth()
                .drawWithCache { drawWave(wave, painters, colors, contour, windowInsets) }
                .padding(horizontal = ItemsInset)
                .selectableGroup(),
        ) {
            destinations.forEachIndexed { index, destination ->
                Box(
                    Modifier
                        .weight(1f)
                        .selectable(
                            selected = index == selected,
                            onClick = { onSelect(index) },
                            role = Role.Tab,
                            interactionSource = null,
                            indication = ripple(bounded = false, radius = RippleRadius),
                        )
                        .padding(start = 2.dp, end = 2.dp, top = LabelTop, bottom = LabelBottomPadding),
                    contentAlignment = Alignment.TopCenter,
                ) {
                    BasicText(
                        text = destination.label,
                        style = labelStyle,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis,
                        color = { lerp(colors.unselectedLabel, colors.selectedLabel, wave.selection(index)) },
                    )
                }
            }
        }
    }
}

/** Animated values; read only from draw lambdas. */
private class WaveState(val position: State<Float>, val selection: List<State<Float>>) {
    /** 1 when the circle is centred on [index], falling to 0 one tab away. */
    fun proximity(index: Int): Float = (1f - abs(position.value - index)).coerceIn(0f, 1f)

    /** Spring-animated selection of [index]: 1 selected, 0 not. */
    fun selection(index: Int): Float = selection[index].value.coerceIn(0f, 1f)

    /**
     * Opacity of [index]'s icon inside the circle. The old icon is gone before the new one
     * appears (both hidden around the midpoint), so two icons never overlap in the circle.
     */
    fun riderAlpha(index: Int): Float = ((selection(index) - 0.5f) / 0.35f).coerceIn(0f, 1f)
}

private fun CacheDrawScope.drawWave(
    wave: WaveState,
    painters: List<VectorPainter>,
    colors: RovaNavigationBarColors,
    contour: RovaNavigationContour,
    insets: WindowInsets,
): DrawResult {
    val geometry = WaveGeometry(this, size.width, ItemsInset.toPx(), painters.size, layoutDirection == LayoutDirection.Rtl)
    val fill = Path()
    val line = Path()
    val hole = Path()
    val hairline = Stroke(width = ContourWidth.toPx(), cap = StrokeCap.Round)
    val iconSize = IconSize.toPx()
    val circleRadius = IndicatorRadius.toPx()
    val circleY = CircleCenterY.toPx()
    val restY = RestIconCenterY.toPx()
    val shoreOffset = ShoreOffset.toPx()
    val holeMargin = ShoreHoleMargin.toPx()
    // The ridge runs below the labels (their height follows font scale), into the inset area.
    val ridgeTop = size.height - LabelBottomPadding.toPx()
    val ridgeInset = 3.dp.toPx()
    val unselectedFilter = ColorFilter.tint(colors.unselectedIcon)
    val selectedFilter = ColorFilter.tint(colors.selectedIcon)
    val width = size.width
    val brush = when (contour) {
        RovaNavigationContour.MountainRidge -> Brush.horizontalGradient(
            0f to colors.contour, 0.3f to colors.contour, 0.5f to Color.Transparent, startX = 0f, endX = width,
        )
        RovaNavigationContour.Shoreline -> Brush.horizontalGradient(
            0.45f to Color.Transparent, 0.62f to colors.contour, 1f to colors.contour, startX = 0f, endX = width,
        )
        RovaNavigationContour.None -> null
    }
    var ridgeBottom = Float.NaN

    return onDrawBehind {
        val pos = wave.position.value
        val left = insets.getLeft(this, layoutDirection).toFloat()
        val right = insets.getRight(this, layoutDirection).toFloat()
        val bottom = size.height + insets.getBottom(this)
        val cx = geometry.centerX(pos)
        val phase = UndulationPhase + pos * UndulationPhasePerTab
        val x0 = -left
        val x1 = width + right

        fill.rewind()
        geometry.traceEdge(fill, x0, x1, cx, phase, dentScale = 1f, offset = 0f)
        fill.lineTo(x1, bottom)
        fill.lineTo(x0, bottom)
        fill.close()
        drawPath(fill, colors.container)

        when (contour) {
            RovaNavigationContour.MountainRidge -> {
                if (bottom != ridgeBottom) {
                    ridgeBottom = bottom
                    line.rewind()
                    traceRidge(line, width, ridgeTop, bottom - ridgeInset)
                }
                drawPath(line, brush!!, style = hairline)
            }
            RovaNavigationContour.Shoreline -> {
                // Follows the edge without the valley, a few dp above it, and passes behind the circle.
                line.rewind()
                geometry.traceEdge(line, width * 0.45f, x1, cx, phase, dentScale = 0f, offset = -shoreOffset)
                hole.rewind()
                hole.addOval(Rect(Offset(cx, circleY), circleRadius + holeMargin))
                clipPath(hole, ClipOp.Difference) { drawPath(line, brush!!, style = hairline) }
            }
            RovaNavigationContour.None -> Unit
        }

        // Resting icons stay in their columns and are drawn under the circle: as the circle
        // reaches a column its icon rises into it and fades, and drops back out as it leaves.
        for (index in painters.indices) {
            val proximity = wave.proximity(index)
            val y = restY + (circleY - restY) * proximity
            val alpha = (1f - RestFadeRate * proximity).coerceIn(0f, 1f)
            drawIcon(painters[index], geometry.centerX(index.toFloat()), y, iconSize, alpha, unselectedFilter)
        }
        drawCircle(colors.indicator, circleRadius, Offset(cx, circleY))
        // The circle carries the selected icon, cross-fading from the previous tab's icon.
        for (index in painters.indices) {
            drawIcon(painters[index], cx, circleY, iconSize, wave.riderAlpha(index), selectedFilter)
        }
    }
}

private fun DrawScope.drawIcon(painter: VectorPainter, cx: Float, cy: Float, size: Float, alpha: Float, filter: ColorFilter) {
    if (alpha <= 0f) return
    translate(cx - size / 2f, cy - size / 2f) {
        with(painter) { draw(Size(size, size), alpha, filter) }
    }
}

/**
 * Top edge of the bar as a function of x: a gently undulating baseline, a Gaussian valley centred
 * on the circle and two soft Gaussian shoulders either side of it. The edge is traced as cubic
 * Bézier (Hermite) segments with exact tangents, so it is smooth at every animated position.
 */
private class WaveGeometry(
    density: androidx.compose.ui.unit.Density,
    private val width: Float,
    private val inset: Float,
    count: Int,
    private val rtl: Boolean,
) {
    private val itemWidth = (width - 2f * inset) / count
    private val baseline: Float
    private val depth: Float
    private val sigma: Float
    private val shoulderHeight: Float
    private val shoulderOffset: Float
    private val shoulderSigma: Float
    private val amplitude: Float
    private val waveNumber: Float
    private val step: Float

    init {
        with(density) {
            baseline = BaselineY.toPx()
            depth = ValleyDepth.toPx()
            sigma = ValleySigma.toPx()
            shoulderHeight = ShoulderHeight.toPx()
            shoulderOffset = ShoulderOffset.toPx()
            shoulderSigma = ShoulderSigma.toPx()
            amplitude = UndulationAmplitude.toPx()
            step = KnotSpacing.toPx()
        }
        waveNumber = (2.0 * PI / (UndulationWavelengthFraction * width)).toFloat()
    }

    private var y = 0f
    private var slope = 0f

    fun centerX(position: Float): Float {
        val x = inset + (position + 0.5f) * itemWidth
        return if (rtl) width - x else x
    }

    /** Appends the edge from [x0] to [x1] to [path], starting with a moveTo. */
    fun traceEdge(path: Path, x0: Float, x1: Float, cx: Float, phase: Float, dentScale: Float, offset: Float) {
        val segments = max(1, ceil((x1 - x0) / step).toInt())
        val dx = (x1 - x0) / segments
        val third = dx / 3f
        evaluate(x0, cx, phase, dentScale)
        var xa = x0
        var ya = y + offset
        var ma = slope
        path.moveTo(xa, ya)
        for (i in 1..segments) {
            val xb = x0 + i * dx
            evaluate(xb, cx, phase, dentScale)
            val yb = y + offset
            val mb = slope
            path.cubicTo(xa + third, ya + ma * third, xb - third, yb - mb * third, xb, yb)
            xa = xb
            ya = yb
            ma = mb
        }
    }

    /** Sets [y] and [slope] (dy/dx) at [x]. */
    private fun evaluate(x: Float, cx: Float, phase: Float, dentScale: Float) {
        val u0 = (x - cx) / sigma
        val g0 = exp(-u0 * u0)
        val dg0 = -2f * u0 * g0 / sigma
        val u1 = (x - cx - shoulderOffset) / shoulderSigma
        val g1 = exp(-u1 * u1)
        val u2 = (x - cx + shoulderOffset) / shoulderSigma
        val g2 = exp(-u2 * u2)
        val dShoulders = (-2f * u1 * g1 - 2f * u2 * g2) / shoulderSigma
        val angle = waveNumber * x + phase
        val s = sin(angle)
        // The undulation fades out inside the valley so the gap under the circle stays constant.
        val ripple = amplitude * s * (1f - g0)
        val dRipple = amplitude * (waveNumber * cos(angle) * (1f - g0) - s * dg0)
        y = baseline + ripple + dentScale * depth * g0 - shoulderHeight * (g1 + g2)
        slope = dRipple + dentScale * depth * dg0 - shoulderHeight * dShoulders
    }
}

/** A soft ridge line through the lower-left of the bar (Catmull-Rom through fixed points). */
private fun traceRidge(path: Path, width: Float, top: Float, bottom: Float) {
    val band = bottom - top
    val n = RidgePoints.size / 2
    fun px(i: Int) = RidgePoints[2 * i.coerceIn(0, n - 1)] * width
    fun py(i: Int) = top + RidgePoints[2 * i.coerceIn(0, n - 1) + 1] * band
    path.moveTo(px(0), py(0))
    for (i in 0 until n - 1) {
        path.cubicTo(
            px(i) + (px(i + 1) - px(i - 1)) / 6f, py(i) + (py(i + 1) - py(i - 1)) / 6f,
            px(i + 1) - (px(i + 2) - px(i)) / 6f, py(i + 1) - (py(i + 2) - py(i)) / 6f,
            px(i + 1), py(i + 1),
        )
    }
}

// x as a fraction of the bar width, y as a fraction of the band below the labels.
private val RidgePoints = floatArrayOf(
    -0.02f, 0.6f,
    0.05f, 0.3f,
    0.1f, 0.05f,
    0.15f, 0.4f,
    0.2f, 0.22f,
    0.26f, 0.58f,
    0.32f, 0.46f,
    0.41f, 0.82f,
    0.5f, 0.96f,
)

// Spring with a small (~1%) overshoot: natural, no visible bounce. Retargets keep velocity.
private val IndicatorSpring = spring<Float>(dampingRatio = 0.82f, stiffness = 380f)

// Vertical layout, from the top of the bar (above the navigation-bar inset).
private val IndicatorRadius = 25.dp
private val CircleCenterY = 29.dp // circle top 4 dp below the bar top
private val ValleyGap = 5.dp // background visible between circle and valley floor
private val ValleyDepth = 36.dp
private val BaselineY = CircleCenterY + IndicatorRadius + ValleyGap - ValleyDepth // 23 dp
private val RestIconCenterY = 45.dp
private val LabelTop = 62.dp
private val LabelBottomPadding = 8.dp

// Wave shape.
private val ValleySigma = 56.dp
private val ShoulderHeight = 10.dp
private val ShoulderOffset = 78.dp
private val ShoulderSigma = 42.dp
private val UndulationAmplitude = 1.8.dp
private const val UndulationWavelengthFraction = 0.62f
private const val UndulationPhase = 0.6f
private const val UndulationPhasePerTab = 0.8f
private val KnotSpacing = 8.dp

private val ItemsInset = 16.dp
private val IconSize = 24.dp
private val RippleRadius = 32.dp
private val ContourWidth = 1.dp
private val ShoreOffset = 7.dp
private val ShoreHoleMargin = 3.dp
private const val RestFadeRate = 1.6f // a resting icon is gone before the circle covers it

