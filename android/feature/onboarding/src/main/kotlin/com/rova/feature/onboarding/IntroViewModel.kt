package com.rova.feature.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.data.repository.UserPreferencesRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch
import javax.inject.Inject

/** Intro onboarding (INV-ONB-01 to 03). Next on page 3 and Skip both complete the intro. */
@HiltViewModel
class IntroViewModel @Inject constructor(
    private val preferences: UserPreferencesRepository,
) : ViewModel() {

    private val _completed = MutableStateFlow(false)

    /** True once the intro is persisted as completed; the screen then opens sign-in. */
    val completed: StateFlow<Boolean> = _completed.asStateFlow()

    fun complete() {
        if (_completed.value) return
        viewModelScope.launch {
            preferences.markIntroCompleted()
            _completed.value = true
        }
    }

    companion object {
        const val PAGE_COUNT = 3
    }
}
