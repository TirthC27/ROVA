package com.rova.feature.creator.art

import android.app.ActivityManager
import android.content.ComponentCallbacks2
import android.content.Context
import android.content.res.Configuration
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.RectF
import android.os.Build
import android.util.Log
import android.util.LruCache
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.State
import androidx.compose.runtime.getValue
import androidx.compose.runtime.key
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.layout.boundsInWindow
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Deferred
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.async
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File
import java.util.concurrent.ConcurrentHashMap
import kotlin.math.ceil
import kotlin.math.floor

/** A piece after painting, aligned to whole pixels so it is never resampled. */
internal class Drawn(val id: String, val image: ImageBitmap, val x: Float, val y: Float, val light: String?, val adds: Boolean)

internal class StageArt(val name: String, val unit: Float, val pieces: List<Drawn>, val bytes: Int)

/**
 * Painted stages, so going back and forth between screens never repaints. Sized on first use to
 * min(112 MB, a quarter of the memory class), halved on low-RAM devices; halved on RUNNING_LOW and
 * emptied once the UI is hidden.
 */
@Volatile private var stageCache: LruCache<String, StageArt>? = null

private fun stages(context: Context): LruCache<String, StageArt> = stageCache ?: synchronized(StageArt::class) {
    stageCache ?: newStageCache(context.applicationContext).also { stageCache = it }
}

private fun stageCacheBytes(memoryClassMb: Int, lowRam: Boolean): Int {
    val mb = minOf(112, memoryClassMb / 4)
    return (if (lowRam) mb / 2 else mb).coerceAtLeast(1) * 1024 * 1024
}

private fun newStageCache(app: Context): LruCache<String, StageArt> {
    val activity = app.getSystemService(ActivityManager::class.java)
    // Robolectric reports memory class 16 (a 4 MB cap); tests keep the full cap so revisits stay cache hits.
    val bytes = if (onDevice) stageCacheBytes(activity.memoryClass, activity.isLowRamDevice) else 112 * 1024 * 1024
    val cache = object : LruCache<String, StageArt>(bytes) {
        override fun sizeOf(key: String, value: StageArt) = value.bytes
    }
    app.registerComponentCallbacks(object : ComponentCallbacks2 {
        // RUNNING_* levels reach apps only below API 34; UI_HIDDEN and above arrive on every version.
        @Suppress("DEPRECATION")
        override fun onTrimMemory(level: Int) {
            if (level >= ComponentCallbacks2.TRIM_MEMORY_UI_HIDDEN) cache.evictAll()
            else if (level >= ComponentCallbacks2.TRIM_MEMORY_RUNNING_LOW) cache.trimToSize(cache.maxSize() / 2)
        }
        override fun onConfigurationChanged(newConfig: Configuration) = Unit
        @Deprecated("Deprecated in Java")
        override fun onLowMemory() = cache.evictAll()
    })
    return cache
}

/** Stages being painted right now; screenshot tests wait for it to reach zero. */
internal val stagesInProgress = java.util.concurrent.atomic.AtomicInteger()

internal suspend fun <T> painting(work: suspend () -> T): T {
    stagesInProgress.incrementAndGet()
    return try { withContext(Dispatchers.Default) { work() } } finally { stagesInProgress.decrementAndGet() }
}

@Volatile private var symbol: Bitmap? = null

internal fun brandSymbol(context: Context): Bitmap = symbol ?: symbolMask(
    BitmapFactory.decodeResource(context.resources, com.rova.core.brand.R.drawable.rova_board_symbol, BitmapFactory.Options().apply { inScaled = false }),
).also { symbol = it }

private val onDevice = !"robolectric".equals(Build.FINGERPRINT, ignoreCase = true)

private const val TAG = "RovaArt"

/** Paintings in progress. They outlive the screen, so leaving half-way does not waste the work. */
private val studio = CoroutineScope(SupervisorJob() + Dispatchers.Default)
private val inFlight = ConcurrentHashMap<String, Deferred<StageArt>>()

