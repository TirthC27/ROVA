package com.rova.feature.setup

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.model.VisualTheme
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupPermissionsRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject

data class SetupThemeUiState(
    /** Null until the stored preference has loaded. */
    val selected: VisualTheme? = null,
    val continuing: Boolean = false,
    val destination: RovaRoute? = null,
)

/**
 * INV-SET-02. The theme is a look only: not a gender question and never an input to
 * recommendations. Selecting applies it immediately (DataStore, re-tints the shell);
 * Continue syncs `PATCH /me/preferences` best effort, then marks the step done.
 */
@HiltViewModel
class SetupThemeViewModel @Inject constructor(
    private val preferences: UserPreferencesRepository,
    private val profiles: ProfileRepository,
) : ViewModel() {

    private val _state = MutableStateFlow(SetupThemeUiState())
    val state: StateFlow<SetupThemeUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            preferences.preferences.collect { prefs -> _state.update { it.copy(selected = prefs.visualTheme) } }
        }
    }

    fun select(theme: VisualTheme) {
        if (_state.value.continuing) return
        _state.update { it.copy(selected = theme) }
        viewModelScope.launch { preferences.setVisualTheme(theme) }
    }

    fun onContinue() {
        if (_state.value.continuing || _state.value.selected == null) return
        _state.update { it.copy(continuing = true) }
        viewModelScope.launch {
            val chosen = _state.value.selected ?: return@launch
            // Sync the visible choice even if the DataStore write from select() is still in flight.
            val current = preferences.preferences.first().copy(visualTheme = chosen)
            // Best effort: offline or a failed sync never blocks setup; the local choice stays applied.
            withTimeoutOrNull(SYNC_TIMEOUT_MILLIS) { profiles.syncPreferences(current) }
            preferences.markThemeChosen()
            _state.update { it.copy(continuing = false, destination = SetupPermissionsRoute) }
        }
    }

    fun onNavigated() {
        _state.update { it.copy(destination = null) }
    }

    internal companion object {
        const val SYNC_TIMEOUT_MILLIS = 5_000L
    }
}
