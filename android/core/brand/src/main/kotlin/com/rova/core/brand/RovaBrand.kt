package com.rova.core.brand

import androidx.compose.foundation.Image
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ColorFilter
import androidx.compose.ui.graphics.ColorMatrix
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.graphics.vector.rememberVectorPainter
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.layout.Layout
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.role
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Sizes and interim proportions. Values marked INTERIM are brand-rules starting points
 * (ROVA_LOGO_AND_BRAND_ASSET_RULES.md §7), not measurements of the masters; the approved
 * values come from [RovaBrandPaths] once imported.
 */
object RovaBrandDefaults {
    /** Main header symbol (brand rules: about 28–32 dp). */
    val MarkHeight: Dp = 30.dp

    /** Header wordmark (brand rules: about 18–24 dp). */
    val WordmarkHeight: Dp = 22.dp
    val LockupHeight: Dp = 30.dp
    val PlusLockupHeight: Dp = 26.dp

    /** INTERIM minimum clear space: one quarter of the symbol height. */
    const val INTERIM_CLEAR_SPACE_RATIO: Float = 0.25f

    /** INTERIM symbol-to-wordmark gap in the horizontal lockup, as a fraction of symbol height. */
    const val INTERIM_LOCKUP_GAP_RATIO: Float = 0.27f

    /** INTERIM wordmark height in the horizontal lockup, as a fraction of symbol height. */
    const val INTERIM_LOCKUP_WORDMARK_HEIGHT_RATIO: Float = 0.75f

    /** Layout reservation for the symbol placeholder only. Not master geometry. */
    const val PLACEHOLDER_SYMBOL_ASPECT_RATIO: Float = 1f

    /** Layout reservation for the wordmark placeholder only. Not master geometry. */
    const val PLACEHOLDER_WORDMARK_ASPECT_RATIO: Float = 4f

    /** "Plus" label cap size and gap, as fractions of the Plus lockup height. */
    const val PLUS_LABEL_SIZE_RATIO: Float = 0.62f
    const val PLUS_GAP_RATIO: Float = 0.3f

    /** Clear space around a mark that is [height] tall. */
    fun clearSpace(height: Dp): Dp = height * (RovaBrandPaths.clearSpaceRatio ?: INTERIM_CLEAR_SPACE_RATIO)

    val symbolAspectRatio: Float get() = RovaBrandPaths.symbol?.aspectRatio ?: PLACEHOLDER_SYMBOL_ASPECT_RATIO
    val wordmarkAspectRatio: Float get() = RovaBrandPaths.wordmark?.aspectRatio ?: PLACEHOLDER_WORDMARK_ASPECT_RATIO
    internal val lockupGapRatio: Float get() = RovaBrandPaths.lockupGapRatio ?: INTERIM_LOCKUP_GAP_RATIO
    internal val lockupWordmarkHeightRatio: Float
        get() = RovaBrandPaths.lockupWordmarkHeightRatio ?: INTERIM_LOCKUP_WORDMARK_HEIGHT_RATIO
}

/**
 * Standalone canonical symbol: main headers (upper left), splash, compact fallback.
 *
 * Decorative by default (hidden from accessibility services). Pass `decorative = false` only
 * when the mark carries meaning (for example it is the only identification on a screen); it
 * is then announced as "ROVA". [clearSpace] is reserved around the artwork; pass 0.dp only
 * when the surrounding layout already guarantees it.
 */
@Composable
fun RovaBrandMark(
    modifier: Modifier = Modifier,
    height: Dp = RovaBrandDefaults.MarkHeight,
    treatment: RovaBrandTreatment = RovaBrandTreatment.Auto,
    decorative: Boolean = true,
    clearSpace: Dp = RovaBrandDefaults.clearSpace(height),
) {
    val colors = rovaBrandColors(treatment)
    val label = stringResource(R.string.rova_brand_content_description)
    Box(modifier.brandSemantics(decorative, label).padding(clearSpace)) {
        SymbolArtwork(height = height, color = colors.symbol)
    }
}

/**
 * Canonical custom wordmark, never a typed string. When the width available cannot hold it,
 * the compact symbol-only treatment is shown instead of squeezing or wrapping the wordmark.
 */
