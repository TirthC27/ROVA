package com.rova.core.designsystem.component

import androidx.annotation.DrawableRes
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.ui.draw.drawWithCache
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalInspectionMode
import coil3.compose.AsyncImage
import coil3.request.ImageRequest
import coil3.request.crossfade
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.PathEffect
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Decorative art only. Place content and accessibility semantics in the native overlay.
 *
 * Decoded off the main thread at the slot's size and kept in Coil's bounded memory cache. Until the
 * first decode in a process finishes, the slot shows what is behind it (no placeholder, no fade), so
 * callers must give the slot a bounded size. Previews keep the synchronous painter.
 */
@Composable
fun RovaArtwork(
    @DrawableRes art: Int,
    modifier: Modifier = Modifier,
    fit: Boolean = false,
    contentScale: ContentScale = if (fit) ContentScale.Fit else ContentScale.Crop,
    contentDescription: String? = null,
) {
    if (LocalInspectionMode.current) {
        Image(painterResource(art), contentDescription, modifier, contentScale = contentScale)
        return
    }
    val context = LocalContext.current
    val request = remember(art, context) { ImageRequest.Builder(context).data(art).crossfade(false).build() }
    AsyncImage(model = request, contentDescription = contentDescription, modifier = modifier, contentScale = contentScale)
}

@Composable
fun CoastalHeader(
    title: String,
    @DrawableRes coast: Int? = null,
    onBack: () -> Unit,
    actions: @Composable RowScope.() -> Unit = {},
) {
    val colors = RovaTheme.colors
    Box(Modifier.fillMaxWidth()) {
        if (coast == null) {
            TravelLandscape(Modifier.fillMaxWidth().height(100.dp))
        } else if (!colors.isDark) {
            RovaArtwork(coast, Modifier.align(Alignment.TopEnd).fillMaxWidth(.42f).height(118.dp))
            Box(Modifier.matchParentSize().background(Brush.horizontalGradient(
                0.57f to colors.background, 0.78f to Color.Transparent,
            )).background(Brush.verticalGradient(0.66f to Color.Transparent, 1f to colors.background)))
        }
        Row(Modifier.fillMaxWidth().padding(end = 12.dp, top = 6.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(onClick = onBack) {
                Icon(Icons.AutoMirrored.Filled.ArrowBack, stringResource(R.string.rova_ds_back), tint = colors.textPrimary)
            }
            Text(title, Modifier.weight(1f).semantics { heading() }, color = colors.textPrimary,
                style = RovaTheme.typography.technical.copy(fontSize = 16.sp, lineHeight = 20.sp))
            Row(Modifier.background(colors.background.copy(alpha = .9f), RovaTheme.shapes.pill), content = actions)
        }
    }
}

@Composable
internal fun CornerContours() {
    val ink = RovaTheme.colors.primary.copy(alpha = .25f)
    // Paths and the dash effect are built once per size, not on every draw.
    Spacer(Modifier.fillMaxSize().drawWithCache {
        val line = Stroke(width = .8.dp.toPx(), pathEffect = PathEffect.dashPathEffect(floatArrayOf(2f, 5f)))
        val w = size.width
        val h = size.height
        val paths = List(4) { i ->
            val d = 11.dp.toPx() * i
            listOf(
                Path().apply {
                    moveTo(w * .58f + d, 0f)
                    cubicTo(w * .65f + d, h * .07f, w * .86f, h * .02f - d, w, h * .12f - d)
                },
                Path().apply {
                    moveTo(0f, h * .92f + d)
                    cubicTo(w * .12f, h * .98f + d, w * .17f, h * .9f + d, w * .28f, h + d)
                },
            )
        }.flatten()
        onDrawBehind { paths.forEach { drawPath(it, ink, style = line) } }
    })
}
