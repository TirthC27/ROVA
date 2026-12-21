package com.rova.feature.offlinemaps

import android.Manifest
import android.location.Location
import android.widget.Toast
import androidx.activity.compose.BackHandler
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.CheckCircle
import androidx.compose.material.icons.filled.Close
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalFocusManager
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.lifecycle.compose.LifecycleResumeEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.designsystem.theme.RovaPalettes
import com.rova.core.entitlements.FeatureAccess
import com.rova.core.maps.*
import com.rova.core.maps.offline.LocalPlace
import com.rova.core.maps.offline.localPlaces
import com.rova.core.maps.ui.MapControls
import com.rova.core.maps.ui.RovaMap
import com.rova.core.model.Coordinates
import com.rova.core.model.PlusFeature
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.delay

private val com.rova.core.designsystem.theme.RovaColors.viewerSurface
    get() = if (isDark) surface else RovaPalettes.BeachLight.background

@Composable
internal fun OfflineViewer(pkg: InstalledPackage, state: ViewerState, vm: OfflineViewerViewModel,
                          back: () -> Unit, plus: () -> Unit) {
    val controls = remember { MapControls() }
    val context = LocalContext.current
    val focus = LocalFocusManager.current
    var query by remember { mutableStateOf("") }
    var selected by remember(pkg) { mutableStateOf<LocalPlace?>(null) }
    var locating by remember { mutableStateOf(false) }
    val access by remember(vm) { vm.plusGate.access(PlusFeature.TERRAIN_3D) }
        .collectAsStateWithLifecycle(FeatureAccess.Checking)
    fun message(text: String) = Toast.makeText(context, text, Toast.LENGTH_LONG).show()
    val permission = rememberLauncherForActivityResult(ActivityResultContracts.RequestMultiplePermissions()) {
        vm.refreshPermission()
        if (it.values.any { granted -> granted }) locating = true
        else message("Allow location in app settings to center the map.")
    }
    LifecycleResumeEffect(vm) {
        vm.refreshPermission()
        onPauseOrDispose { }
    }
    LaunchedEffect(locating, state.userLocation) {
        if (!locating) return@LaunchedEffect
        val point = state.userLocation
        val b = pkg.bounds
        when {
            point == null -> {
                delay(10000)
                message("No GPS fix. Check device location and try again outdoors.")
            }
            b != null && (point.latitude !in b.south..b.north || point.longitude !in b.west..b.east) ->
                message("Your location is outside this downloaded map.")
            else -> controls.center(point, pkg.maxZoom.coerceAtMost(15).toDouble())
        }
        locating = false
    }
    fun clearSearch() {
        focus.clearFocus()
        query = ""
    }
    BackHandler(query.isNotEmpty() || selected != null) {
        if (query.isNotEmpty()) clearSearch() else selected = null
    }
    val sheetHeight = if (selected == null) 42.dp else 124.dp
    val keyboard = WindowInsets.ime.asPaddingValues().calculateBottomPadding()
    val bottom = WindowInsets.systemBars.only(WindowInsetsSides.Bottom).asPaddingValues().calculateBottomPadding()
    Box(Modifier.fillMaxSize()) {
        RovaMap(
            content = RovaMapContent(
                source = MapSource.OfflinePackageSource(pkg.regionId),
                pins = listOfNotNull(selected?.let { MapPin(pkg.regionId, it.point, it.name, null, true) }),
                showUserLocation = state.locationPermitted,
                userLocation = state.userLocation,
                userLocationAccuracyMeters = state.accuracyMeters,
            ),
            camera = pkg.bounds?.let { MapCamera.Fit(it) },
            controls = controls,
            destinationPins = true,
            creditInset = maxOf(keyboard, bottom + sheetHeight - 12.dp),
            modifier = Modifier.fillMaxSize(),
            contentDescription = state.regionName,
        )
        DestinationSheet(Modifier.align(Alignment.BottomCenter), selected, state.userLocation, sheetHeight,
            collapse = { selected = null },
            directions = { message("Offline routing is unavailable for this download.") })
        if (keyboard == 0.dp) Column(Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(end = 9.dp, bottom = 164.dp),
            horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val colors = RovaTheme.colors
            val red = RovaTheme.semantic.error
            Control("Reset north", { controls.north() }) {
                Canvas(Modifier.size(24.dp).rotate(-controls.bearing)) {
                    fun triangle(y: Float) = Path().apply {
                        moveTo(center.x, y)
                        lineTo(size.width * .28f, center.y)
                        lineTo(center.x, center.y * .82f + y * .18f)
                        lineTo(size.width * .72f, center.y)
                        close()
                    }
                    drawPath(triangle(0f), red)
                    drawPath(triangle(size.height), colors.primary)
                }
            }
            Column(Modifier.drawBehind {
                drawRoundRect(colors.viewerSurface, androidx.compose.ui.geometry.Offset(4.dp.toPx(), 0f),
                    androidx.compose.ui.geometry.Size(size.width - 8.dp.toPx(), size.height),
                    androidx.compose.ui.geometry.CornerRadius(20.dp.toPx()))
            }) {
                Control("Zoom in", { controls.zoom(1.0) }, false) { Icon(Icons.Outlined.Add, null) }
                Control("Zoom out", { controls.zoom(-1.0) }, false) { Icon(Icons.Outlined.Remove, null) }
            }
            Control("Current location", {
                if (state.locationPermitted) locating = true
                else permission.launch(arrayOf(Manifest.permission.ACCESS_COARSE_LOCATION, Manifest.permission.ACCESS_FINE_LOCATION))
            }) { Icon(Icons.Outlined.MyLocation, null) }
        }
        ViewerHeader(pkg, state.regionName, query, { query = it }, back, {
            when (access) {
                FeatureAccess.Locked, FeatureAccess.SignInRequired -> plus()
                FeatureAccess.Granted -> message("3D terrain is unavailable in this map renderer.")
                FeatureAccess.OfflineExpired -> message("Reconnect to verify ROVA Plus.")
                else -> message("Unable to verify ROVA Plus. Try again later.")
            }
        }) {
            clearSearch()
            locating = false
            selected = it
            controls.center(it.point, pkg.maxZoom.coerceAtMost(15).toDouble())
        }
    }
}