@Composable
fun RovaWordmark(
    modifier: Modifier = Modifier,
    height: Dp = RovaBrandDefaults.WordmarkHeight,
    treatment: RovaBrandTreatment = RovaBrandTreatment.Auto,
    decorative: Boolean = true,
    clearSpace: Dp = RovaBrandDefaults.clearSpace(height),
) {
    val colors = rovaBrandColors(treatment)
    val label = stringResource(R.string.rova_brand_content_description)
    FullOrCompact(
        modifier = modifier.brandSemantics(decorative, label).padding(clearSpace),
        full = { WordmarkArtwork(height = height, color = colors.wordmark) },
        compact = { SymbolArtwork(height = height, color = colors.symbol) },
    )
}

/**
 * Horizontal lockup: symbol and wordmark with fixed spacing (approved spacing from
 * [RovaBrandPaths], interim until imported). Falls back to the symbol when it does not fit.
 * [height] is the symbol height.
 */
@Composable
fun RovaBrandLockup(
    modifier: Modifier = Modifier,
    height: Dp = RovaBrandDefaults.LockupHeight,
    treatment: RovaBrandTreatment = RovaBrandTreatment.Auto,
    decorative: Boolean = true,
    clearSpace: Dp = RovaBrandDefaults.clearSpace(height),
) {
    val colors = rovaBrandColors(treatment)
    val label = stringResource(R.string.rova_brand_content_description)
    FullOrCompact(
        modifier = modifier.brandSemantics(decorative, label).padding(clearSpace),
        full = { LockupArtwork(height = height, colors = colors) },
        compact = { SymbolArtwork(height = height, color = colors.symbol) },
    )
}

/**
 * ROVA Plus lockup: the canonical lockup plus a separate "Plus" text label. Never a second
 * premium logo, never "PLUS+" or an invented symbol. Falls back to symbol plus "Plus" when the
 * full lockup does not fit. Announced as "ROVA Plus" when `decorative = false` (for example
 * as the heading of the Plus popups). The label is part of the lockup graphic, so it is sized
 * from [height] rather than the font scale; the accessible name carries the text.
 */
@Composable
fun RovaPlusLockup(
    modifier: Modifier = Modifier,
    height: Dp = RovaBrandDefaults.PlusLockupHeight,
    treatment: RovaBrandTreatment = RovaBrandTreatment.Auto,
    decorative: Boolean = true,
    clearSpace: Dp = RovaBrandDefaults.clearSpace(height),
) {
    val colors = rovaBrandColors(treatment)
    val label = stringResource(R.string.rova_brand_plus_content_description)
    val gap = height * RovaBrandDefaults.PLUS_GAP_RATIO
    FullOrCompact(
        modifier = modifier.brandSemantics(decorative, label).padding(clearSpace),
        full = {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(gap)) {
                LockupArtwork(height = height, colors = colors)
                PlusLabel(height = height, color = colors.wordmark)
            }
        },
        compact = {
            Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(gap)) {
                SymbolArtwork(height = height, color = colors.symbol)
                PlusLabel(height = height, color = colors.wordmark)
            }
        },
    )
}

@Composable
private fun LockupArtwork(height: Dp, colors: RovaBrandColors) {
    Row(
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(height * RovaBrandDefaults.lockupGapRatio),
    ) {
        SymbolArtwork(height = height, color = colors.symbol)
        WordmarkArtwork(height = height * RovaBrandDefaults.lockupWordmarkHeightRatio, color = colors.wordmark)
    }
}

@Composable
private fun SymbolArtwork(height: Dp, color: Color) {
    BrandArtwork(
        geometry = RovaBrandPaths.symbol,
        vectorName = "RovaSymbol",
        placeholderAspectRatio = RovaBrandDefaults.PLACEHOLDER_SYMBOL_ASPECT_RATIO,
        height = height,
        color = color,
        placeholderLabel = stringResource(R.string.rova_brand_pending_short),
    )
}

@Composable
private fun WordmarkArtwork(height: Dp, color: Color) {
    BrandArtwork(
        geometry = RovaBrandPaths.wordmark,
        vectorName = "RovaWordmark",
        placeholderAspectRatio = RovaBrandDefaults.PLACEHOLDER_WORDMARK_ASPECT_RATIO,
        height = height,
        color = color,
        placeholderLabel = stringResource(R.string.rova_brand_pending),
    )
}

@Composable
private fun PlusLabel(height: Dp, color: Color) {
    val fontSize = with(LocalDensity.current) { (height * RovaBrandDefaults.PLUS_LABEL_SIZE_RATIO).toSp() }
    Text(
        text = stringResource(R.string.rova_brand_plus_label),
        style = RovaTheme.typography.technical.copy(fontSize = fontSize, lineHeight = fontSize * 1.2f),
        color = color,
        maxLines = 1,
        softWrap = false,
    )
}

