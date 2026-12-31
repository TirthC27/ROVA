@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.util.Log
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.feature.creator.art.*
import kotlinx.coroutines.delay
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/** Times the cold painting of the Creator Program scenery. Read with: adb logcat -s RovaPaint */
class CreatorPaintTest {
    private val context = InstrumentationRegistry.getInstrumentation().targetContext

    @Test fun stages(): Unit = runBlocking {
        val moods = if (InstrumentationRegistry.getArguments().getString("creatorPaint") == "all") Mood.all else listOf(Mood.all.first(), Mood.all.last())
        for (mood in moods) {
            val scenes = listOf<() -> Scenery>({ programme(mood) }, { formHeader(mood, FormArt.Details) }, { formFooter(mood, FormArt.Details) })
            for (build in scenes) {
                val start = System.nanoTime()
                val scenery = build()
                val art = paintStage(scenery, 1080, mood, brandSymbol(context))
                Log.i("RovaPaint", "${scenery.id} ${mood.name}: ${(System.nanoTime() - start) / 1_000_000} ms wall, ${art.pieces.size} pieces, ${art.bytes / 1_048_576} MB")
                assertTrue(art.pieces.size == scenery.pieces.size)
            }
        }
        // A second visit reads the kept pieces instead of painting them.
        val gallery = File(context.cacheDir, "paint-test").apply { deleteRecursively(); mkdirs() }
        val folder = File(gallery, "programme")
        paintStage(programme(Mood.all.last()), 1080, Mood.all.last(), brandSymbol(context), folder)
        val saved = System.nanoTime()
        while (!folder.isDirectory && System.nanoTime() - saved < 60e9) delay(20)
        Log.i("RovaPaint", "saved after ${(System.nanoTime() - saved) / 1_000_000} ms, ${folder.walk().sumOf { it.length() } / 1024} KB")
        val read = System.nanoTime()
        paintStage(programme(Mood.all.last()), 1080, Mood.all.last(), brandSymbol(context), folder)
        Log.i("RovaPaint", "read back in ${(System.nanoTime() - read) / 1_000_000} ms")
        gallery.deleteRecursively()

        // Where the time goes, one element at a time.
        val mood = Mood.all.last()
        val slow = programme(mood).pieces.map { p ->
            val start = System.nanoTime()
            p.render(1080 / STAGE, mood, brandSymbol(context)).recycle()
            p.id to (System.nanoTime() - start) / 1_000_000
        }
        Log.i("RovaPaint", "single thread ${slow.sumOf { it.second }} ms: " + slow.sortedByDescending { it.second }.take(12).joinToString { "${it.first} ${it.second}" })
        Unit
    }
}
