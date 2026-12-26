package com.rova.feature.destination

import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.foundation.shape.CircleShape
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.outlined.ArrowBack
import androidx.compose.material.icons.automirrored.outlined.ArrowForward
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Icon
import androidx.compose.material3.IconButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.snapshotFlow
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.Path
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.repeatOnLifecycle
import androidx.lifecycle.viewModelScope
import com.rova.core.brand.RovaBrandMark
import com.rova.core.brand.RovaWordmark
import com.rova.core.common.config.AppConfig
import com.rova.core.common.result.DataResult
import com.rova.core.data.repository.CrowdRepository
import com.rova.core.data.repository.DestinationRepository
import com.rova.core.data.repository.MapRegionRepository
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.crowdStateLabel
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.maps.MapCamera
import com.rova.core.maps.MapPin
import com.rova.core.maps.MapSource
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.RovaMapContent
import com.rova.core.maps.ui.RovaMap
import com.rova.core.model.Coordinates
import com.rova.core.model.CrowdDisplayState
import com.rova.core.model.CrowdLevel
import com.rova.core.model.DestinationSummary
import com.rova.core.model.displayState
import dagger.hilt.android.lifecycle.HiltViewModel
import javax.inject.Inject
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

internal data class DiscoveryState(
    val loading: Boolean = true,
    val places: List<DestinationSummary> = emptyList(),
    val selected: DestinationSummary? = null,
    val offline: String? = null,
    val camera: MapCamera? = null,
    val content: RovaMapContent = RovaMapContent(),
)

@HiltViewModel
internal class MapDiscoveryViewModel @Inject constructor(
    private val args: SavedStateHandle,
    private val destinations: DestinationRepository,
    private val regions: MapRegionRepository,
    private val crowds: CrowdRepository,
    private val packages: OfflineRegionManager,
    private val config: AppConfig,
) : ViewModel() {
    private val mutable = MutableStateFlow(DiscoveryState())
    val state = mutable.asStateFlow()

    init { load() }

    fun load() {
        mutable.value = DiscoveryState()
        viewModelScope.launch {
            val focus = args.get<String>("focusDestinationId")?.let { id ->
                (destinations.observeDestination(id).first() as? DataResult.Success)?.data
                    ?: (destinations.refresh(id) as? DataResult.Success)?.data
            }
            val area = args.get<String>("regionId")?.let { (regions.region(it) as? DataResult.Success)?.data?.bounds }
            val center = focus?.location ?: area?.let { Coordinates((it.south + it.north) / 2, (it.west + it.east) / 2) }
            if (center == null) {
                mutable.value = DiscoveryState(loading = false)
                return@launch
            }
            val offline = packages.coverage(center)
            val source = if (!config.isMapConfigured && offline != null) MapSource.OfflinePackageSource(offline) else MapSource.ConfiguredOnline
            val nearby = (destinations.nearby(center, radiusMeters = 12000) as? DataResult.Success)?.data?.items.orEmpty()
            val places = buildList {
                addAll(nearby.filter { it.id == focus?.id })
                if (isEmpty() && focus != null) {
                    add(DestinationSummary(focus.id, focus.name, focus.regionName, center, focus.photos.firstOrNull(), focus.crowd, null, null))
                }
                addAll(nearby)
                addAll(focus?.related.orEmpty())
            }.filter { it.location != null }.distinctBy { it.id }
            val pins = places.map { place ->
                MapPin(place.id, requireNotNull(place.location), place.name, crowdDisplay(place.crowd).level, place == places.first())
            }
            mutable.value = DiscoveryState(
                offline = offline, loading = false, places = places, selected = places.firstOrNull(),
                camera = area?.let { MapCamera.Fit(it) } ?: MapCamera.Center(center, 11.0),
                content = RovaMapContent(source = source, pins = pins),
            )
        }
    }

    suspend fun refreshCrowds() {
        val ids = state.value.places.map { it.id }
        for (batch in ids.chunked(100)) {
            val levels = (crowds.conditions(batch) as? DataResult.Success)?.data ?: continue
            mutable.update { old ->
                val places = old.places.map { place ->
                    levels[place.id]?.let { place.copy(crowd = it) } ?: place
                }
                val pins = old.content.pins.map { pin ->
                    levels[pin.id]?.let { pin.copy(crowdLevel = crowdDisplay(it).level) } ?: pin
                }
                old.copy(places = places, selected = places.find { it.id == old.selected?.id },
                    content = old.content.copy(pins = pins))
            }
        }
    }

    fun select(id: String) {
        mutable.update { old ->
            val selected = old.places.find { it.id == id } ?: return@update old
            if (old.selected?.id == id) return@update old
            val pins = old.content.pins.map { it.copy(selected = it.id == id) }
            old.copy(camera = MapCamera.Center(requireNotNull(selected.location), 12.0), selected = selected, content = old.content.copy(pins = pins))
        }
    }
}

