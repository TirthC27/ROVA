package com.rova.feature.offlinemaps

import androidx.activity.compose.BackHandler
import androidx.compose.foundation.*
import androidx.compose.foundation.selection.selectable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.GenericShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Place
import androidx.compose.material.icons.outlined.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.*
import androidx.compose.ui.window.Dialog
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.designsystem.theme.RovaPalettes
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.*
import com.rova.core.maps.offline.LocalPlace
import com.rova.core.maps.offline.RoutePlan
import com.rova.core.maps.offline.StreetGraph
import com.rova.core.maps.ui.MapControls
import com.rova.core.maps.ui.RovaMap
import com.rova.core.ui.AtlasLandscape
import com.rova.core.ui.atlasPaper
import java.io.File
import kotlin.math.ceil
import kotlinx.coroutines.*

@Stable
class RouteSession(from: LocalPlace?, to: LocalPlace?, onFoot: Boolean = false) {
    // A null endpoint refers to the device. Keep this identity when swapping.
    var origin by mutableStateOf(from)
    var destination by mutableStateOf(to)
    var walking by mutableStateOf(onFoot)
    var simple by mutableStateOf(false)
    var navigating by mutableStateOf(false)
    var plan by mutableStateOf<RoutePlan?>(null)
    var status by mutableStateOf("Calculating route…")
    fun swap() {
        val old = origin
        origin = destination
        destination = old
    }
}

private val paper @Composable get() = if (RovaTheme.colors.isDark) RovaTheme.colors.surface else RovaPalettes.BeachLight.background

@Composable
fun OfflineMapSurface(pkg: InstalledPackage, state: ViewerState, controls: MapControls,
                      route: RouteSession?, selected: LocalPlace?, sheetHeight: Dp, locate: () -> Unit,
                      close: () -> Unit, viewer: @Composable BoxScope.() -> Unit) {
    val device = state.userLocation?.let { LocalPlace("Your location", it, "device") }
    val start = route?.origin ?: device
    val end = if (route != null) route.destination ?: device else selected
    val points = route?.plan?.shape.orEmpty()
    var failed by remember(pkg) { mutableStateOf(false) }
    val bottom = WindowInsets.navigationBars.asPaddingValues().calculateBottomPadding()
    val top = WindowInsets.statusBars.asPaddingValues().calculateTopPadding()
    val keyboard = WindowInsets.ime.asPaddingValues().calculateBottomPadding()
    val density = LocalDensity.current
    val preview = route != null
    var checking by remember(pkg, preview) { mutableStateOf(true) }
    val graph by produceState<StreetGraph?>(null, pkg, preview) {
        value = null
        if (preview) {
            val file = File(pkg.directory, "routes.tsv")
            if (file.isFile) value = withContext(Dispatchers.IO) {
                try { StreetGraph.read(file) } catch (e: CancellationException) { throw e } catch (_: Exception) { null }
            }
            checking = false
        }
    }
    if (route != null) {
        val navigating = route.navigating
        LaunchedEffect(route, if (navigating) null else start, if (navigating) null else end,
            graph, route.walking, failed, checking) {
            if (route.navigating && !failed) return@LaunchedEffect
            if (failed) route.navigating = false
            route.plan = null
            val streets = graph
            route.status = when {
                checking -> "Checking offline coverage…"
                failed -> "Map unavailable"
                streets == null -> "Routing data unavailable"
                start == null || end == null -> "Choose a location or enable GPS"
                start.point == end.point -> "Choose two different places"
                else -> "Calculating route…"
            }
            if (failed || streets == null || start == null || end == null || start.point == end.point) return@LaunchedEffect
            val walking = route.walking
            val path = withContext(Dispatchers.Default) { streets.plan(start.point, end.point, walking) }
            val b = pkg.bounds
            route.plan = path?.takeIf { p -> b != null && p.shape.all { it.latitude in b.south..b.north && it.longitude in b.west..b.east } }
            if (route.plan == null) route.status = "No route in this coverage"
        }
        LaunchedEffect(controls.styleGeneration, points, start, end, navigating, if (navigating) device else null) {
            if (navigating) {
                device?.let { controls.center(it.point, 16.0) }
            } else {
                val path = points + listOfNotNull(start?.point, end?.point)
                if (path.size > 1 && graph != null && points.isNotEmpty()) {
                    with(density) { controls.frame(path, 65.dp.roundToPx(), (top+220.dp).roundToPx(), (bottom+265.dp).roundToPx()) }
                }
            }
        }
    }
    Box(Modifier.fillMaxSize()) {
        RovaMap(
            content = RovaMapContent(
                source = MapSource.OfflinePackageSource(pkg.regionId),
                pins = listOfNotNull(
                    if (preview && route?.origin != null) start?.let { MapPin("origin", it.point, it.name, null) } else null,
                    end?.let { MapPin("destination", it.point, it.name, null, true) }),
                showUserLocation = state.locationPermitted, userLocation = state.userLocation,
                userLocationAccuracyMeters = state.accuracyMeters, route = points, quietLabels = route?.simple == true,
            ),
            camera = pkg.bounds?.let { MapCamera.Fit(it) }, controls = controls, destinationPins = true,
            creditInset = maxOf(keyboard, bottom + if (preview) 196.dp else sheetHeight - 12.dp),
            modifier = Modifier.fillMaxSize(), contentDescription = state.regionName, onMapFailure = { failed = true },
        )
        if (route == null) viewer() else RoutePanels(route, pkg, locate, close)
    }
}