/**
 * Draws [geometry] exactly [height] tall and `height * aspectRatio` wide (aspect-preserving
 * fit, never cropped or stretched), tinted with [color]. Without geometry it uses the approved
 * brand board artwork in the same reserved box. Has no semantics of its own.
 */
@Composable
internal fun BrandArtwork(
    geometry: RovaBrandGeometry?,
    vectorName: String,
    placeholderAspectRatio: Float,
    height: Dp,
    color: Color,
    placeholderLabel: String,
    modifier: Modifier = Modifier,
) {
    val aspectRatio = geometry?.aspectRatio ?: placeholderAspectRatio
    val sized = modifier.size(width = height * aspectRatio, height = height)
    if (geometry != null) {
        val vector = remember(geometry, vectorName) { geometry.toImageVector(vectorName) }
        Image(
            painter = rememberVectorPainter(vector),
            contentDescription = null,
            modifier = sized,
            contentScale = ContentScale.Fit,
            colorFilter = ColorFilter.tint(color),
        )
    } else {
        // The board's monochrome exports use brown ink on ivory. Convert the
        // green channel (39..249) to coverage so the original contours can
        // take the requested theme colour without an opaque rectangle.
        val resource = when (vectorName) {
            "RovaSymbol" -> R.drawable.rova_board_symbol
            "RovaWordmark" -> R.drawable.rova_board_wordmark
            else -> null
        }
        if (resource != null) {
            val tint = remember(color) {
                val scale = 255f * color.alpha / 210f
                ColorFilter.colorMatrix(ColorMatrix(floatArrayOf(
                    0f, 0f, 0f, 0f, color.red * 255f,
                    0f, 0f, 0f, 0f, color.green * 255f,
                    0f, 0f, 0f, 0f, color.blue * 255f,
                    0f, -scale, 0f, 0f, 249f * scale,
                )))
            }
            Image(painterResource(resource), null, sized, colorFilter = tint)
        } else {
            BrandPlaceholder(modifier = sized, height = height, color = color, label = placeholderLabel)
        }
    }
}

/** Labelled stand-in until A-BRAND-01 is resolved. Deliberately not a logo. */
@Composable
private fun BrandPlaceholder(modifier: Modifier, height: Dp, color: Color, label: String) {
    // Sized from the box (not the font scale) so the stand-in never overflows its reservation.
    val fontSize = with(LocalDensity.current) { (height * 0.2f).coerceAtLeast(5.dp).toSp() }
    Box(
        modifier = modifier.border(1.dp, color, RoundedCornerShape(4.dp)),
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = label,
            style = RovaTheme.typography.technical.copy(fontSize = fontSize, lineHeight = fontSize * 1.1f),
            color = color,
            textAlign = TextAlign.Center,
            maxLines = 2,
            overflow = TextOverflow.Clip,
            modifier = Modifier.padding(1.dp),
        )
    }
}

/** Decorative marks are hidden; meaningful marks are one image node with [label]. */
private fun Modifier.brandSemantics(decorative: Boolean, label: String): Modifier =
    if (decorative) {
        clearAndSetSemantics { }
    } else {
        clearAndSetSemantics {
            contentDescription = label
            role = Role.Image
        }
    }

/**
 * Places [full] when it fits the incoming maximum width, otherwise [compact]. Used so a
 * wordmark is replaced by the symbol rather than squeezed, clipped or wrapped.
 */
@Composable
private fun FullOrCompact(
    modifier: Modifier,
    full: @Composable () -> Unit,
    compact: @Composable () -> Unit,
) {
    Layout(contents = listOf(full, compact), modifier = modifier) { (fullMeasurables, compactMeasurables), constraints ->
        val loose = constraints.copy(minWidth = 0, minHeight = 0)
        val fullPlaceables = fullMeasurables.map { it.measure(loose.copy(maxWidth = Constraints.Infinity)) }
        val fullWidth = fullPlaceables.maxOfOrNull { it.width } ?: 0
        val useFull = !constraints.hasBoundedWidth || fullWidth <= constraints.maxWidth
        val chosen = if (useFull) fullPlaceables else compactMeasurables.map { it.measure(loose) }
        val width = (chosen.maxOfOrNull { it.width } ?: 0).coerceIn(constraints.minWidth, constraints.maxWidth)
        val height = (chosen.maxOfOrNull { it.height } ?: 0).coerceIn(constraints.minHeight, constraints.maxHeight)
        layout(width, height) {
            chosen.forEach { it.place(0, (height - it.height) / 2) }
        }
    }
}
