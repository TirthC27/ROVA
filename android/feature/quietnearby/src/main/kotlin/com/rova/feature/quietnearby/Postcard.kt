package com.rova.feature.quietnearby

import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.layout.ContentScale
import com.rova.core.designsystem.component.RovaArtwork

internal fun postcardIndex(category: String?, name: String): Int? {
    val text = name.lowercase()
    return when {
        category == "church" || "church" in text || "chapel" in text -> 7
        category == "river" || "nadi" in text || "river" in text -> 6
        category in listOf("village", "town") -> 8
        category in listOf("lake", "pond", "wetland") -> 9
        category in listOf("fort", "heritage_site", "monument", "landmark") || "fort" in text -> 5
        category == "waterfall" || "waterfall" in text -> 4
        category in listOf("rocky_coast", "cliff") || "rock" in text || "cliff" in text -> 1
        category in listOf("beach", "island", "coast") || "beach" in text -> 0
        category in listOf("mountain", "hill", "viewpoint") || "hill" in text -> 2
        category in listOf("forest", "wildlife_sanctuary", "national_park", "nature_reserve") -> 3
        else -> null
    }
}

/** One cell per category, cut from the postcard atlases with their 5 px border removed. */
private val postcards = intArrayOf(
    R.drawable.postcard_0, R.drawable.postcard_1, R.drawable.postcard_2, R.drawable.postcard_3, R.drawable.postcard_4,
    R.drawable.postcard_5, R.drawable.postcard_6, R.drawable.postcard_7, R.drawable.postcard_8, R.drawable.postcard_9,
)

@Composable
internal fun Postcard(index: Int) {
    RovaArtwork(postcards[index], Modifier.fillMaxSize(), contentScale = ContentScale.Crop)
}
