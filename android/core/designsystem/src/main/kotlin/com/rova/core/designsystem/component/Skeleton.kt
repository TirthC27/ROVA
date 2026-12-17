package com.rova.core.designsystem.component

import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.runtime.Composable
import androidx.compose.runtime.State
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.drawBehind
import androidx.compose.ui.graphics.Shape
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.clearAndSetSemantics
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme

/**
 * Loading placeholder block. Pulses gently; under reduced motion it is static (no infinite
 * animation is started). Decorative: wrap groups in [RovaSkeletonCard] or give the
 * container a "Loading" description.
 */
@Composable
fun RovaSkeleton(
    modifier: Modifier = Modifier,
    shape: Shape = RovaTheme.shapes.small,
) {
    val color = RovaTheme.colors.surfaceSecondary
    val alpha = skeletonAlpha(RovaTheme.motion.reducedMotion)
    Box(
        modifier = modifier
            .clip(shape)
            .clearAndSetSemantics { }
            .drawBehind { drawRect(color.copy(alpha = color.alpha * alpha.value)) },
    )
}

/** Card-shaped loading placeholder (image block plus two text lines), announced as "Loading". */
@Composable
fun RovaSkeletonCard(modifier: Modifier = Modifier) {
    val loading = stringResource(R.string.rova_ds_state_loading)
    Column(
        modifier = modifier.clearAndSetSemantics { contentDescription = loading },
        verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs),
    ) {
        RovaSkeleton(Modifier.fillMaxWidth().aspectRatio(1.8f), shape = RovaTheme.shapes.medium)
        RovaSkeleton(Modifier.fillMaxWidth(0.6f).height(18.dp).padding(top = 2.dp))
        RovaSkeleton(Modifier.fillMaxWidth(0.4f).height(14.dp))
    }
}

/** Pulse alpha: an infinite 900 ms fade, or a constant 1 under reduced motion (no animation started). */
@Composable
internal fun skeletonAlpha(reducedMotion: Boolean): State<Float> {
    if (reducedMotion) return remember { mutableFloatStateOf(1f) }
    val transition = rememberInfiniteTransition(label = "skeleton")
    return transition.animateFloat(
        initialValue = 1f,
        targetValue = 0.55f,
        animationSpec = infiniteRepeatable(tween(durationMillis = 900), repeatMode = RepeatMode.Reverse),
        label = "skeletonAlpha",
    )
}
