package com.rova.core.brand

import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Single source for canonical ROVA brand geometry.
 *
 * BLOCKER (docs/BLOCKERS.md, BLK-BRAND-01): the owner-approved vector masters (angular symbol
 * and custom wordmark, option 10) are not in the repository. Until they are imported,
 * [hasApprovedMasters] is false and every brand component renders a labelled
 * "BRAND ASSET PENDING" placeholder. No traced, guessed or typed wordmark is used, and the
 * release brand check fails while placeholders are in use. Lane B owns this module.
 */
object RovaBrandPaths {
    const val hasApprovedMasters: Boolean = false
}

/** Standalone canonical symbol (main headers, splash). */
@Composable
fun RovaBrandMark(modifier: Modifier = Modifier, height: Dp = 30.dp) {
    BrandPlaceholder(modifier = modifier, width = height, height = height, compact = true)
}

/** Canonical custom wordmark (never a typed string). */
@Composable
fun RovaWordmark(modifier: Modifier = Modifier, height: Dp = 22.dp) {
    BrandPlaceholder(modifier = modifier, width = height * 4, height = height, compact = false)
}

/** Approved horizontal lockup: symbol + wordmark with fixed spacing. */
@Composable
fun RovaBrandLockup(modifier: Modifier = Modifier, height: Dp = 30.dp) {
    Row(modifier = modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        RovaBrandMark(height = height)
        RovaWordmark(height = height * 0.75f)
    }
}

/** Premium lockup: canonical lockup plus a separate "Plus" text label (never a new logo). */
@Composable
fun RovaPlusLockup(modifier: Modifier = Modifier, height: Dp = 26.dp) {
    Row(modifier = modifier, verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        RovaBrandLockup(height = height)
        Text(
            text = stringResource(R.string.rova_brand_plus_label),
            style = RovaTheme.typography.titleSmall,
            color = RovaTheme.colors.primary,
        )
    }
}

@Composable
private fun BrandPlaceholder(modifier: Modifier, width: Dp, height: Dp, compact: Boolean) {
    val description = stringResource(R.string.rova_brand_content_description)
    Box(
        modifier = modifier
            .width(width)
            .height(height)
            .border(1.dp, RovaTheme.colors.outline, RovaTheme.shapes.small)
            .semantics { contentDescription = description },
        contentAlignment = Alignment.Center,
    ) {
        Text(
            text = stringResource(if (compact) R.string.rova_brand_pending_short else R.string.rova_brand_pending),
            style = RovaTheme.typography.technical.copy(fontSize = 8.sp, lineHeight = 9.sp),
            color = RovaTheme.colors.textSecondary,
            textAlign = TextAlign.Center,
            modifier = Modifier.padding(2.dp),
        )
    }
}
