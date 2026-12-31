@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.os.Debug
import android.os.Handler
import android.os.HandlerThread
import android.os.SystemClock
import android.util.Log
import android.view.FrameMetrics
import android.view.InputDevice
import android.view.MotionEvent
import android.view.View
import android.view.ViewGroup
import android.view.Window
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Rect
import androidx.compose.ui.node.RootForTest
import androidx.compose.ui.semantics.SemanticsNode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.semantics.getOrNull
import androidx.lifecycle.Lifecycle
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.common.ui.UiState
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.*
import com.rova.feature.creator.*
import org.junit.Assume.assumeTrue
import org.junit.Test

/** Opt-in, demo-only. Keep the real Choreographer running while poking the rendered scene. */
class CreatorMotionTest {
    private val inst = InstrumentationRegistry.getInstrumentation()
    private val args = InstrumentationRegistry.getArguments()
    private lateinit var window: Window

    private fun root(view: View): RootForTest? {
        if (view is RootForTest) return view
        if (view is ViewGroup) for (i in 0 until view.childCount) root(view.getChildAt(i))?.let { return it }
        return null
    }

    private fun SemanticsNode.lookup(label: String): SemanticsNode? {
        if (config.getOrNull(SemanticsProperties.TestTag) == label ||
            config.getOrNull(SemanticsProperties.ContentDescription)?.contains(label) == true ||
            config.getOrNull(SemanticsProperties.Text)?.any { it.text == label } == true) return this
        for (child in children) child.lookup(label)?.let { return it }
        return null
    }

    private fun bounds(label: String): Rect {
        val until = SystemClock.uptimeMillis() + 80_000
        while (SystemClock.uptimeMillis() < until) {
            var result: Rect? = null
            inst.runOnMainSync {
                if (window.decorView.hasWindowFocus()) {
                    root(window.decorView)?.semanticsOwner?.unmergedRootSemanticsNode?.lookup(label)?.let {
                        result = Rect(it.positionInWindow, androidx.compose.ui.geometry.Size(it.size.width.toFloat(), it.size.height.toFloat()))
                    }
                }
            }
            result?.let { if (it.width > 0) return it }
            Thread.sleep(110)
        }
        error("Missing $label")
    }

    private fun stroke(from: Offset, distance: Float = 0f, ms: Long = 85) {
        val start = SystemClock.uptimeMillis()
        fun event(action: Int, x: Float) {
            val e = MotionEvent.obtain(start, SystemClock.uptimeMillis(), action, x, from.y, 0)
            e.source = InputDevice.SOURCE_TOUCHSCREEN
            try { check(inst.uiAutomation.injectInputEvent(e, true)) } finally { e.recycle() }
        }
        event(MotionEvent.ACTION_DOWN, from.x)
        while (SystemClock.uptimeMillis() - start < ms) {
            Thread.sleep(20)
            if (distance != 0f) event(MotionEvent.ACTION_MOVE, from.x + distance *
                ((SystemClock.uptimeMillis()-start).toFloat()/ms).coerceAtMost(1f))
        }
        event(MotionEvent.ACTION_UP, from.x + distance)
    }

    private fun report(value: String) {
        Log.i("RovaMotion", value)
        inst.sendStatus(2, android.os.Bundle().apply { putString("result", value) })
    }

    @Test fun livingScene() {
        assumeTrue(BuildConfig.APP_MODE == "DEMO" && args.containsKey("motionTheme"))
        val landscape = VisualTheme.valueOf(args.getString("motionTheme")!!)
        val mode = Appearance.valueOf(args.getString("motionAppearance")!!)
        var reduced by mutableStateOf(false)
        val data = CreatorOverview(CreatorApplicationStatus.NONE, null, null, CreatorProgramme(100, 17, false, "published", null, 2500))
        val applied = java.util.concurrent.atomic.AtomicBoolean()
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            scenario.onActivity { activity ->
                window = activity.window
                androidx.core.view.WindowCompat.getInsetsController(window, window.decorView).apply {
                    isAppearanceLightStatusBars = mode == Appearance.LIGHT
                    isAppearanceLightNavigationBars = mode == Appearance.LIGHT
                }
                activity.setContent {
                    RovaTheme(landscape, mode, reducedMotion = reduced) {
                        CreatorPalette {
                            CreatorProgramContent(CreatorProgramUiState(UiState.Content(data)), {}, {}, {},
                                { applied.set(true) }, {}, {})
                        }
                    }
                }
            }
            val art = bounds("creator-landscape")
            val unit = art.width / 891f
            fun point(x: Int, y: Int) = art.topLeft + Offset(x * unit, y * unit)
            Thread.sleep(950)
            report("READY-${args.getString("token")} $landscape $mode $art")
            Thread.sleep(1850)
            // A cropped stage can extend behind Android's back gesture inset.
            stroke(point(115, 1480), 111 * unit, 1370)
            Thread.sleep(650)
            stroke(point(145, 1100), -109 * unit, 1180)
            Thread.sleep(650)
            val home = bounds(if (landscape == VisualTheme.MOUNTAIN) "Cabin windows" else "Beach hut windows").center
            stroke(home)
            Thread.sleep(770)
            stroke(home)
            if (mode == Appearance.DARK) {
                val lamp = bounds("Travel lantern").center
                stroke(lamp)
                Thread.sleep(740)
                stroke(lamp)
            }
            stroke(bounds("1. Apply").center)
            Thread.sleep(1080)
            stroke(point(440, 176))
            Thread.sleep(2700)
            val thread = HandlerThread("FrameSample").apply { start() }
            val durations = java.util.concurrent.ConcurrentLinkedQueue<Long>()
            val sample = Window.OnFrameMetricsAvailableListener { _, frame, _ ->
                durations.add(frame.getMetric(FrameMetrics.TOTAL_DURATION))
            }
            try {
                window.addOnFrameMetricsAvailableListener(sample, Handler(thread.looper))
                val before = Debug.getPss()
                val duration = args.getString("sampleMs")?.toLong() ?: 8000L
                Thread.sleep(duration)
                val times = durations.toList().sorted()
                check(times.size > 3) { "No foreground movement" }
                report("sampleMs=$duration frames=${times.size} over16ms=${times.count { it > 16_666_667L }} " +
                    "medianMs=${times[times.size/2]/1e6} p95Ms=${times[times.size*95/100]/1e6} pssKb=$before->${Debug.getPss()}")
                scenario.moveToState(Lifecycle.State.CREATED)
                Thread.sleep(650)
                durations.clear()
                Thread.sleep(1000)
                report("backgroundFrames=${durations.size}")
                check(durations.size <= 1)
                scenario.moveToState(Lifecycle.State.RESUMED)
                scenario.onActivity { reduced = true }
                Thread.sleep(1400)
                durations.clear()
                Thread.sleep(1200)
                report("reducedFrames=${durations.size}")
                check(durations.size < 5)
                stroke(bounds("Apply now").center)
                Thread.sleep(500)
                check(applied.get())
            } finally {
                window.removeOnFrameMetricsAvailableListener(sample)
                thread.quitSafely()
            }
        }
    }
}
