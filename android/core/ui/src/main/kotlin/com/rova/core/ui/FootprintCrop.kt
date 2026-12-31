package com.rova.core.ui

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.graphics.Matrix
import android.graphics.Paint
import android.graphics.Rect
import android.net.Uri
import androidx.compose.foundation.*
import androidx.compose.foundation.gestures.detectTransformGestures
import androidx.compose.foundation.layout.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
import androidx.exifinterface.media.ExifInterface
import com.rova.core.designsystem.theme.RovaTheme
import java.io.ByteArrayOutputStream
import kotlinx.coroutines.*
import kotlin.math.*

internal enum class CropFormat(val x: Int, val y: Int) {
    Square(1, 1), Standard(4, 3), Landscape(3, 2);
    val ratio get() = x.toFloat() / y
}

internal class PhotoProblem(val detail: String) : Exception(detail)

internal fun readCropSource(context: Context, uri: Uri): Bitmap {
    val resolver = context.contentResolver
    fun stream() = resolver.openInputStream(uri) ?: throw PhotoProblem("Select the photo again to grant access.")
    val info = BitmapFactory.Options().apply { inJustDecodeBounds = true; inSampleSize = 1 }
    stream().use { BitmapFactory.decodeStream(it, null, info) }
    if (info.outMimeType !in setOf("image/jpeg", "image/png", "image/webp")) {
        throw PhotoProblem("Choose a JPEG, PNG or WebP image.")
    }
    // Bound decoded memory before allocating, independently of compressed file size.
    while ((info.outWidth.toLong() / info.inSampleSize) * (info.outHeight / info.inSampleSize) > 10_000_000) {
        info.inSampleSize *= 2
    }
    info.inJustDecodeBounds = false
    if (min(info.outHeight, info.outWidth) / info.inSampleSize < 320) throw PhotoProblem("Choose an image at least 320 pixels on each side.")
    val exif = stream().use { ExifInterface(it) }
    val source = stream().use { BitmapFactory.decodeStream(it, null, info) }
        ?: throw PhotoProblem("This photo could not be decoded. Choose another image.")
    val matrix = Matrix().apply {
        if (exif.isFlipped) postScale(-1f, 1f)
        postRotate(exif.rotationDegrees.toFloat())
    }
    return Bitmap.createBitmap(source, 0, 0, source.width, source.height, matrix, true)
        .also { if (it !== source) source.recycle() }
}

internal fun cropRect(image: Bitmap, format: CropFormat, zoom: Float, center: Offset): Rect {
    val units = floor(min(image.width.toFloat() / format.x, image.height.toFloat() / format.y) / zoom).toInt()
    val w = units * format.x
    val h = units * format.y
    val left = (center.x - w / 2f).roundToInt().coerceIn(0, image.width - w)
    val top = (center.y - h / 2f).roundToInt().coerceIn(0, image.height - h)
    return Rect(left, top, left + w, top + h)
}

// The same integer source rectangle drives both the preview and the encoded pixels.
internal fun encodeCrop(image: Bitmap, rect: Rect, format: CropFormat): ByteArray {
    require(rect.width() * format.y == rect.height() * format.x && rect.height() >= 320)
    require(Rect(0, 0, image.width, image.height).contains(rect))
    val height = min(1080, rect.height())
    val result = Bitmap.createBitmap(height / format.y * format.x, height, Bitmap.Config.ARGB_8888)
    try {
        android.graphics.Canvas(result).apply {
            drawColor(android.graphics.Color.WHITE)
            drawBitmap(image, rect, Rect(0, 0, width, height), Paint(Paint.FILTER_BITMAP_FLAG))
        }
        return ByteArrayOutputStream().use {
            check(result.compress(Bitmap.CompressFormat.JPEG, 93, it))
            it.toByteArray()
        }
    } finally {
        result.recycle()
    }
}