private fun Scenery.frame(p: Piece, px: Float) = RectF(
    // Cropped to the visible page and snapped to the pixel grid.
    floor(maxOf(0f, p.x) * px), floor(maxOf(0f, p.y) * px),
    ceil(minOf(width, p.x + p.w) * px), ceil(minOf(height, p.y + p.h) * px),
)

private suspend fun Scenery.eachPiece(work: (Int, Piece) -> Bitmap): List<Bitmap> = coroutineScope {
    // The largest first, so no core is left finishing one on its own.
    val jobs = pieces.indices.sortedByDescending { pieces[it].run { w * h } }.associateWith { async { work(it, pieces[it]) } }
    pieces.indices.map { jobs.getValue(it).await() }
}

private fun Scenery.assemble(images: List<Bitmap>, px: Float) = StageArt(
    id, px, pieces.mapIndexed { i, p -> frame(p, px).let { Drawn(p.id, images[i].asImageBitmap(), it.left, it.top, p.light, p.adds) } },
    images.sumOf { it.width * it.height * 4 },
)

/**
 * Paints every piece of [scenery] at [width] pixels across, in parallel, away from the main thread.
 * With a [folder], the painted pieces are kept there and later launches only have to read them.
 */
internal suspend fun paintStage(scenery: Scenery, width: Int, mood: Mood, mark: Bitmap?, folder: File? = null): StageArt = withContext(Dispatchers.Default) {
    val start = System.nanoTime()
    val px = width / scenery.width
    fun report(how: String, art: StageArt) {
        // Measure on a device with: adb shell setprop log.tag.RovaArt DEBUG
        if (Log.isLoggable(TAG, Log.DEBUG)) Log.d(TAG, "$how ${scenery.id} ${mood.name} ${width}px: ${(System.nanoTime() - start) / 1_000_000} ms, ${art.pieces.size} pieces, ${art.bytes / 1_048_576} MB")
    }
    if (folder != null && folder.isDirectory) {
        val options = { BitmapFactory.Options().apply { inPreferredConfig = Bitmap.Config.HARDWARE; inScaled = false } }
        val kept = runCatching { scenery.eachPiece { i, _ -> checkNotNull(BitmapFactory.decodeFile(File(folder, "$i.webp").path, options())) } }.getOrNull()
        if (kept != null) return@withContext scenery.assemble(kept, px).also { report("read", it) }
        folder.deleteRecursively()
    }
    val soft = scenery.eachPiece { _, p ->
        val f = scenery.frame(p, px)
        Painter(f.width() / px, f.height() / px, px, mood, mark, f.left / px, f.top / px).also { it.lamps = p.lamps }.also(p.paint).bitmap
    }
    if (!onDevice) return@withContext scenery.assemble(soft, px)
    // A hardware copy lives in graphics memory and needs no upload on first draw.
    val hard = soft.map { it.copy(Bitmap.Config.HARDWARE, false) }
    if (hard.any { it == null }) return@withContext scenery.assemble(soft, px)
    if (folder != null) studio.launch { keep(soft, folder); soft.forEach { it.recycle() } } else soft.forEach { it.recycle() }
    scenery.assemble(hard.filterNotNull(), px).also { report("painted", it) }
}

/** Written beside its final place and renamed, so a half-written set is never read. */
private suspend fun keep(images: List<Bitmap>, folder: File) = runCatching {
    val draft = File(folder.parentFile, folder.name + ".draft").apply { deleteRecursively(); check(mkdirs()) }
    val format = Bitmap.CompressFormat.WEBP_LOSSY
    coroutineScope {
        images.forEachIndexed { i, image ->
            launch { File(draft, "$i.webp").outputStream().use { check(image.compress(format, 95, it)) } }
        }
    }
    check(draft.renameTo(folder))
}

/** One folder per installed build: an update repaints with its own artwork and drops the old. */
private fun galleryFolder(context: Context): File? {
    if (!onDevice) return null
    val build = context.packageManager.getPackageInfo(context.packageName, 0).lastUpdateTime.toString()
    val root = File(context.cacheDir, "creator-art")
    root.listFiles()?.filter { it.name != build }?.forEach { it.deleteRecursively() }
    return File(root, build).apply { mkdirs() }
}

