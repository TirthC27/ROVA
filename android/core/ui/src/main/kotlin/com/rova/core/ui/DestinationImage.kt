package com.rova.core.ui
import android.content.res.AssetManager
import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext
/** The private build carries a small set of licensed thumbnails. Keep the API credit on the card. */
@Composable
fun destinationImage(original: String, thumbnail: String?): String {
    val assets = LocalContext.current.assets
    return remember(original, thumbnail, assets) { bundledDestinationImage(original, thumbnail, bundledNearby(assets)) }
}
@Volatile private var nearby: Set<String>? = null
/** The bundled `nearby` file names, listed once per process. */
internal fun bundledNearby(assets: AssetManager): Set<String> =
    nearby ?: (assets.list("nearby")?.toSet() ?: emptySet()).also { nearby = it }
internal fun bundledDestinationImage(original: String, thumbnail: String?, bundled: Set<String>): String {
    val uri = Uri.parse(original)
    val file = uri.lastPathSegment
    val match = uri.host == "upload.wikimedia.org" && uri.path?.startsWith("/wikipedia/commons/") == true &&
        file != null && file != "CREDITS.txt" && file in bundled
    return if (match) "file:///android_asset/nearby/$file" else thumbnail ?: original
}
