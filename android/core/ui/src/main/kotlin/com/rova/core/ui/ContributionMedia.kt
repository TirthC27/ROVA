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
import com.rova.core.designsystem.component.PostArtwork
import com.rova.core.designsystem.component.PostArt
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme
import android.net.Uri
import android.content.Context
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import coil3.ImageLoader
import coil3.compose.AsyncImage
import coil3.decode.DataSource
import coil3.decode.ImageSource
import coil3.fetch.Fetcher
import coil3.fetch.SourceFetchResult
import coil3.key.Keyer
import coil3.request.CachePolicy
import coil3.request.ImageRequest
import coil3.request.Options
import com.rova.core.network.service.MediaService
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import kotlinx.coroutines.flow.StateFlow
import okio.Buffer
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
    sessions: SessionRepository,
) : ViewModel() {
    // A successful upload replaces the draft atomically. Failed replacements leave its media intact.
    suspend fun uploadCrop(bytes: ByteArray): String = withContext(Dispatchers.IO) {
        val info = android.graphics.BitmapFactory.Options().apply { inJustDecodeBounds = true }
        android.graphics.BitmapFactory.decodeByteArray(bytes, 0, bytes.size, info)
        require(info.outMimeType == "image/jpeg" && info.outHeight in 320..1080 &&
            CropFormat.entries.any { info.outWidth * it.y == info.outHeight * it.x })
        if (bytes.size > 10 * 1024 * 1024) throw PhotoProblem("The cropped photo exceeds 10 MB.")
        val file = MultipartBody.Part.createFormData("file", "footprint.jpg", bytes.toRequestBody("image/jpeg".toMediaType()))
        val response = service.uploadPhoto(file, "footprint".toRequestBody("text/plain".toMediaType()))
        val result = response.body() ?: run {
            response.errorBody()?.close()
            throw PhotoProblem(when (response.code()) {
                401, 403 -> "Sign in again to upload a photo."
                413 -> "The cropped photo exceeds the upload limit."
                415, 422 -> "The server could not read this photo. Choose another image."
                429 -> "Photo upload limit reached. Try again later. Your existing selection is unchanged."
                else -> "Photo upload failed (HTTP ${response.code()}). Please retry."
            })
        }
        val url = result.url ?: throw PhotoProblem("The photo is not available for preview.")
        lastPhoto = result.id to url
        result.id
    }

    internal fun restorePreview(id: String, url: String) {
        lastPhoto = id to url
    }

    /** The signed-in account keys owner-only photos in Coil's memory cache ([OwnerMediaKeyer]). */
    internal val session: StateFlow<SessionState> = sessions.state

    private var lastPhoto: Pair<String, String>? = null
    fun previewFor(id: String?): String? = lastPhoto?.takeIf { it.first == id }?.second

    suspend fun upload(uri: Uri, purpose: String): String? = withContext(Dispatchers.IO) {
        require(purpose != "footprint") { "Footprint photos require a confirmed crop" }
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
            ?.also { lastPhoto = it to uri.toString() }
    }
}