@Composable
private fun Control(label: String, click: () -> Unit, floating: Boolean = true, content: @Composable () -> Unit) {
    val colors = RovaTheme.colors
    Box(Modifier.size(48.dp).clip(CircleShape).clickable(onClick = click).semantics { contentDescription = label },
        contentAlignment = Alignment.Center) {
        Box(if (floating) Modifier.size(40.dp).shadow(3.dp, CircleShape).background(colors.viewerSurface, CircleShape) else Modifier.width(39.dp),
            contentAlignment = Alignment.Center) {
            CompositionLocalProvider(androidx.compose.material3.LocalContentColor provides colors.primary) { content() }
        }
    }
}

@Composable
private fun ViewerHeader(pkg: InstalledPackage, region: String, query: String, change: (String) -> Unit,
                         back: () -> Unit, terrain: () -> Unit, select: (LocalPlace) -> Unit) {
    val colors = RovaTheme.colors
    val type = RovaTheme.typography
    val panel = RoundedCornerShape(26.dp)
    Column(Modifier.safeDrawingPadding().padding(bottom = 32.dp).padding(horizontal = 11.dp, vertical = 10.dp)
        .shadow(7.dp, panel).background(colors.viewerSurface, panel).padding(bottom = 6.dp)) {
        Row(Modifier.fillMaxWidth().heightIn(min = 48.dp), verticalAlignment = Alignment.CenterVertically) {
            Control("Back", back, false) { Icon(Icons.AutoMirrored.Filled.ArrowBack, null, Modifier.size(21.dp)) }
            RovaBrandLockup(height = 21.dp, clearSpace = 0.dp, decorative = false)
            Spacer(Modifier.padding(horizontal = 13.dp).width(1.dp).height(25.dp).background(colors.primary.copy(alpha = .23f)))
            Icon(Icons.Filled.CheckCircle, null, Modifier.size(21.dp), tint = RovaTheme.semantic.success)
            Column(Modifier.padding(start = 6.dp, end = 10.dp)) {
                Text("Offline", style = type.label, fontWeight = FontWeight.Bold, color = colors.textPrimary)
                Text(region, style = type.labelSmall.copy(fontSize = 10.sp, lineHeight = 12.sp),
                    color = colors.textSecondary, maxLines = 1, overflow = TextOverflow.Ellipsis)
            }
        }
        Row(Modifier.padding(horizontal = 9.dp), verticalAlignment = Alignment.CenterVertically) {
            Row(Modifier.weight(1f).height(41.dp).border(1.dp, colors.textSecondary.copy(alpha = .24f), CircleShape)
                .padding(start = 10.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Search, null, Modifier.size(18.dp), tint = colors.primary)
                BasicTextField(query, change, Modifier.weight(1f).padding(horizontal = 6.dp).fillMaxHeight()
                    .semantics { contentDescription = "Search in downloaded map" },
                    singleLine = true, textStyle = type.labelSmall.copy(color = colors.textPrimary),
                    decorationBox = { field ->
                        Box(contentAlignment = Alignment.CenterStart) {
                            if (query.isEmpty()) Text("Search in downloaded map", style = type.labelSmall.copy(fontSize = 11.sp),
                                color = colors.textSecondary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                            field()
                        }
                    })
                if (query.isNotEmpty()) Control("Clear search", { change("") }, false) {
                    Icon(Icons.Filled.Close, null, Modifier.size(17.dp))
                }
            }
            Spacer(Modifier.width(9.dp))
            Row(Modifier.height(40.dp).border(1.dp, colors.primary.copy(alpha = .18f), CircleShape),
                verticalAlignment = Alignment.CenterVertically) {
                Box(Modifier.semantics { contentDescription = "2D selected" }.padding(3.dp).width(44.dp).fillMaxHeight().background(colors.primary, CircleShape), Alignment.Center) {
                    Text("2D", style = type.labelSmall, fontWeight = FontWeight.Bold, color = colors.onPrimary)
                }
                Box(Modifier.width(46.dp).fillMaxHeight().clickable(onClick = terrain), Alignment.Center) {
                    Text("3D⁺", style = type.label, fontWeight = FontWeight.Bold, color = colors.textPrimary)
                }
            }
        }
        SearchResults(pkg, query.trim(), select)
    }
}

@Composable
private fun SearchResults(pkg: InstalledPackage, query: String, select: (LocalPlace) -> Unit) {
    val colors = RovaTheme.colors
    val type = RovaTheme.typography
    var failed by remember(pkg) { mutableStateOf(false) }
    val places by produceState<List<LocalPlace>?>(null, pkg) {
        try { value = pkg.localPlaces() }
        catch (e: CancellationException) { throw e }
        catch (_: Exception) { failed = true }
    }
    if (query.isBlank()) return
    val matches = remember(query, places) {
        places.orEmpty().asSequence().filter { it.name.contains(query, true) }
            .sortedBy { when { it.name.equals(query, true) -> 0; it.name.startsWith(query, true) -> 1; else -> 2 } }.take(50).toList()
    }
    if (matches.isEmpty()) {
        Text(when {
            failed -> "Cannot read downloaded places. Download the region again."
            places == null -> "Searching downloaded map…"
            else -> "No matching place in this download."
        }, Modifier.padding(16.dp), style = type.bodySmall, color = colors.textPrimary)
    } else LazyColumn(Modifier.heightIn(max = 200.dp)) {
        items(matches) { item ->
            Row(Modifier.fillMaxWidth().clickable { select(item) }.heightIn(min = 50.dp).padding(horizontal = 15.dp),
                verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Place, null, tint = colors.primary)
                Column(Modifier.padding(start = 9.dp)) {
                    Text(item.name, style = type.label, color = colors.textPrimary)
                    Text(item.kind.replace('_', ' '), style = type.labelSmall, color = colors.textSecondary)
                }
            }
        }
    }
}