@Composable
internal fun MapDiscoveryScreen(onBack: () -> Unit, onDetails: (String) -> Unit, model: MapDiscoveryViewModel = hiltViewModel()) {
    val state by model.state.collectAsStateWithLifecycle()
    val lifecycle = LocalLifecycleOwner.current.lifecycle
    LaunchedEffect(lifecycle, state.loading) {
        if (!state.loading) lifecycle.repeatOnLifecycle(Lifecycle.State.STARTED) {
            while (true) {
                kotlinx.coroutines.delay(300_000)
                model.refreshCrowds()
            }
        }
    }
    val colors = RovaTheme.colors
    RovaBackground {
        BoxWithConstraints(Modifier.fillMaxSize()) {
            val footer = (maxHeight * .215f).coerceIn(130.dp, 172.dp)
            val camera = state.camera
            when {
                state.loading -> CircularProgressIndicator(Modifier.align(Alignment.Center))
                camera == null -> Column(Modifier.align(Alignment.Center), horizontalAlignment = Alignment.CenterHorizontally) {
                    Text(stringResource(R.string.discovery_missing))
                    TextButton(onClick = model::load) { Text(stringResource(R.string.discovery_retry)) }
                }
                else -> DestinationMap(state.content, camera, state.offline, model::load,
                    inset = if (state.selected != null) footer else 0.dp, onSelect = model::select)
            }
            Canvas(Modifier.fillMaxWidth().height(132.dp)) {
                val w = size.width
                val h = size.height
                val wave = Path().apply {
                    lineTo(w, 0f)
                    lineTo(w, .18f * h)
                    cubicTo(.56f * w, .24f * h, .64f * w, 1.17f * h, .28f * w, .89f * h)
                    cubicTo(.19f * w, .83f * h, .08f * w, .81f * h, 0f, .9f * h)
                    close()
                }
                val ridge = Path().apply {
                    moveTo(w * .36f, h * .79f)
                    cubicTo(.61f * w, .95f * h, .66f * w, .02f * h, w, .39f * h)
                    lineTo(w,0f)
                    lineTo(w * .36f,0f)
                    close()
                }
                drawPath(ridge, colors.primary.copy(alpha = .23f))
                drawPath(wave, colors.background)
            }
            Column {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    IconButton(onClick = onBack) {
                        Icon(Icons.AutoMirrored.Outlined.ArrowBack, stringResource(R.string.go_back))
                    }
                    RovaBrandMark(height = 20.dp, clearSpace = 0.dp)
                    Spacer(Modifier.width(8.dp))
                    RovaWordmark(height = 14.dp, clearSpace = 0.dp)
                }
                Text(stringResource(R.string.discovery_title), Modifier.padding(start = 18.dp),
                    style = RovaTheme.typography.headline, color = colors.textPrimary)
            }
            Column(Modifier.align(Alignment.TopEnd).padding(top = 62.dp, end = 12.dp)
                .background(colors.surfaceCard.copy(alpha = .96f), RoundedCornerShape(16.dp)).padding(11.dp),
                verticalArrangement = Arrangement.spacedBy(5.dp)) {
                val levels = listOf(CrowdLevel.LOW, CrowdLevel.MODERATE, CrowdLevel.HIGH)
                val entries = if (state.content.pins.any { it.crowdLevel == null }) levels + CrowdLevel.UNKNOWN else levels
                entries.forEach { level ->
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Box(Modifier.size(10.dp).background(levelColor(level), CircleShape))
                        Text(LevelLabel(level), Modifier.padding(start = 7.dp), style = RovaTheme.typography.labelSmall)
                    }
                }
            }
            if (state.places.isNotEmpty()) {
                val pager = rememberPagerState(initialPage = state.places.indexOf(state.selected).coerceAtLeast(0)) { state.places.size }
                LaunchedEffect(state.selected?.id) {
                    val index = state.places.indexOf(state.selected)
                    if (index >= 0 && index != pager.currentPage) pager.animateScrollToPage(index)
                }
                LaunchedEffect(pager) {
                    snapshotFlow { pager.settledPage }.collect { model.select(state.places[it].id) }
                }
                Box(Modifier.align(Alignment.BottomCenter).fillMaxWidth().height(footer)) {
                    Canvas(Modifier.fillMaxSize()) {
                        val w = size.width
                        val h = size.height
                        val base = Path().apply {
                            moveTo(0f, .23f * h)
                            cubicTo(.1f * w, -.1f * h, .52f * w, .17f * h, .76f * w, .04f * h)
                            cubicTo(.91f * w, -.04f * h, .99f * w, .08f * h, w, .18f * h)
                            lineTo(w,h)
                            lineTo(0f,h)
                            close()
                        }
                        drawPath(base, colors.surfaceCard)
                        val corner = Path().apply {
                            moveTo(.61f * w,h)
                            cubicTo(.81f * w,h, .73f * w,.6f * h, .9f * w,.41f * h)
                            quadraticBezierTo(w,.31f * h,w,.2f * h)
                            lineTo(w,h)
                            close()
                        }
                        drawPath(corner, colors.primaryStrong)
                    }
                    HorizontalPager(pager, Modifier.fillMaxSize()) { index ->
                        val place = state.places[index]
                        val crowd = crowdDisplay(place.crowd)
                        Row(Modifier.fillMaxSize().clickable { onDetails(place.id) }.padding(start = 14.dp, top = 18.dp, end = 10.dp, bottom = 10.dp),
                            verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(10.dp)) {
                            PlacePhoto(place.coverPhoto, place.name, Modifier.fillMaxWidth(.37f).fillMaxHeight(.92f).clip(RoundedCornerShape(22.dp)))
                            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(3.dp)) {
                                Text(place.name, style = RovaTheme.typography.titleSmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
                                val crowdState = place.crowd.displayState()
                                if (crowd.level == null && crowdState != CrowdDisplayState.Unavailable) {
                                    Text(crowdStateLabel(crowdState), style = RovaTheme.typography.labelSmall)
                                } else LevelPill(crowd.level, dot = true)
                                CrowdStatus(place.crowd)
                                Text(stringResource(R.string.discovery_details), style = RovaTheme.typography.label)
                            }
                            IconButton(onClick = { onDetails(place.id) }, modifier = Modifier.offset(y = 18.dp)
                                .background(colors.primaryStrong, CircleShape).border(1.dp, colors.onPrimary, CircleShape)) {
                                Icon(Icons.AutoMirrored.Outlined.ArrowForward, stringResource(R.string.discovery_details), tint = colors.onPrimary)
                            }
                        }
                    }
                }
            }
        }
    }
}
