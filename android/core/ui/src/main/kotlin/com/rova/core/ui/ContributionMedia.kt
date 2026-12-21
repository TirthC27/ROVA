package com.rova.core.ui

import androidx.compose.animation.*
import androidx.compose.foundation.*
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.shape.*
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.clip
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import android.net.Uri
import android.content.Context
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import coil3.compose.AsyncImage
import com.rova.core.network.service.MediaService
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject
import kotlinx.coroutines.*
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.MultipartBody
import okhttp3.RequestBody.Companion.toRequestBody

@HiltViewModel
class ContributionUpload @Inject constructor(
    @ApplicationContext private val context: Context,
    private val service: MediaService,
) : ViewModel() {
    suspend fun upload(uri: Uri, purpose: String): String? = withContext(Dispatchers.IO) {
        val input = context.contentResolver
        if (uri.scheme != "content") return@withContext null
        val type = input.getType(uri) ?: return@withContext null
        if (type !in setOf("image/jpeg", "image/png", "image/webp")) return@withContext null
        val limit = 10 * 1024 * 1024
        val bytes = input.openInputStream(uri)?.use { stream ->
            val output = java.io.ByteArrayOutputStream()
            val buffer = ByteArray(8192)
            while (true) {
                val count = stream.read(buffer)
                if (count < 0) break
                if (output.size() + count > limit) return@withContext null
                output.write(buffer, 0, count)
            }
            output.toByteArray()
        } ?: return@withContext null
        val file = MultipartBody.Part.createFormData("file", "photo", bytes.toRequestBody(type.toMediaType()))
        service.uploadPhoto(file, purpose.toRequestBody("text/plain".toMediaType())).body()?.id
    }
}

@Composable
fun ContributionMedia(
    purpose: String, sticker: String?, photo: String?, enabled: Boolean,
    onMedia: (String?, String?) -> Unit, upload: ContributionUpload = hiltViewModel(),
) {
    val scope = rememberCoroutineScope()
    var open by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var preview by remember { mutableStateOf<Uri?>(null) }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null) scope.launch {
            busy = true
            failed = false
            onMedia(null, null)
            try {
                val id = upload.upload(uri, purpose)
                failed = id == null
                if (id != null) {
                    preview = uri
                    onMedia(null, id)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                failed = true
            } finally {
                busy = false
            }
        }
    }
    Row(verticalAlignment = Alignment.CenterVertically) {
        when {
            busy -> CircularProgressIndicator(Modifier.size(28.dp))
            photo != null && preview != null -> AsyncImage(preview, "Uploaded photo", Modifier.size(48.dp))
            sticker != null -> StickerArt(sticker, Modifier.size(52.dp))
        }
        TextButton(enabled = enabled && !busy, onClick = { open = true }) {
            Text(if (sticker == null) "Choose sticker" else "Change sticker")
        }
        TextButton(enabled = enabled && !busy, onClick = { picker.launch("image/*") }) {
            Text(if (photo == null) "Upload photo" else "Change photo")
        }
    }
    if (failed) Text("Upload failed. Check your connection and use a JPEG, PNG or WebP up to 10 MB.")
    if (open) StickerPicker(sticker, { onMedia(it, null); failed = false; open = false }, { open = false })
}

