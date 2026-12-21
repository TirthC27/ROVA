package com.rova.feature.footprints

import android.content.Context
import android.graphics.Bitmap
import android.graphics.BitmapFactory
import android.net.Uri
import android.util.Base64
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.network.dto.RewardCatalogueDto
import com.rova.core.network.dto.RewardDto
import com.rova.core.network.dto.RewardCodeDto
import com.rova.core.network.dto.RewardOrderDto
import com.rova.core.network.service.CreatorService
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import dagger.hilt.android.qualifiers.ApplicationContext
import java.io.ByteArrayOutputStream
import java.util.UUID
import javax.inject.Inject
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal fun RewardDto.action(balance: Int, busy: Boolean) = when {
    busy -> "Processing"
    !available -> "Unavailable"
    balance >= price -> "Redeem"
    else -> "View reward"
}

@HiltViewModel
internal class RewardViewModel @Inject constructor(
    private val api: CreatorService,
    private val session: SessionRepository,
    private val plusGate: com.rova.core.entitlements.PlusGate,
    @ApplicationContext private val context: Context,
) : ViewModel() {
    var data by mutableStateOf<RewardCatalogueDto?>(null)
        private set
    var busy by mutableStateOf(false)
        private set
    var error by mutableStateOf<String?>(null)
        private set
    var auth by mutableStateOf(false)
        private set
    var completed by mutableStateOf<String?>(null)
    private var pending: Pair<String, RewardOrderDto>? = null

    private var owner: String? = null
    private var operation: kotlinx.coroutines.Job? = null

    init {
        viewModelScope.launch {
            session.state.collect { account ->
                if (account is SessionState.Restoring) return@collect
                val uid = (account as? SessionState.SignedIn)?.userId
                if (owner != uid || uid == null) {
                    operation?.cancel()
                    owner = uid
                    pending = null
                    busy = false
                    data = null
                    completed = null
                    auth = uid == null
                    error = if (auth) "Sign in to see your rewards." else null
                    if (uid != null) load()
                }
            }
        }
    }

    fun load() = submit(null)

    fun retry() = submit(null, retry = true)

    fun submit(item: RewardDto?, address: String? = null, pages: List<List<Uri>>? = null, retry: Boolean = false) {
        if (busy || owner == null) return
        if (item != null && pending != null) {
            error = "Retry the interrupted order before making another request."
            return
        }
        val requester = owner
        busy = true
        error = null
        operation = viewModelScope.launch {
            try {
                if (item != null) {
                    val photos = pages?.let { withContext(Dispatchers.IO) {
                        var size = 0
                        it.map { page -> page.map { uri ->
                            jpeg(uri).also { photo ->
                                size += photo.length
                                require(size <= 16_000_000)
                            }
                        } }
                    } }
                    pending = UUID.randomUUID().toString() to RewardOrderDto(RewardCodeDto.entries.first { it.wire == item.code }, item.price, item.conditions, address, photos)
                }
                val request = pending.takeIf { item != null || retry }
                val response = if (request == null) api.getRewardCatalogue() else api.redeemReward(request.first, request.second)
                if (owner != requester) return@launch
                auth = response.code() == 401
                if (response.isSuccessful) {
                    data = requireNotNull(response.body())
                    if (request != null) {
                        pending = null
                        if (request.second.code == RewardCodeDto.PLUS) viewModelScope.launch { plusGate.refresh() }
                        completed = if (request.second.code == RewardCodeDto.PLUS) "One month of Plus granted." else "Request submitted for confirmation."
                    }
                } else {
                    if (response.code() in 400..499) pending = null
                    error = when (response.code()) {
                        401 -> "Sign in to see your rewards."
                        409 -> "Your points or reward have changed. Refresh before confirming."
                        422, 413 -> "Check your delivery details and photo sizes."
                        else -> "Unable to verify rewards. Try again."
                    }
                }
            } catch (e: CancellationException) {
                throw e
            } catch (_: IllegalArgumentException) {
                error = "Check your photos. The book upload must fit within 16 MB."
            } catch (_: Exception) {
                error = if (pending == null) "Rewards unavailable. Check your connection." else
                    "Confirmation interrupted. Retry to check this same request."
            } finally {
                if (owner == requester) busy = false
            }
        }
    }

    private fun jpeg(uri: Uri): String {
        val opts = BitmapFactory.Options().apply { inJustDecodeBounds = true }
        context.contentResolver.openInputStream(uri)?.use { BitmapFactory.decodeStream(it, null, opts) }
        opts.inJustDecodeBounds = false
        while (maxOf(opts.outWidth, opts.outHeight) / opts.inSampleSize.coerceAtLeast(1) > 1800) {
            opts.inSampleSize = opts.inSampleSize.coerceAtLeast(1) * 2
        }
        val bitmap = requireNotNull(context.contentResolver.openInputStream(uri)?.use {
            BitmapFactory.decodeStream(it, null, opts)
        })
        return try {
            val bytes = ByteArrayOutputStream()
            require(bitmap.compress(Bitmap.CompressFormat.JPEG, 87, bytes))
            Base64.encodeToString(bytes.toByteArray(), Base64.NO_WRAP)
        } finally { bitmap.recycle() }
    }
}