private suspend fun stageArt(context: Context, name: String, width: Int, mood: Mood, build: () -> Scenery): StageArt =
    inFlight.computeIfAbsent(name) {
        studio.async {
            try {
                val folder = galleryFolder(context)?.let { File(it, name.replace('|', '_')) }
                paintStage(build(), width, mood, brandSymbol(context), folder).also { stages(context).put(name, it) }
            } finally {
                inFlight.remove(name)
            }
        }
    }.await()

@Composable
internal fun rememberMood(): Mood = Mood.of(RovaTheme.visualTheme == VisualTheme.MOUNTAIN, RovaTheme.colors.isDark)

@Composable
internal fun rememberStageArt(id: String, width: Int, mood: Mood, build: () -> Scenery): StageArt? {
    val context = LocalContext.current.applicationContext
    val name = "$id|${mood.name}|$width"
    return key(name) {
        produceState(stages(context).get(name), name) {
            if (value == null && width > 0) {
                value = painting { stageArt(context, name, width, mood, build) }
            }
        }.value
    }
}

/** 0 until the art is ready, then a short rise. Instant when it was already painted. */
@Composable
internal fun rememberReveal(art: StageArt?): State<Float> {
    val reveal = remember { Animatable(if (art != null) 1f else 0f) }
    val duration = RovaTheme.motion.durationMillis(260)
    LaunchedEffect(art != null) { if (art != null) reveal.animateTo(1f, tween(duration)) else reveal.snapTo(0f) }
    return reveal.asState()
}

/** Draws a painted stage. [level] gives the brightness of each light group and is read only while drawing. */
@Composable
internal fun Stage(art: StageArt?, reveal: State<Float>, modifier: Modifier = Modifier, level: (String) -> Float = { 1f }) {
    if (art == null) return
    var visible by remember { mutableStateOf(false) }
    val motion = rememberStageMotion(art, visible)
    val interaction = if (motion == null || motion.form) Modifier else Modifier.brushLeaves(motion.brush, true)
    Canvas(modifier.then(interaction).onGloballyPositioned {
        visible = !it.boundsInWindow().isEmpty
    }.graphicsLayer()) {
        val shown = reveal.value
        val time = motion?.seconds?.floatValue ?: 0f
        for (i in art.pieces.indices) {
            val p = art.pieces[i]
            val alpha = shown * if (p.light == null) 1f else level(p.light) * (motion?.shimmer(p.light, time) ?: 1f)
            if (alpha <= 0f || motion?.draw(drawContext.canvas.nativeCanvas, i, p, alpha, time) == true) continue
            drawImage(p.image, Offset(p.x, p.y), alpha, blendMode = if (p.adds) BlendMode.Plus else BlendMode.SrcOver)
        }
    }
}

/** Melts the sides into the page on displays wider than the scenery. */
internal fun Modifier.softSides(wide: Boolean, page: Color): Modifier = if (!wide) this else clipToBounds().drawWithContent {
    drawContent()
    val edge = size.width * .13f
    drawRect(Brush.horizontalGradient(0f to page, 1f to page.copy(alpha = 0f), startX = 0f, endX = edge), size = Size(edge, size.height))
    drawRect(Brush.horizontalGradient(0f to page.copy(alpha = 0f), 1f to page, startX = size.width - edge, endX = size.width), Offset(size.width - edge, 0f), Size(edge + 1f, size.height))
}

/** A complete non-interactive vignette sized by its width. */
@Composable
internal fun Vignette(id: String, modifier: Modifier, build: (Mood) -> Scenery) {
    val mood = rememberMood()
    BoxWithConstraints(modifier) {
        val art = rememberStageArt(id, constraints.maxWidth, mood) { build(mood) }
        Stage(art, rememberReveal(art), Modifier.fillMaxSize())
    }
}
