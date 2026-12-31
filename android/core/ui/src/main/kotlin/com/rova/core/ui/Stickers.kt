package com.rova.core.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.designsystem.component.PostArtwork
import com.rova.core.designsystem.component.PostArt
import com.rova.core.designsystem.component.RovaArtwork
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import androidx.compose.foundation.lazy.grid.*
import androidx.compose.ui.semantics.selected
import androidx.compose.ui.semantics.semantics

data class Sticker(
    val id: String,
    val category: String,
    val mountain: Int,
    val beach: Int,
    val description: String,
) {
    val name = id.replace('_', ' ').replaceFirstChar { it.uppercase() }
    val keywords = (name + " " + description).lowercase().split(' ').distinct()
}

object StickerRegistry {
    val all = listOf(
        Sticker("beach_shack", "Local essentials", R.drawable.sticker_mountain_beach_shack, R.drawable.sticker_beach_beach_shack, "Palm and beach shack"),
        Sticker("cash_payment", "Local essentials", R.drawable.sticker_mountain_cash_payment, R.drawable.sticker_beach_cash_payment, "Notes and coins"),
        Sticker("card_payment", "Local essentials", R.drawable.sticker_mountain_card_payment, R.drawable.sticker_beach_card_payment, "Card reader"),
        Sticker("mobile_signal", "Local essentials", R.drawable.sticker_mountain_mobile_signal, R.drawable.sticker_beach_mobile_signal, "Signal over hills"),
        Sticker("wifi", "Local essentials", R.drawable.sticker_mountain_wifi, R.drawable.sticker_beach_wifi, "Wireless router"),
        Sticker("water_bottle", "Local essentials", R.drawable.sticker_mountain_water_bottle, R.drawable.sticker_beach_water_bottle, "Reusable bottle"),
        Sticker("coffee", "Local essentials", R.drawable.sticker_mountain_coffee, R.drawable.sticker_beach_coffee, "Coffee cup"),
        Sticker("local_food", "Local essentials", R.drawable.sticker_mountain_local_food, R.drawable.sticker_beach_local_food, "Bowl of food"),
        Sticker("bus", "Transport", R.drawable.sticker_mountain_bus, R.drawable.sticker_beach_bus, "Local bus"),
        Sticker("scooter", "Transport", R.drawable.sticker_mountain_scooter, R.drawable.sticker_beach_scooter, "Scooter"),
        Sticker("taxi", "Transport", R.drawable.sticker_mountain_taxi, R.drawable.sticker_beach_taxi, "Taxi"),
        Sticker("ferry", "Transport", R.drawable.sticker_mountain_ferry, R.drawable.sticker_beach_ferry, "Passenger ferry"),
        Sticker("bicycle", "Transport", R.drawable.sticker_mountain_bicycle, R.drawable.sticker_beach_bicycle, "Bicycle"),
        Sticker("walking_shoes", "Transport", R.drawable.sticker_mountain_walking_shoes, R.drawable.sticker_beach_walking_shoes, "Walking shoes"),
        Sticker("trail_sign", "Transport", R.drawable.sticker_mountain_trail_sign, R.drawable.sticker_beach_trail_sign, "Direction sign"),
        Sticker("parking", "Transport", R.drawable.sticker_mountain_parking, R.drawable.sticker_beach_parking, "Parking sign"),
        Sticker("mountains", "Nature", R.drawable.sticker_mountain_mountains, R.drawable.sticker_beach_mountains, "Mountain peaks"),
        Sticker("forest", "Nature", R.drawable.sticker_mountain_forest, R.drawable.sticker_beach_forest, "Pine forest"),
        Sticker("beach", "Nature", R.drawable.sticker_mountain_beach, R.drawable.sticker_beach_beach, "Palm beach"),
        Sticker("waterfall", "Nature", R.drawable.sticker_mountain_waterfall, R.drawable.sticker_beach_waterfall, "Waterfall"),
        Sticker("lake", "Nature", R.drawable.sticker_mountain_lake, R.drawable.sticker_beach_lake, "Mountain lake"),
        Sticker("sunset", "Nature", R.drawable.sticker_mountain_sunset, R.drawable.sticker_beach_sunset, "Sunset over water"),
        Sticker("rain", "Nature", R.drawable.sticker_mountain_rain, R.drawable.sticker_beach_rain, "Rain cloud"),
        Sticker("sunshine", "Nature", R.drawable.sticker_mountain_sunshine, R.drawable.sticker_beach_sunshine, "Sun and clouds"),
        Sticker("footprints", "Exploration", R.drawable.sticker_mountain_footprints, R.drawable.sticker_beach_footprints, "Shoe prints"),
        Sticker("map", "Exploration", R.drawable.sticker_mountain_map, R.drawable.sticker_beach_map, "Folded map with pin"),
        Sticker("compass", "Exploration", R.drawable.sticker_mountain_compass, R.drawable.sticker_beach_compass, "Compass"),
        Sticker("binoculars", "Exploration", R.drawable.sticker_mountain_binoculars, R.drawable.sticker_beach_binoculars, "Binoculars"),
        Sticker("backpack", "Exploration", R.drawable.sticker_mountain_backpack, R.drawable.sticker_beach_backpack, "Travel backpack"),
        Sticker("camping", "Exploration", R.drawable.sticker_mountain_camping, R.drawable.sticker_beach_camping, "Tent"),
        Sticker("camera", "Exploration", R.drawable.sticker_mountain_camera, R.drawable.sticker_beach_camera, "Camera"),
        Sticker("picnic", "Exploration", R.drawable.sticker_mountain_picnic, R.drawable.sticker_beach_picnic, "Picnic basket"),
        Sticker("restroom", "Local awareness", R.drawable.sticker_mountain_restroom, R.drawable.sticker_beach_restroom, "Restrooms"),
        Sticker("first_aid", "Local awareness", R.drawable.sticker_mountain_first_aid, R.drawable.sticker_beach_first_aid, "First aid kit"),
        Sticker("accessibility", "Local awareness", R.drawable.sticker_mountain_accessibility, R.drawable.sticker_beach_accessibility, "Wheelchair access"),
        Sticker("waste_bin", "Local awareness", R.drawable.sticker_mountain_waste_bin, R.drawable.sticker_beach_waste_bin, "Waste bin"),
        Sticker("eco_friendly", "Local awareness", R.drawable.sticker_mountain_eco_friendly, R.drawable.sticker_beach_eco_friendly, "Reusable bag"),
        Sticker("opening_hours", "Local awareness", R.drawable.sticker_mountain_opening_hours, R.drawable.sticker_beach_opening_hours, "Clock"),
        Sticker("crowd", "Local awareness", R.drawable.sticker_mountain_crowd, R.drawable.sticker_beach_crowd, "Group of people"),
        Sticker("quiet_place", "Local awareness", R.drawable.sticker_mountain_quiet_place, R.drawable.sticker_beach_quiet_place, "Leaf in a breeze"),
    )
    private val index = all.associateBy { it.id }
    val groups = all.groupBy { it.category }

