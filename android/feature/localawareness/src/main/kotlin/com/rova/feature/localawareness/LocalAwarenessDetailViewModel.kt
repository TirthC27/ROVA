package com.rova.feature.localawareness

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.TipFlagReason
import com.rova.core.model.VoteValue
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

data class TipDetailUiState(
    val tip: UiState<LocalAwarenessTip> = UiState.Loading,
    val signedIn: Boolean = false,
    val voting: Boolean = false,
    val flagging: Boolean = false,
    val flagged: Boolean = false,
    val deleting: Boolean = false,
    val notice: TipNotice? = null,
    val signInRequested: Boolean = false,
    /** Event: the tip was deleted or removed by moderation; the dialog closes. */
    val closeRequested: Boolean = false,
)

/**
 * INV-LA-03 polaroid. The contract has no single-tip read (CC-21), so the tip comes from the
 * repository's loaded feed pages; a cold deep link shows the not-found error, never a made-up card.
 */
@HiltViewModel
class LocalAwarenessDetailViewModel @Inject constructor(
    private val repository: LocalAwarenessRepository,
    private val session: SessionRepository,
    savedStateHandle: SavedStateHandle,
) : ViewModel() {
    private val reportId: String = savedStateHandle.get<String>("reportId").orEmpty()
    private val _state = MutableStateFlow(TipDetailUiState())
    val state: StateFlow<TipDetailUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } }
        }
        load()
    }

    fun load() {
        viewModelScope.launch {
            val result = repository.tip(reportId)
            _state.update {
                it.copy(
                    tip = when (result) {
                        is DataResult.Success -> UiState.Content(result.data)
                        is DataResult.Failure -> result.error.toUiState()
                    },
                )
            }
        }
    }

    private val tip: LocalAwarenessTip? get() = (_state.value.tip as? UiState.Content)?.data

    fun vote(value: VoteValue) {
        val current = tip ?: return
        if (!requireSignIn()) return
        if (current.isMine) {
            _state.update { it.copy(notice = TipNotice(TipNoticeKind.OWN_TIP)) }
            return
        }
        if (_state.value.voting) return
        val previous = current.votes
        setTip(current.copy(votes = previous.toggled(value)))
        _state.update { it.copy(voting = true) }
        viewModelScope.launch {
            val result = if (previous.myVote == value) repository.removeVote(current.id) else repository.vote(current.id, value)
            _state.update { it.copy(voting = false) }
            when (result) {
                is DataResult.Success -> tip?.let { setTip(it.copy(votes = result.data)) }
                is DataResult.Failure -> handleFailure(result.error, TipNoticeKind.VOTE_FAILED) {
                    tip?.let { setTip(it.copy(votes = previous)) }
                }
            }
        }
    }

    fun flag(reason: TipFlagReason) {
        val current = tip ?: return
        if (!requireSignIn() || _state.value.flagging) return
        _state.update { it.copy(flagging = true) }
        viewModelScope.launch {
            val result = repository.flag(current.id, reason)
            _state.update { it.copy(flagging = false) }
            when (result) {
                is DataResult.Success -> _state.update { it.copy(flagged = true, notice = TipNotice(TipNoticeKind.FLAGGED)) }
                is DataResult.Failure -> handleFailure(result.error, TipNoticeKind.FLAG_FAILED) {}
            }
        }
    }

    /** Own tips only (`is_mine`); the server refuses others. */
    fun delete() {
        val current = tip ?: return
        if (!current.isMine || !requireSignIn() || _state.value.deleting) return
        _state.update { it.copy(deleting = true) }
        viewModelScope.launch {
            val result = repository.delete(current.id)
            _state.update { it.copy(deleting = false) }
            when (result) {
                is DataResult.Success -> _state.update { it.copy(notice = TipNotice(TipNoticeKind.DELETED), closeRequested = true) }
                is DataResult.Failure -> handleFailure(result.error, TipNoticeKind.DELETE_FAILED) {}
            }
        }
    }

    fun onNoticeShown() = _state.update { it.copy(notice = null) }

    fun onSignInHandled() = _state.update { it.copy(signInRequested = false) }

    private fun requireSignIn(): Boolean {
        if (_state.value.signedIn) return true
        _state.update { it.copy(signInRequested = true) }
        return false
    }

    private inline fun handleFailure(error: RovaError, fallback: TipNoticeKind, revert: () -> Unit) {
        revert()
        when (error) {
            RovaError.SessionExpired -> _state.update { it.copy(signInRequested = true) }
            RovaError.NotFound -> _state.update { it.copy(notice = TipNotice(TipNoticeKind.REMOVED), closeRequested = true) }
            else -> _state.update { it.copy(notice = error.toActionNotice(fallback)) }
        }
    }

    private fun setTip(value: LocalAwarenessTip) = _state.update { it.copy(tip = UiState.Content(value)) }
}
