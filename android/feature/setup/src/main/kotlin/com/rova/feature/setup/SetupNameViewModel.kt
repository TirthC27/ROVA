package com.rova.feature.setup

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.result.getOrNull
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupThemeRoute
import com.rova.core.navigation.SignInRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject

/** Client-side name rule from the contract: `display_name` 1–60 characters after trimming. */
internal object DisplayNameRules {
    const val MAX_LENGTH = 60

    fun validate(raw: String): NameProblem? {
        val name = raw.trim()
        return when {
            name.isEmpty() -> NameProblem.Empty
            name.codePointCount(0, name.length) > MAX_LENGTH -> NameProblem.TooLong
            name.any { it.isISOControl() } -> NameProblem.Invalid(null)
            else -> null
        }
    }
}

sealed interface NameProblem {
    /** Continue is disabled; no message is shown (spec: "No copy needed"). */
    data object Empty : NameProblem
    data object TooLong : NameProblem

    /** Rejected by the server (`422 validation_failed` on `display_name`); [serverMessage] when sent. */
    data class Invalid(val serverMessage: String?) : NameProblem
}

/** Save failures that are not about the name itself. */
enum class NameSaveError { OFFLINE, FAILED }

data class SetupNameUiState(
    val name: String = "",
    val problem: NameProblem? = NameProblem.Empty,
    val saving: Boolean = false,
    val saveError: NameSaveError? = null,
    /** One-shot navigation; [replaceAll] is true for the session-expired return to sign-in. */
    val destination: RovaRoute? = null,
    val replaceAll: Boolean = false,
) {
    val canSave: Boolean get() = !saving && (problem == null || problem is NameProblem.Invalid)
}

/** INV-SET-01: pre-fills from the profile, validates, saves the name and marks the step done. */
@HiltViewModel
class SetupNameViewModel @Inject constructor(
    private val profiles: ProfileRepository,
    private val preferences: UserPreferencesRepository,
    private val savedState: SavedStateHandle,
) : ViewModel() {

    private val _state = MutableStateFlow(initialState())
    val state: StateFlow<SetupNameUiState> = _state.asStateFlow()

    init {
        if (savedState.get<String>(KEY_NAME) == null) prefill()
    }

    private fun initialState(): SetupNameUiState {
        val restored = savedState.get<String>(KEY_NAME) ?: return SetupNameUiState()
        return SetupNameUiState(name = restored, problem = DisplayNameRules.validate(restored))
    }

    private fun prefill() {
        viewModelScope.launch {
            val profile = withTimeoutOrNull(PROFILE_TIMEOUT_MILLIS) { profiles.observeProfile().first() }
                ?: profiles.refreshProfile().getOrNull()
            val known = profile?.displayName?.takeIf { it.isNotBlank() } ?: return@launch
            // Never overwrite what the user typed while the profile loaded.
            if (savedState.get<String>(KEY_NAME) == null) onNameChange(known)
        }
    }

    fun onNameChange(value: String) {
        savedState[KEY_NAME] = value
        _state.update { it.copy(name = value, problem = DisplayNameRules.validate(value), saveError = null) }
    }

    fun save() {
        val current = _state.value
        if (current.saving) return
        val problem = DisplayNameRules.validate(current.name)
        if (problem != null) {
            _state.update { it.copy(problem = problem) }
            return
        }
        _state.update { it.copy(saving = true, saveError = null) }
        viewModelScope.launch {
            when (val result = profiles.updateDisplayName(current.name.trim())) {
                is DataResult.Success -> {
                    preferences.markNameConfirmed()
                    _state.update { it.copy(saving = false, destination = SetupThemeRoute, replaceAll = false) }
                }
                is DataResult.Failure -> onFailure(result.error)
            }
        }
    }

    private fun onFailure(error: RovaError) {
        _state.update {
            when (error) {
                is RovaError.Validation -> it.copy(
                    saving = false,
                    problem = NameProblem.Invalid(error.fieldErrors[FIELD] ?: error.message),
                )
                RovaError.Offline -> it.copy(saving = false, saveError = NameSaveError.OFFLINE)
                RovaError.SessionExpired -> it.copy(saving = false, destination = SignInRoute, replaceAll = true)
                else -> it.copy(saving = false, saveError = NameSaveError.FAILED)
            }
        }
    }

    fun onNavigated() {
        _state.update { it.copy(destination = null, replaceAll = false) }
    }

    private companion object {
        const val KEY_NAME = "setup_name"
        const val FIELD = "display_name"
        const val PROFILE_TIMEOUT_MILLIS = 2_000L
    }
}