@Composable
fun ContributionMedia(
    purpose: String, sticker: String?, photo: String?, enabled: Boolean,
    onMedia: (String?, String?) -> Unit, upload: ContributionUpload = hiltViewModel(),
    onBusy: (Boolean) -> Unit = {},
    onPreview: (String?) -> Unit = {},
) {
    val scope = rememberCoroutineScope()
    var open by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var failed by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var crop by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf<Uri?>(null) }
    if (purpose == "footprint") crop?.let { uri ->
        FootprintCrop(uri, cancel = { crop = null }) { bytes ->
            crop = null
            busy = true
            onBusy(true)
            error = null
            scope.launch {
                try {
                    val id = upload.uploadCrop(bytes)
                    onMedia(null, id)
                    onPreview(upload.previewFor(id))
                } catch (e: CancellationException) {
                    throw e
                } catch (e: PhotoProblem) {
                    error = e.detail
                } catch (_: java.io.IOException) {
                    error = "Could not reach ROVA. Check your connection and retry."
                } catch (_: Exception) {
                    error = "Unable to upload this photo. Please retry."
                } finally {
                    busy = false
                    onBusy(false)
                }
            }
        }
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.GetContent()) { uri ->
        if (uri != null && purpose == "footprint") {
            error = null
            crop = uri
        } else if (uri != null) scope.launch {
            busy = true
            failed = false
            val previous = upload.previewFor(photo)
            onMedia(null, null)
            onPreview(uri.toString())
            try {
                val id = upload.upload(uri, purpose)
                failed = id == null
                if (id != null) {
                    onMedia(null, id)
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: Exception) {
                failed = true
            } finally {
                if (failed || !currentCoroutineContext().isActive) {
                    onMedia(sticker, photo)
                    onPreview(previous)
                }
                busy = false
            }
        }
    }
    Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (purpose == "footprint") {
            listOf(
                (if (sticker == null) "Add sticker" else "Change sticker") to { open = true },
                (if (busy) "Uploading…" else if (photo == null) "Add photo" else "Replace photo") to { picker.launch("image/*") }
            ).forEachIndexed { index, (label, action) ->
                OutlinedButton(action, Modifier.weight(1f).heightIn(min = 52.dp), enabled = enabled && !busy,
                    shape = RoundedCornerShape(16.dp), contentPadding = PaddingValues(6.dp),
                    border = BorderStroke(1.dp, RovaTheme.colors.outline)) {
                    PostArtwork(if (index == 0) PostArt.ADD_STICKER_ART else PostArt.ADD_PHOTO_ART, Modifier.size(37.dp, 30.dp))
                    Spacer(Modifier.width(6.dp))
                    Text(label, style = RovaTheme.typography.label, color = RovaTheme.colors.textAccent)
                }
            }
        } else {
            com.rova.core.designsystem.component.RovaSecondaryButton(
                if (sticker == null) "Add sticker" else "Change sticker",
                onClick = { open = true }, enabled = enabled && !busy, modifier = Modifier.weight(1f))
            com.rova.core.designsystem.component.RovaSecondaryButton(
                if (busy) "Uploading…" else if (photo == null) "Add photo" else "Replace photo",
                onClick = { picker.launch("image/*") }, enabled = enabled && !busy, modifier = Modifier.weight(1f))
        }
    }
    if (photo != null) TextButton(enabled = enabled && !busy, onClick = {
        onMedia(null, null)
        onPreview(null)
    }) { Text("Remove photo") }
    error?.let { Text(it, color = RovaTheme.semantic.error, style = RovaTheme.typography.bodySmall) }
    if (failed) Text("Upload failed. Check your connection and use a JPEG, PNG or WebP up to 10 MB.")
    if (open) StickerPicker(sticker, { error = null; onPreview(null); onMedia(it, null); failed = false; open = false }, { open = false }, footprint = purpose == "footprint")
}


// Owner-only media must go through the authenticated API, never a bearer token on an arbitrary image URL.
@Composable
fun FootprintPhotoModel(url: String): Any? {
    val id = Uri.parse(url).path?.let { Regex("/api/v1/media/([0-9a-fA-F-]{36})").matchEntire(it)?.groupValues?.get(1) }
        ?: return url
    val loader: ContributionUpload = hiltViewModel()
    val session by loader.session.collectAsStateWithLifecycle()
    val account = (session as? SessionState.SignedIn)?.userId ?: return url
    val context = LocalContext.current
    var failed by remember(url, account) { mutableStateOf(false) }
    val request = remember(id, account, context) {
        ImageRequest.Builder(context).data(OwnerMediaRef(account, id)).diskCachePolicy(CachePolicy.DISABLED)
            .listener(onError = { _, _ -> failed = true }).build()
    }
    return if (failed) url else request
}

/** An owner-only photo: fetched only through the authenticated [MediaService] and cached in memory per account. */
data class OwnerMediaRef(val accountId: String, val id: String)

/** Memory-cache key per account, so a photo cached for one account is never shown to another. */
object OwnerMediaKeyer : Keyer<OwnerMediaRef> {
    override fun key(data: OwnerMediaRef, options: Options): String = "owner-media:${data.accountId}:${data.id}"
}

/** Loads [OwnerMediaRef] through Retrofit (bearer token on the ROVA API host only). Nothing is written to disk. */
class OwnerMediaFetcherFactory(private val service: () -> MediaService) : Fetcher.Factory<OwnerMediaRef> {
    override fun create(data: OwnerMediaRef, options: Options, imageLoader: ImageLoader): Fetcher = Fetcher {
        val response = service().getPhoto(data.id)
        val body = response.body() ?: run {
            response.errorBody()?.close()
            throw java.io.IOException("Owner media HTTP ${response.code()}")
        }
        val type = body.contentType()?.toString()
        val bytes = body.use { it.bytes() }
        SourceFetchResult(ImageSource(Buffer().apply { write(bytes) }, options.fileSystem), type, DataSource.NETWORK)
    }
}
