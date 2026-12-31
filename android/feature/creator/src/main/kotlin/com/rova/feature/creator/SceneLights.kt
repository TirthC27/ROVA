package com.rova.feature.creator

import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.offset
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.selection.toggleable
import androidx.compose.runtime.Composable
import androidx.compose.runtime.MutableState
import androidx.compose.runtime.State
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Modifier
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.Role
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.Dp
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.feature.creator.art.hangingLamps
import com.rova.feature.creator.art.signSpecs

/** One switchable light: the pieces of its group fade between the unlit and lit painting. */
internal class SceneLight(val group: String, val name: String, val left: Dp, val top: Dp, val width: Dp, val on: MutableState<Boolean>, val level: State<Float>)

/** Lower edge of the touch area of a board's lamp; the board itself is tappable from here down. */
internal fun Scene.boardLampBottom(index: Int): Dp = u(signSpecs[index].y + 12f)
internal fun Scene.hangingLampTop(index: Int): Dp = u(hangingLamps[index].y - 34f)

@Composable
internal fun Scene.rememberSceneLights(): List<SceneLight> {
    val touch = 48.dp
    val lights = ArrayList<SceneLight>(9)
    lights += light("home", stringResource(if (alpine) R.string.creator_cabin else R.string.creator_hut), u(570f), u(872f) - touch / 2, maxOf(touch, u(188f)), alpine || night)
    if (!night) return lights
    val campX = if (alpine) 268f else 78f; val campY = if (alpine) 644f else 712f
    lights += light("camp", stringResource(R.string.creator_lantern), maxOf(0.dp, u(campX) - touch / 2), u(campY) - touch / 2, touch, true)
    signSpecs.forEachIndexed { i, s ->
        lights += light("sign$i", stringResource(R.string.creator_board_lamp, i + 1), u(s.coin - 12f) - touch / 2, boardLampBottom(i) - touch, touch, true)
    }
    if (!alpine) {
        lights += light("beam", stringResource(R.string.creator_lighthouse), u(440f) - touch / 2, u(474f) - touch / 2, touch, true)
        hangingLamps.forEachIndexed { i, l ->
            lights += light("hanging$i", stringResource(R.string.creator_hanging, i + 1), u(l.x) - touch / 2, hangingLampTop(i), touch, true)
        }
    }
    return lights
}

@Composable
private fun Scene.light(group: String, name: String, left: Dp, top: Dp, width: Dp, lit: Boolean): SceneLight {
    val on = rememberSaveable(alpine, night, group) { mutableStateOf(lit) }
    val level = animateFloatAsState(if (on.value) 1f else 0f, tween(RovaTheme.motion.durationMillis(420)), label = group)
    return SceneLight(group, name, left, top, width, on, level)
}

@Composable
internal fun LightSwitches(lights: List<SceneLight>) = lights.forEach { l ->
    Box(
        Modifier.offset(l.left, l.top).size(l.width, 48.dp)
            .toggleable(l.on.value, remember { MutableInteractionSource() }, indication = null, role = Role.Switch) { l.on.value = it }
            .semantics { contentDescription = l.name },
    )
}
