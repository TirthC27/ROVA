package com.rova.core.designsystem.component

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.style.TextDecoration
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Source credit / licence attribution line (photo, venue data, map data).
 *
 * Always visible text, never colour-only: when [url] is set the text is underlined and the whole
 * line opens [url] through [LocalUriHandler]. [linkLabel] is the accessibility click label
 * (announced as "Double tap to <linkLabel>"). Without [url] it is plain text.
 */
@Composable
fun RovaCreditLink(
    text: String,
    url: String?,
    modifier: Modifier = Modifier,
    linkLabel: String? = null,
    style: TextStyle = RovaTheme.typography.labelSmall,
    color: Color = RovaTheme.colors.textSecondary,
    contentPadding: PaddingValues = PaddingValues(vertical = 4.dp),
    maxLines: Int = 3,
) {
    val uriHandler = LocalUriHandler.current
    val link = if (url != null) {
        Modifier.clickable(onClickLabel = linkLabel) { runCatching { uriHandler.openUri(url) } }
    } else Modifier
    Text(
        text = text,
        style = style,
        color = color,
        textDecoration = if (url != null) TextDecoration.Underline else null,
        maxLines = maxLines,
        overflow = TextOverflow.Ellipsis,
        modifier = modifier.then(link).padding(contentPadding),
    )
}