@Composable
private fun Modes(session: RouteSession, modifier: Modifier) {
    val c = RovaTheme.colors
    Row(modifier.height(38.dp).background(c.primary.copy(.09f), CircleShape)) {
        listOf(false, true).forEach { walk ->
            val active = session.walking == walk
            val ink = if (active) c.onPrimary else c.textPrimary
            Row(Modifier.weight(1f).fillMaxHeight().clip(CircleShape)
                .background(if (active) c.primary else androidx.compose.ui.graphics.Color.Transparent)
                .selectable(active, onClick = { session.walking = walk }),
                horizontalArrangement = Arrangement.Center, verticalAlignment = Alignment.CenterVertically) {
                Icon(if (walk) Icons.Outlined.DirectionsWalk else Icons.Outlined.DirectionsCar, null, Modifier.size(19.dp), ink)
                Text(if (walk) "Walking" else "Driving", Modifier.padding(start = 5.dp), color = ink, style = RovaTheme.typography.labelSmall)
            }
        }
    }
}

private val crest = GenericShape { size, _ ->
    val w = size.width
    val h = size.height
    moveTo(0f, h*.24f)
    cubicTo(w*.08f,h*.13f,w*.21f,h*.22f,w*.42f,h*.05f)
    cubicTo(w*.59f,-h*.08f,w*.75f,h*.23f,w*.85f,h*.16f)
    quadraticTo(w*.95f,h*.13f,w,h*.23f)
    lineTo(w,h)
    lineTo(0f,h)
    close()
}