private val ridge = GenericShape { size, _ ->
    val w = size.width
    val h = size.height
    moveTo(0f, h * .34f)
    cubicTo(w * .09f, h * .11f, w * .27f, h * .32f, w * .51f, h * .16f)
    cubicTo(w * .76f, -.02f * h, w * .91f, -.11f * h, w, h * .28f)
    lineTo(w, h)
    lineTo(0f, h)
    close()
}

@Composable
private fun DestinationSheet(modifier: Modifier, place: LocalPlace?, user: Coordinates?, height: Dp,
                             collapse: () -> Unit, directions: () -> Unit) {
    val colors = RovaTheme.colors
    val type = RovaTheme.typography
    Box(modifier.fillMaxWidth().shadow(4.dp, ridge).background(colors.viewerSurface, ridge).navigationBarsPadding().height(height)) {
        Canvas(Modifier.matchParentSize()) {
            repeat(17) { i ->
                val y = i * 8.dp.toPx()
                drawPath(Path().apply {
                    moveTo(0f, y)
                    cubicTo(size.width * .48f, y - 66.dp.toPx(), size.width * .48f, y + 42.dp.toPx(), size.width, y - 45.dp.toPx())
                }, colors.primary.copy(alpha = .045f), style = Stroke(1.dp.toPx()))
            }
        }
        Box(Modifier.align(Alignment.TopCenter).padding(top = height * .08f).size(64.dp, 48.dp)
            .clickable(enabled = place != null, onClickLabel = "Clear destination", onClick = collapse), Alignment.Center) {
            Spacer(Modifier.size(38.dp, 4.dp).background(colors.textSecondary.copy(alpha = .48f), CircleShape))
        }
        if (place != null) Row(Modifier.align(Alignment.BottomCenter).fillMaxWidth().padding(horizontal = 19.dp)
            .padding(bottom = 21.dp), verticalAlignment = Alignment.CenterVertically) {
            Icon(Icons.Outlined.Place, null, Modifier.size(21.dp), tint = colors.primary)
            Column(Modifier.weight(1f).padding(horizontal = 9.dp)) {
                Text(place.name, style = type.titleSmall, color = colors.primary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                if (user != null) {
                    val distance = FloatArray(1)
                    Location.distanceBetween(user.latitude, user.longitude, place.point.latitude, place.point.longitude, distance)
                    Text(if (distance[0] < 1000) "%.0f m".format(distance[0]) else "%.1f km".format(distance[0] / 1000),
                        style = type.bodySmall, color = colors.textSecondary)
                }
            }
            Row(Modifier.height(48.dp).clip(CircleShape).background(colors.primary).clickable(onClick = directions)
                .padding(horizontal = 17.dp), verticalAlignment = Alignment.CenterVertically) {
                Icon(Icons.Outlined.Navigation, null, Modifier.size(19.dp).rotate(40f), tint = colors.onPrimary)
                Text("Directions", Modifier.padding(start = 7.dp), style = type.label,
                    fontWeight = FontWeight.Bold, color = colors.onPrimary)
            }
        }
    }
}
