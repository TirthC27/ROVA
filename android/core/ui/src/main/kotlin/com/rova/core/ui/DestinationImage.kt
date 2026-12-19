package com.rova.core.ui

import android.net.Uri
import androidx.compose.runtime.Composable
import androidx.compose.runtime.remember
import androidx.compose.ui.platform.LocalContext

/** The private build carries a small set of licensed thumbnails. Keep the API credit on the card. */
@Composable
fun destinationImage(original: String, thumbnail: String?): String {
    val assets = LocalContext.current.assets
    return remember(original, thumbnail, assets) {
        val uri = Uri.parse(original)
        val file = uri.lastPathSegment
        val bundled = uri.host == "upload.wikimedia.org" && uri.path?.startsWith("/wikipedia/commons/") == true &&
            file != null && file != "CREDITS.txt" && assets.list("nearby")?.contains(file) == true
        if (bundled) "file:///android_asset/nearby/$file" else thumbnail ?: original
    }
}