@Composable
private fun BoxScope.RoutePanels(route: RouteSession, pkg: InstalledPackage, locate: () -> Unit, close: () -> Unit) {
    val c = RovaTheme.colors
    val type = RovaTheme.typography
    val plan = route.plan
    var layers by remember { mutableStateOf(false) }
    var editing by remember { mutableStateOf<Int?>(null) }
    var expanded by remember { mutableStateOf(false) }
    fun back() { if (route.navigating) route.navigating = false else close() }
    BackHandler { back() }
    val shape = RoundedCornerShape(bottomStart = 35.dp, bottomEnd = 35.dp)
    Column(Modifier.fillMaxWidth().shadow(5.dp, shape).background(paper, shape).atlasPaper(c.primary)
        .statusBarsPadding().padding(horizontal = 17.dp).padding(bottom = 13.dp)) {
        Box(Modifier.fillMaxWidth().height(53.dp), Alignment.Center) {
            Box(Modifier.align(Alignment.CenterStart)) {
                Control("Back", ::back) { Icon(Icons.AutoMirrored.Filled.ArrowBack, null, Modifier.size(21.dp)) }
            }
            RovaBrandLockup(height = 20.dp, clearSpace = 0.dp, decorative = false)
        }
        if (!route.navigating) {
            Row(verticalAlignment = Alignment.CenterVertically) {
                Column(Modifier.weight(1f)) {
                    listOf(route.origin, route.destination).forEachIndexed { i, place ->
                        Row(Modifier.fillMaxWidth().padding(vertical = 2.dp).height(34.dp)
                            .border(1.dp, c.primary.copy(.18f), CircleShape).clip(CircleShape).clickable { editing = i }
                            .padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
                            Icon(if (i == 0) Icons.Outlined.MyLocation else Icons.Filled.Place, null, Modifier.size(17.dp),
                                if (i == 0) c.primary else RovaPalettes.BeachLight.primaryStrong)
                            Text(place?.name ?: "Your location", Modifier.padding(start = 14.dp), style = type.label,
                                color = c.textPrimary, maxLines = 1, overflow = TextOverflow.Ellipsis)
                        }
                    }
                }
                Control("Swap locations", route::swap) { Icon(Icons.Outlined.SwapVert, null) }
            }
            Row(Modifier.padding(top = 9.dp), verticalAlignment = Alignment.CenterVertically) {
                Modes(route, Modifier.weight(1f))
                Spacer(Modifier.padding(horizontal = 9.dp).size(1.dp,22.dp).background(c.primary.copy(.25f)))
                Icon(Icons.Outlined.Download, null, Modifier.size(17.dp), c.textPrimary)
                Text(if (plan != null) "Offline\navailable" else "Offline\nnot ready",
                    Modifier.padding(start = 4.dp), style = type.labelSmall.copy(fontSize = 10.sp, lineHeight = 12.sp), color = c.textPrimary)
            }
        }
    }
    Column(Modifier.align(Alignment.BottomEnd).navigationBarsPadding().padding(end = 11.dp, bottom = if (expanded) 265.dp else 215.dp)) {
        Control("Map layers", { layers = true }) { Icon(Icons.Outlined.Layers, null) }
        Control("Current location", locate) { Icon(Icons.Outlined.Navigation, null, Modifier.rotate(42f)) }
    }
    Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth()) {
        AtlasLandscape(Modifier.fillMaxWidth().height(69.dp), panorama = true)
        Column(Modifier.fillMaxWidth().padding(top = 16.dp).clip(crest).background(paper).atlasPaper(c.primary)
            .navigationBarsPadding().padding(horizontal = 18.dp).padding(bottom = 12.dp), horizontalAlignment = Alignment.CenterHorizontally) {
            Box(Modifier.size(84.dp,44.dp).clickable { expanded = !expanded }, Alignment.Center) {
                Spacer(Modifier.size(40.dp,4.dp).background(c.primary.copy(.42f), CircleShape))
            }
            Row(Modifier.heightIn(min = 34.dp), verticalAlignment = Alignment.CenterVertically) {
                if (plan == null) Text(route.status, style = type.label, color = c.textPrimary)
                else {
                    Icon(if (route.walking) Icons.Outlined.DirectionsWalk else Icons.Outlined.DirectionsCar, null, tint = c.primary)
                    Text(" %,d min".format(ceil(plan.seconds/60).toInt().coerceAtLeast(1)), style = type.title, color = c.textPrimary)
                    Spacer(Modifier.padding(horizontal = 13.dp).size(1.dp,20.dp).background(c.textSecondary))
                    Text(if (plan.meters < 1000) "%.0f m".format(plan.meters) else "%.1f km".format(plan.meters/1000),
                        style = type.titleSmall, color = c.textPrimary)
                }
            }
            if (expanded || route.navigating) Text("Street preview · Estimated time without traffic. GPS map only, no turn guidance.",
                style = type.labelSmall, color = c.textSecondary)
            if (!route.navigating) Modes(route, Modifier.padding(top = 8.dp).width(246.dp))
            Button(onClick = {
                route.navigating = !route.navigating
                if (route.navigating) locate()
            }, enabled = route.navigating || plan != null, modifier = Modifier.padding(top = 10.dp).fillMaxWidth().height(46.dp),
                colors = ButtonDefaults.buttonColors(containerColor = c.primary, contentColor = c.onPrimary)) {
                Icon(Icons.Outlined.Navigation, null, Modifier.rotate(42f).size(21.dp))
                Text(if (route.navigating) "End navigation" else "Start navigation", Modifier.padding(start = 9.dp),
                    style = type.titleSmall, fontWeight = FontWeight.Bold)
            }
        }
    }
    if (layers) AlertDialog(onDismissRequest = { layers = false }, title = { Text("Map layers") },
        text = { Text("Show points of interest and road labels") },
        confirmButton = { TextButton({ route.simple = false; layers = false }) { Text("Show") } },
        dismissButton = { TextButton({ route.simple = true; layers = false }) { Text("Hide") } })
    editing?.let { index ->
        var query by remember { mutableStateOf("") }
        Dialog({ editing = null }) {
            Column(Modifier.background(paper, RoundedCornerShape(22.dp)).padding(15.dp)) {
                OutlinedTextField(query, { query = it }, label = { Text("Search downloaded places") }, singleLine = true)
                fun choose(place: LocalPlace?) {
                    if (index == 0) route.origin = place else route.destination = place
                    editing = null
                }
                TextButton({ choose(null); locate() }) { Text("Your location") }
                SearchResults(pkg, query.trim()) { choose(it) }
            }
        }
    }
}
