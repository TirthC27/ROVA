package com.rova.feature.profile

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.ProfileRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import javax.inject.Inject

enum class EditProfileError { OFFLINE, SESSION_EXPIRED, GENERIC }

data class EditProfileUiState(
    val loaded: Boolean = false,
    val original: String = "",
    val name: String = "",
    val maskedEmail: String? = null,
    val saving: Boolean = false,
    /** Server field error for `display_name` (422), shown under the field. */
    val fieldError: String? = null,
    val error: EditProfileError? = null,
    val saved: Boolean = false,
) {
    private val trimmed: String get() = name.trim()
    val isValid: Boolean get() = trimmed.length in 1..MAX_NAME_LENGTH
    val canSave: Boolean get() = loaded && !saving && isValid && trimmed != original.trim()

    companion object {
        /** `MeUpdate.display_name`: 1–60 characters. */
        const val MAX_NAME_LENGTH = 60
    }
}

/**
 * INV-PRF-02 Edit profile. Display name only: the contract has no profile photo (B-18), so no
 * photo control is offered. The draft survives process death through [SavedStateHandle].
 */
@HiltViewModel
class EditProfileViewModel @Inject constructor(
    private val profiles: ProfileRepository,
    private val savedState: SavedStateHandle,
) : ViewModel() {
    private val _state = MutableStateFlow(EditProfileUiState())
    val state: StateFlow<EditProfileUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            val profile = profiles.observeProfile().first()
                ?: (profiles.refreshProfile() as? DataResult.Success)?.data
            val original = profile?.displayName.orEmpty()
            val draft = savedState.get<String>(KEY_DRAFT) ?: original
            _state.update {
                it.copy(
                    loaded = profile != null,
                    original = original,
                    name = draft,
                    maskedEmail = maskEmail(profile?.email),
                    error = if (profile == null) EditProfileError.OFFLINE else null,
                )
            }
        }
    }

    fun onNameChange(value: String) {
        val limited = value.take(EditProfileUiState.MAX_NAME_LENGTH)
        savedState[KEY_DRAFT] = limited
        _state.update { it.copy(name = limited, fieldError = null, error = null) }
    }

    fun save() {
        val current = _state.value
        if (!current.canSave) return
        _state.update { it.copy(saving = true, fieldError = null, error = null) }
        viewModelScope.launch {
            when (val result = profiles.updateDisplayName(current.name.trim())) {
                is DataResult.Success -> {
                    savedState.remove<String>(KEY_DRAFT)
                    _state.update { it.copy(saving = false, saved = true, original = result.data.displayName.orEmpty()) }
                }
                is DataResult.Failure -> _state.update { state ->
                    when (val error = result.error) {
                        is RovaError.Validation -> state.copy(
                            saving = false,
                            fieldError = error.fieldErrors["display_name"] ?: error.message,
                            error = if (error.fieldErrors["display_name"] == null && error.message == null) EditProfileError.GENERIC else null,
                        )
                        RovaError.Offline -> state.copy(saving = false, error = EditProfileError.OFFLINE)
                        RovaError.SessionExpired -> state.copy(saving = false, error = EditProfileError.SESSION_EXPIRED)
                        else -> state.copy(saving = false, error = EditProfileError.GENERIC)
                    }
                }
            }
        }
    }

    fun onSavedHandled() {
        _state.update { it.copy(saved = false) }
    }

    internal companion object {
        const val KEY_DRAFT = "edit_profile_draft"
    }
}

/** First three characters of the local part, then "***@domain" (INV-PRF-02, inferred rule). */
internal fun maskEmail(email: String?): String? {
    if (email.isNullOrBlank()) return null
    val at = email.lastIndexOf('@')
    if (at <= 0 || at == email.length - 1) return null
    return email.substring(0, at).take(3) + "***" + email.substring(at)
}
