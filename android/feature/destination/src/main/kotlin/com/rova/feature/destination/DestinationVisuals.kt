package com.rova.feature.destination

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.Landscape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.geometry.CornerRadius
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import coil3.compose.AsyncImage
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.*
import com.rova.core.maps.ui.RovaMap
import com.rova.core.model.*
import kotlinx.coroutines.flow.first

internal suspend fun OfflineRegionManager.coverage(point: Coordinates): String? =
    observePackages().first().firstNotNullOfOrNull { pkg ->
        val b = installedPackage(pkg.regionId)?.bounds
        pkg.regionId.takeIf { b != null && point.latitude in b.south..b.north && point.longitude in b.west..b.east }
    }

@Composable
internal fun DestinationMap(
    content: RovaMapContent,
    camera: MapCamera,
    offline: String?,
    onRetry: () -> Unit,
    inset: Dp = 0.dp,
    onSelect: (String) -> Unit = {},
    previewTap: (() -> Unit)? = null,
) {
    var source by remember(content.source, offline) { mutableStateOf<MapSource?>(content.source) }
    val current = source
    if (current == null) {
        Column(Modifier.fillMaxSize().background(RovaTheme.colors.surfaceSecondary),
            verticalArrangement = Arrangement.Center, horizontalAlignment = Alignment.CenterHorizontally) {
            Text(stringResource(R.string.map_unavailable), style = RovaTheme.typography.labelSmall)
            androidx.compose.material3.TextButton(onClick = onRetry) { Text(stringResource(R.string.discovery_retry)) }
        }
    } else {
        key(current) {
            RovaMap(content.copy(source = current), Modifier.fillMaxSize(), camera = camera,
                onPreviewTap = previewTap, destinationPins = true, creditInset = inset, onPinSelected = onSelect,
                onMapFailure = {
                    source = if (current == MapSource.ConfiguredOnline && offline != null)
                        MapSource.OfflinePackageSource(offline) else null
                })
        }
    }
}

@Composable
internal fun LevelLabel(level: CrowdLevel?): String = stringResource(when (level) {
    CrowdLevel.LOW -> R.string.discovery_low
    CrowdLevel.MODERATE -> R.string.discovery_moderate
    CrowdLevel.HIGH -> R.string.discovery_high
    else -> R.string.level_unknown
})

@Composable
internal fun levelColor(level: CrowdLevel?) = with(RovaTheme.semantic) {
    when (level) {
        CrowdLevel.LOW -> crowdLow
        CrowdLevel.MODERATE -> crowdModerate
        CrowdLevel.HIGH -> crowdHigh
        else -> crowdUnknown
    }
}

@Composable
internal fun LevelPill(level: CrowdLevel?, dot: Boolean = false) {
    val color = levelColor(level)
    Row(Modifier.background(color.copy(alpha = .16f), CircleShape).padding(horizontal = 8.dp, vertical = 2.dp),
        verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(5.dp)) {
        if (dot) Box(Modifier.size(10.dp).background(color, CircleShape))
        Text(LevelLabel(level), style = RovaTheme.typography.labelSmall, maxLines = 1)
    }
}

@Composable
internal fun Meter(level: CrowdLevel?, modifier: Modifier, count: Int = 10) {
    val semantic = RovaTheme.semantic
    val filled = when (level) {
        CrowdLevel.LOW -> count / 3
        CrowdLevel.MODERATE -> count * 2 / 3
        CrowdLevel.HIGH -> count
        else -> 0
    }
    Canvas(modifier) {
        val step = size.width / count
        repeat(count) { i ->
            val h = size.height * (.56f + .44f * i / (count - 1))
            val c = when {
                i >= filled -> semantic.crowdUnknown.copy(alpha = .24f)
                level == CrowdLevel.LOW -> semantic.crowdLow
                i < count / 2 -> semantic.crowdModerate
                else -> androidx.compose.ui.graphics.lerp(semantic.crowdModerate, semantic.crowdHigh,
                    (i - count / 2 + 1f) / (count - count / 2))
            }
            drawRoundRect(c, Offset(step * i, size.height - h), Size(step * .78f, h), CornerRadius(step * .2f))
        }
    }
}

@Composable
internal fun Landscape(modifier: Modifier) {
    val c = RovaTheme.colors.primary
    Canvas(modifier) {
        val w = size.width
        val h = size.height
        repeat(2) { i ->
            val peak = if (i == 0) .12f else .55f
            val hills = Path().apply {
                moveTo(0f, h)
                cubicTo(w * .42f, h, w * .52f, peak * h, w, h * (.54f + .24f * i))
                lineTo(w,h)
                close()
            }
            drawPath(hills, c.copy(alpha = .16f))
        }
    }
}

/** The hero loads the original photo only when both its slot and the photo are wider than this; otherwise the thumbnail. */
private const val FULL_PHOTO_MIN_PX = 1280

@Composable
internal fun PlacePhoto(photo: Photo?, name: String, modifier: Modifier, highQuality: Boolean = false) {
    Box(modifier.background(RovaTheme.colors.surfaceSecondary)) {
        Landscape(Modifier.fillMaxSize())
        Icon(Icons.Outlined.Landscape, null, Modifier.align(Alignment.Center).size(28.dp), tint = RovaTheme.colors.primary)
        if (photo != null) {
            val image = com.rova.core.ui.destinationImage(photo.url, photo.thumbnailUrl)
            var fallback by remember(photo) { mutableStateOf(false) }
            if (highQuality) BoxWithConstraints(Modifier.fillMaxSize()) {
                val original = !fallback && !image.startsWith("file:") &&
                    constraints.maxWidth > FULL_PHOTO_MIN_PX && (photo.width ?: 0) > FULL_PHOTO_MIN_PX
                AsyncImage(model = if (original) photo.url else image,
                    onError = { fallback = true },
                    contentDescription = name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            } else {
                AsyncImage(model = image, contentDescription = name, contentScale = ContentScale.Crop, modifier = Modifier.fillMaxSize())
            }
        }
    }
}