@Composable
internal fun FootprintCrop(uri: Uri, cancel: () -> Unit, confirm: (ByteArray) -> Unit) {
    val context = LocalContext.current
    var image by remember(uri) { mutableStateOf<Bitmap?>(null) }
    var problem by remember(uri) { mutableStateOf<String?>(null) }
    var saving by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(uri) {
        try {
            image = withContext(Dispatchers.IO) { readCropSource(context, uri) }
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            problem = (e as? PhotoProblem)?.detail ?: "Unable to read the photo. Select it again."
        }
    }
    Dialog(onDismissRequest = { if (!saving) cancel() }, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        Column(Modifier.fillMaxSize().background(RovaTheme.colors.background).safeDrawingPadding().padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)) {
            Text("Crop photo", style = RovaTheme.typography.title, color = RovaTheme.colors.textPrimary)
            val source = image
            if (source == null) {
                Text(problem ?: "Opening photo?")
                TextButton(cancel) { Text("Cancel") }
                return@Column
            }
            var format by rememberSaveable { mutableStateOf(CropFormat.Square) }
            var zoom by rememberSaveable(format) { mutableFloatStateOf(1f) }
            var cx by rememberSaveable(format) { mutableFloatStateOf(source.width / 2f) }
            var cy by rememberSaveable(format) { mutableFloatStateOf(source.height / 2f) }
            val rect = cropRect(source, format, zoom, Offset(cx, cy))
            val maxZoom = min(8f, min(source.width / format.ratio, source.height.toFloat()) / 324f).coerceAtLeast(1f)
            BoxWithConstraints(Modifier.fillMaxWidth().weight(1f), contentAlignment = Alignment.Center) {
                val w = minOf(maxWidth, maxHeight * format.ratio)
                Canvas(Modifier.width(w).aspectRatio(format.ratio).background(Color.White)
                    .pointerInput(source, format, saving) {
                        if (!saving) detectTransformGestures { focus, pan, factor, _ ->
                            val old = cropRect(source, format, zoom, Offset(cx, cy))
                            zoom = (zoom * factor).coerceIn(1f, maxZoom)
                            val next = cropRect(source, format, zoom, Offset(cx, cy))
                            val shift = focus - Offset(size.width / 2f, size.height / 2f)
                            val scale = next.width().toFloat() / size.width
                            val delta = shift * ((old.width() - next.width()).toFloat() / size.width) - pan * scale
                            cx = (old.exactCenterX() + delta.x).coerceIn(next.width()/2f, source.width - next.width()/2f)
                            cy = (old.exactCenterY() + delta.y).coerceIn(next.height()/2f, source.height - next.height()/2f)
                        }
                    }) {
                    drawContext.canvas.nativeCanvas.drawBitmap(source, rect, Rect(0, 0, size.width.toInt(), size.height.toInt()),
                        Paint(Paint.FILTER_BITMAP_FLAG))
                    drawRect(Color.White, style = Stroke(2.dp.toPx()))
                    for (fraction in listOf(1f/3f, 2f/3f)) {
                        val x = size.width * fraction
                        val y = size.height * fraction
                        drawLine(Color.White.copy(.5f), Offset(x, 0f), Offset(x, size.height))
                        drawLine(Color.White.copy(.5f), Offset(0f, y), Offset(size.width, y))
                    }
                }
            }
            Text(problem ?: if (rect.height() < 320) "Choose a larger image or a crop at least 320 pixels high."
                else "Drag to reposition. Pinch to zoom.", style = RovaTheme.typography.bodySmall)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceEvenly) {
                CropFormat.entries.forEach { option ->
                    FilterChip(selected = option == format, onClick = { format = option }, enabled = !saving,
                        label = { Text("${option.x}:${option.y}") })
                }
            }
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.SpaceBetween) {
                OutlinedButton(cancel, enabled = !saving) { Text("Cancel") }
                Button(enabled = rect.height() >= 320 && !saving, onClick = {
                    saving = true
                    scope.launch {
                        try {
                            val bytes = withContext(Dispatchers.Default) { encodeCrop(source, rect, format) }
                            confirm(bytes)
                        } catch (e: CancellationException) {
                            throw e
                        } catch (_: Exception) {
                            problem = "Could not prepare the photo. Please try again."
                        } finally {
                            saving = false
                        }
                    }
                }) { Text("Confirm") }
            }
        }
    }
}
