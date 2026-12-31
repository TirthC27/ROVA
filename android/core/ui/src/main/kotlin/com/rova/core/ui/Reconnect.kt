package com.rova.core.ui

import androidx.compose.runtime.*

val LocalOnline = compositionLocalOf { true }

/** Refresh an active screen only after an observed offline-to-online transition. */
@Composable
fun RefreshOnReconnect(refresh: () -> Unit) {
    val online = LocalOnline.current
    var wasOnline by remember { mutableStateOf(online) }
    LaunchedEffect(online) {
        if (online && !wasOnline) refresh()
        wasOnline = online
    }
}
