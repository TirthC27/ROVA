package com.rova.feature.creator

import com.rova.feature.creator.art.rememberMood

import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowBack
import androidx.compose.material.icons.filled.Close
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.*
import androidx.compose.ui.graphics.*
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme

@Composable
internal fun CreatorHeader(close: Boolean, back: () -> Unit) {
    if (close) {
        Row(Modifier.fillMaxWidth().padding(start = 4.dp, end = 20.dp), verticalAlignment = Alignment.CenterVertically) {
            IconButton(back) {
                Icon(Icons.Default.Close, stringResource(R.string.creator_close), tint = RovaTheme.colors.textPrimary)
            }
            Spacer(Modifier.weight(1f))
            RovaBrandLockup(height = 18.dp, clearSpace = 0.dp)
        }
        return
    }
    Row(Modifier.fillMaxWidth().height(48.dp).padding(start = 16.dp, end = 30.dp), verticalAlignment = Alignment.CenterVertically) {
        IconButton(back) {
            Icon(Icons.AutoMirrored.Filled.ArrowBack, "Back", tint = RovaTheme.colors.textPrimary)
        }
        Spacer(Modifier.weight(1f))
        RovaBrandLockup(height = 20.dp, clearSpace = 0.dp)
    }
}

@Composable
internal fun CreatorPalette(content: @Composable () -> Unit) {
    val base = RovaTheme.colors
    val page = Color(rememberMood().paper)
    // The page colour and the artwork's page colour are one value, so scenery can dissolve into it.
    val warm = when {
        !base.isDark && RovaTheme.visualTheme == VisualTheme.MOUNTAIN -> base.copy(
            background = page, surface = Color(0xFFF3EEDF), surfaceCard = Color(0xFFFFFDF7), outline = Color(0xFFD6D0BB),
        )
        else -> base.copy(background = page)
    }
    CompositionLocalProvider(com.rova.core.designsystem.theme.LocalRovaColors provides warm,
        LocalContentColor provides warm.textPrimary) {
        MaterialTheme(
            colorScheme = com.rova.core.designsystem.theme.materialColorScheme(warm, RovaTheme.semantic),
            typography = MaterialTheme.typography, shapes = MaterialTheme.shapes, content = content,
        )
    }
}