    fun resolve(id: String?, fallback: String): Sticker =
        index[id ?: fallback] ?: index.getValue("footprints")
}

@Composable
fun StickerArt(id: String?, modifier: Modifier, fallback: String = "footprints") {
    val sticker = StickerRegistry.resolve(id, fallback)
    val asset = if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) sticker.mountain else sticker.beach
    // Decoded off the main thread; every caller gives the slot a bounded size.
    RovaArtwork(asset, modifier, fit = true, contentDescription = sticker.description)
}

@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun StickerPicker(current: String?, onChoose: (String) -> Unit, dismiss: () -> Unit, footprint: Boolean = false) {
    @Composable
    fun Preview(id: String, modifier: Modifier) {
        if (footprint) FootprintSticker(id, modifier) else StickerArt(id, modifier)
    }
    var choice by remember(current) { mutableStateOf(current) }
    val colors = RovaTheme.colors
    ModalBottomSheet(onDismissRequest = dismiss, containerColor = colors.surfaceCard) {
        Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp), verticalAlignment = Alignment.CenterVertically) {
            choice?.let { Preview(it, Modifier.size(56.dp)) }
            Text(choice?.let { StickerRegistry.resolve(it, "footprints").name } ?: "Choose a sticker",
                Modifier.weight(1f).padding(8.dp), style = RovaTheme.typography.titleSmall)
            TextButton(enabled = choice != null, onClick = { choice?.let(onChoose) }) { Text("Use sticker") }
        }
        LazyVerticalGrid(GridCells.Fixed(4), Modifier.heightIn(max = 392.dp), contentPadding = PaddingValues(14.dp)) {
            StickerRegistry.groups.forEach { (group, stickers) ->
                item(span = { GridItemSpan(maxLineSpan) }) {
                    Text(group, Modifier.padding(vertical = 8.dp), style = RovaTheme.typography.label)
                }
                items(stickers, key = { it.id }) { sticker ->
                    val active = sticker.id == choice
                    val tint by animateColorAsState(if (active) colors.accentMuted else colors.surfaceCard)
                    Preview(sticker.id, Modifier.aspectRatio(1f).padding(2.dp).clip(RovaTheme.shapes.small)
                        .background(tint).semantics { selected = active }
                        .clickable { choice = sticker.id }.padding(6.dp))
                }
            }
        }
    }
}


@Composable
fun isScenicStamp(id: String?): Boolean =
    id == (if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) "mountains" else "beach")

@Composable
fun FootprintSticker(id: String?, modifier: Modifier) {
    val description = StickerRegistry.resolve(id, "footprints").description
    when {
        id == null || id == "footprints" -> PostArtwork(PostArt.FOOTPRINT_STICKER, modifier, description)
        isScenicStamp(id) -> PostArtwork(PostArt.STICKER_POSTCARD_LANDSCAPE, modifier, description)
        else -> StickerArt(id, modifier)
    }
}
