package com.rova.feature.onboarding

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.data.repository.UserPreferencesRepository
import com.rova.core.navigation.ExploreRoute
import com.rova.core.navigation.RovaRoute
import com.rova.core.navigation.SetupNameRoute
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.launch
import kotlinx.coroutines.withTimeoutOrNull
import javax.inject.Inject

/**
 * Intro onboarding (INV-ONB-01 to 03). Shown after sign-in, so the user is signed in here.
 * Next on page 3 and Skip both complete the intro, then setup runs unless it is already done.
 */
@HiltViewModel
class IntroViewModel @Inject constructor(
    private val preferences: UserPreferencesRepository,
    private val profiles: ProfileRepository,
) : ViewModel() {

    private val _destination = MutableStateFlow<RovaRoute?>(null)

    /** Set once the intro is persisted as completed: setup, or Explore when setup is already done. */
    val destination: StateFlow<RovaRoute?> = _destination.asStateFlow()

    private var completing = false

    fun complete() {
        if (completing) return
        completing = true
        viewModelScope.launch {
            preferences.markIntroCompleted()
            val onboarding = preferences.onboarding.first()
            val profile = withTimeoutOrNull(PROFILE_TIMEOUT_MILLIS) { profiles.observeProfile().first() }
            val setupDone = profile?.setupRequired != true &&
                (onboarding.setupCompleted || profile?.onboardingCompletedAt != null)
            _destination.value = if (setupDone) ExploreRoute else SetupNameRoute
        }
    }

    companion object {
        const val PAGE_COUNT = 3
        private const val PROFILE_TIMEOUT_MILLIS = 2_000L
    }
}
