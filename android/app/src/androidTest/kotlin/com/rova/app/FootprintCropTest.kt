@file:Suppress("INVISIBLE_MEMBER", "INVISIBLE_REFERENCE")

package com.rova.app

import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.provider.MediaStore
import androidx.activity.compose.setContent
import androidx.compose.runtime.*
import androidx.compose.ui.test.*
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.lifecycle.ViewModelProvider
import androidx.test.platform.app.InstrumentationRegistry
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.ui.*
import kotlinx.coroutines.runBlocking
import org.junit.Rule
import org.junit.Test
import java.io.File

class FootprintCropTest {
    @get:Rule val ui = createAndroidComposeRule<MainActivity>()

    @Test fun confirmedUploads() {
        val inst = InstrumentationRegistry.getInstrumentation()
        org.junit.Assume.assumeTrue(BuildConfig.APP_MODE == "DEMO" &&
            InstrumentationRegistry.getArguments().getString("verifyUpload") == "true" &&
            BuildConfig.DEMO_API_BASE_URL == "http://127.0.0.1:8000")
        val context = inst.targetContext
        val resolver = context.contentResolver
        val log = File(context.filesDir, "upload-results.txt")
        if (InstrumentationRegistry.getArguments().getString("cropOnly") != "true") log.writeText("")
        Thread.sleep(2400)
        val upload = ui.runOnIdle { ViewModelProvider(ui.activity)[ContributionUpload::class.java] }
        val original = context.assets.open("nearby/Butterflybeach.jpg").use { BitmapFactory.decodeStream(it)!! }
        for ((index, format) in CropFormat.entries.withIndex()) {
            val mime = listOf("jpeg", "png", "webp")[index]
            val uri = checkNotNull(resolver.insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
                android.content.ContentValues().apply {
                    put("_display_name", "ROVA crop.$mime")
                    put("mime_type", "image/$mime")
                    put("is_pending", 1)
                }))
            try {
                resolver.openOutputStream(uri)!!.use { stream ->
                    val encoder = listOf(Bitmap.CompressFormat.JPEG, Bitmap.CompressFormat.PNG, Bitmap.CompressFormat.WEBP)[index]
                    check(original.compress(encoder, 95, stream))
                }
                var output: ByteArray? = null
                var cancelled = false
                fun show() = ui.activityRule.scenario.onActivity { activity ->
                    activity.setContent {
                        RovaTheme {
                            FootprintCrop(uri, { cancelled = true }) { output = it }
                        }
                    }
                }
                show()
                ui.waitUntil(15000) { ui.onAllNodesWithText("Confirm").fetchSemanticsNodes().isNotEmpty() }
                if (index == 0) {
                    ui.onNodeWithText("Cancel").performClick()
                    ui.runOnIdle { check(cancelled && output == null) }
                    show()
                }
                ui.onNodeWithText("${format.x}:${format.y}").performClick()
                ui.waitForIdle()
                val shot = inst.uiAutomation.takeScreenshot()
                File(context.filesDir,"crop_$mime.png").outputStream().use { shot.compress(Bitmap.CompressFormat.PNG,100,it) }
                shot.recycle()
                ui.onNodeWithText("Confirm").performClick()
                ui.waitUntil(15000) { output != null }
                val encoded = checkNotNull(output)
                if (InstrumentationRegistry.getArguments().getString("cropOnly") == "true") continue
                val id = runBlocking { upload.uploadCrop(encoded) }
                val url = checkNotNull(upload.previewFor(id))
                check(url == "${BuildConfig.DEMO_API_BASE_URL}/api/v1/media/$id")
                val returned = checkNotNull(runBlocking { upload.photoBytes(id) })
                val bitmap = checkNotNull(BitmapFactory.decodeByteArray(returned, 0, returned.size))
                check(bitmap.width * format.y == bitmap.height * format.x)
                check(bitmap.height in 320..original.height && bitmap.width <= original.width)
                log.appendText("$mime ${format.x}:${format.y} POST OK GET OK ${bitmap.width}x${bitmap.height} ${returned.size} bytes\n")
                if (format == CropFormat.Standard) File(context.filesDir, "crop-test-id").writeText(id)
                bitmap.recycle()
            } finally {
                resolver.delete(uri, null, null)
            }
        }
        original.recycle()
    }
}
