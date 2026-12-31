package com.rova.feature.creator

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.CreatorRepository
import com.rova.core.model.AudienceRange
import com.rova.core.model.CreatorApplicationDraft
import com.rova.core.model.CreatorApplicationStatus
import com.rova.core.model.CreatorDashboard
import com.rova.core.model.CreatorOverview
import com.rova.core.model.CreatorStatus
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID
import javax.inject.Inject

/** Server error codes the creator screens explain (contract 0.3.0). */
internal object CreatorErrors {
    const val TERMS_NOT_PUBLISHED = "creator_terms_not_published"
    const val APPLICATION_EXISTS = "application_exists"
    const val ALREADY_CREATOR = "already_creator"
    const val CAPACITY_REACHED = "creator_capacity_reached"
    const val TERMS_VERSION_MISMATCH = "terms_version_mismatch"
    const val NOT_A_CREATOR = "not_a_creator"
}

internal fun RovaError.code(): String? = when (this) {
    is RovaError.Validation -> code
    is RovaError.Server -> code
    is RovaError.Forbidden -> code
    else -> null
}

// ---- Programme page (INV-CR-01) ------------------------------------------------------------------

enum class ProgramAction { APPLY, PENDING, REJECTED, CREATOR, SUSPENDED }

data class CreatorProgramUiState(
    val overview: UiState<CreatorOverview> = UiState.Loading,
    val withdrawing: Boolean = false,
    val withdrawFailed: Boolean = false,
    /** One-shot: approved active creators go to the dashboard. */
    val openDashboard: Boolean = false,
) {
    private val data: CreatorOverview? get() = (overview as? UiState.Content)?.data ?: (overview as? UiState.Offline)?.cached
    val action: ProgramAction?
        get() {
            val o = data ?: return null
            val creator = o.creator
            if (creator != null) return if (creator.status == CreatorStatus.ACTIVE) ProgramAction.CREATOR else ProgramAction.SUSPENDED
            return when (o.applicationStatus) {
                CreatorApplicationStatus.PENDING -> ProgramAction.PENDING
                CreatorApplicationStatus.REJECTED -> ProgramAction.REJECTED
                CreatorApplicationStatus.APPROVED -> ProgramAction.CREATOR
                CreatorApplicationStatus.NONE, CreatorApplicationStatus.WITHDRAWN -> ProgramAction.APPLY
            }
        }

    /** B-17: applications are refused until the programme terms are published. */
    val termsPublished: Boolean get() = data?.programme?.termsVersion != null
    val isFull: Boolean get() = data?.programme?.isFull == true
    val canApply: Boolean
        get() = overview is UiState.Content && termsPublished && !isFull &&
            (action == ProgramAction.APPLY || action == ProgramAction.REJECTED)
}

@HiltViewModel
class CreatorProgramViewModel @Inject constructor(
    private val creators: CreatorRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(CreatorProgramUiState())
    val state: StateFlow<CreatorProgramUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            if (_state.value.overview !is UiState.Content) _state.update { it.copy(overview = UiState.Loading) }
            val ui: UiState<CreatorOverview> = when (val result = creators.overview()) {
                is DataResult.Success -> UiState.Content(result.data, result.freshness)
                is DataResult.Failure -> result.error.toUiState()
            }
            _state.update { it.copy(overview = ui) }
            if (_state.value.action == ProgramAction.CREATOR) _state.update { it.copy(openDashboard = true) }
        }
    }

    /** Reload when returning from the application sheet (skipped while loading). */
    fun onResumed() {
        if (_state.value.overview !is UiState.Loading) load()
    }

    fun onDashboardOpened() = _state.update { it.copy(openDashboard = false) }

    fun withdraw() {
        val application = ((_state.value.overview as? UiState.Content)?.data)?.application ?: return
        if (_state.value.withdrawing) return
        _state.update { it.copy(withdrawing = true, withdrawFailed = false) }
        viewModelScope.launch {
            val result = creators.withdraw(application.id)
            _state.update { it.copy(withdrawing = false, withdrawFailed = result is DataResult.Failure) }
            if (result is DataResult.Success) load()
        }
    }
}

// ---- Application form (INV-CR-02) ----------------------------------------------------------------

enum class ApplicationField { FULL_NAME, EMAIL, INSTAGRAM, X, SOCIAL_REQUIRED, AUDIENCE, TERMS }

data class CreatorApplicationForm(
    val fullName: String = "",
    val email: String = "",
    val instagram: String = "",
    val x: String = "",
    val audience: AudienceRange? = null,
    val termsAccepted: Boolean = false,
) {
    /** Contract `ApplicationCreate` rules. */
    fun errors(): Set<ApplicationField> = buildSet {
        if (fullName.trim().length !in 2..120) add(ApplicationField.FULL_NAME)
        if (!EMAIL.matches(email.trim())) add(ApplicationField.EMAIL)
        val ig = instagram.trim()
        val xh = x.trim()
        if (!isHandle(ig)) add(ApplicationField.INSTAGRAM)
        if (!X.matches(xh)) add(ApplicationField.X)
        if (ig.isEmpty() || xh.isEmpty()) add(ApplicationField.SOCIAL_REQUIRED)
        if (audience == null) add(ApplicationField.AUDIENCE)
        if (!termsAccepted) add(ApplicationField.TERMS)
    }

    companion object {
        private val EMAIL = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")
        private val X = Regex("""(?:@?[A-Za-z0-9_]{1,15}|https://(?:www[.])?(?:x|twitter)[.]com/[A-Za-z0-9_]{1,15}/?)""")
        private val IG = Regex("""(?:@?|https://(?:www[.])?instagram[.]com/)[A-Za-z0-9._]{1,30}""")
        fun isHandle(value: String): Boolean {
            val profile = if (value.startsWith("https://")) value.removeSuffix("/") else value
            val name = profile.substringAfterLast('/').removePrefix("@")
            return IG.matches(profile) && !name.startsWith('.') && !name.endsWith('.') && ".." !in name
        }
    }
}

enum class SubmitError { TERMS_NOT_PUBLISHED, ALREADY_APPLIED, ALREADY_CREATOR, PROGRAMME_FULL, TERMS_CHANGED, OFFLINE, FAILED }

data class CreatorApplicationUiState(
    val terms: UiState<CreatorOverview> = UiState.Loading,
    val form: CreatorApplicationForm = CreatorApplicationForm(),
    val showErrors: Boolean = false,
    val submitting: Boolean = false,
    val submitError: SubmitError? = null,
    /** Server field errors from `422 validation_failed` (field name → message). */
    val serverFieldErrors: Map<String, String> = emptyMap(),
    val submitted: Boolean = false,
) {
    val termsVersion: String? get() = (terms as? UiState.Content)?.data?.programme?.termsVersion
    val termsUrl: String? get() = (terms as? UiState.Content)?.data?.programme?.termsUrl
    val fieldErrors: Set<ApplicationField> get() = form.errors().filterTo(mutableSetOf()) {
        showErrors || when (it) {
            ApplicationField.INSTAGRAM -> form.instagram.isNotBlank()
            ApplicationField.X -> form.x.isNotBlank()
            ApplicationField.FULL_NAME -> form.fullName.isNotBlank()
            ApplicationField.EMAIL -> form.email.isNotBlank()
            else -> false
        }
    }
    val canSubmit: Boolean get() = form.errors().isEmpty() && serverFieldErrors.isEmpty() && termsVersion != null && !submitting && submitError != SubmitError.TERMS_NOT_PUBLISHED
}

@HiltViewModel
class CreatorApplicationViewModel @Inject constructor(
    private val creators: CreatorRepository,
    private val savedState: SavedStateHandle,
    session: com.rova.core.session.SessionRepository? = null,
) : ViewModel() {
    private val account = session?.state?.value as? com.rova.core.session.SessionState.SignedIn
    private val _state = MutableStateFlow(
        CreatorApplicationUiState(
            form = CreatorApplicationForm(
                fullName = savedState.get<String>(KEY_NAME) ?: account?.displayName.orEmpty(),
                email = savedState.get<String>(KEY_EMAIL) ?: account?.email.orEmpty(),
                instagram = savedState.get<String>(KEY_IG).orEmpty(),
                x = savedState.get<String>(KEY_X).orEmpty(),
                audience = AudienceRange.entries.firstOrNull { it.name == savedState.get<String>(KEY_AUDIENCE) },
            ),
        ),
    )
    val state: StateFlow<CreatorApplicationUiState> = _state.asStateFlow()

    init {
        loadTerms()
    }

    fun loadTerms() {
        viewModelScope.launch {
            val ui: UiState<CreatorOverview> = when (val result = creators.overview()) {
                is DataResult.Success -> UiState.Content(result.data, result.freshness)
                is DataResult.Failure -> result.error.toUiState()
            }
            _state.update { it.copy(terms = ui) }
        }
    }

    fun onFullName(v: String) = edit(KEY_NAME, v) { it.copy(fullName = v.take(120)) }
    fun onEmail(v: String) = edit(KEY_EMAIL, v) { it.copy(email = v.trim()) }
    fun onInstagram(v: String) = edit(KEY_IG, v) { it.copy(instagram = v.trim()) }
    fun onX(v: String) = edit(KEY_X, v) { it.copy(x = v.trim()) }
    fun onAudience(range: AudienceRange) = edit(KEY_AUDIENCE, range.name) { it.copy(audience = range) }
    fun onTermsAccepted(accepted: Boolean) = edit(null, null) { it.copy(termsAccepted = accepted) }

    private fun edit(key: String?, value: String?, transform: (CreatorApplicationForm) -> CreatorApplicationForm) {
        if (key != null) savedState[key] = value
        // A changed draft is a new request; only an unchanged retry reuses the idempotency key.
        savedState.remove<String>(KEY_IDEMPOTENCY)
        _state.update { it.copy(form = transform(it.form), submitError = it.submitError?.takeIf { e -> e == SubmitError.TERMS_NOT_PUBLISHED }, serverFieldErrors = emptyMap()) }
    }

    fun submit() {
        val current = _state.value
        val terms = current.termsVersion ?: return
        if (current.form.errors().isNotEmpty()) {
            _state.update { it.copy(showErrors = true) }
            return
        }
        if (!current.canSubmit) return
        val form = current.form
        val audience = form.audience ?: return
        val key = savedState.get<String>(KEY_IDEMPOTENCY) ?: UUID.randomUUID().toString().also { savedState[KEY_IDEMPOTENCY] = it }
        _state.update { it.copy(submitting = true, submitError = null) }
        viewModelScope.launch {
            val draft = CreatorApplicationDraft(
                fullName = form.fullName.trim(),
                contactEmail = form.email.trim(),
                instagramHandle = form.instagram.trim(),
                xHandle = form.x.trim(),
                audienceRange = audience,
                acceptedTermsVersion = terms,
            )
            when (val result = creators.apply(draft, key)) {
                is DataResult.Success -> {
                    listOf(KEY_IDEMPOTENCY, KEY_NAME, KEY_EMAIL, KEY_IG, KEY_X, KEY_AUDIENCE).forEach { savedState.remove<String>(it) }
                    _state.update { it.copy(submitting = false, submitted = true) }
                }
                is DataResult.Failure -> {
                    val error = result.error
                    val mapped = when {
                        error == RovaError.Offline -> SubmitError.OFFLINE
                        error.code() == CreatorErrors.TERMS_NOT_PUBLISHED -> SubmitError.TERMS_NOT_PUBLISHED
                        error.code() == CreatorErrors.APPLICATION_EXISTS -> SubmitError.ALREADY_APPLIED
                        error.code() == CreatorErrors.ALREADY_CREATOR -> SubmitError.ALREADY_CREATOR
                        error.code() == CreatorErrors.CAPACITY_REACHED -> SubmitError.PROGRAMME_FULL
                        error.code() == CreatorErrors.TERMS_VERSION_MISMATCH -> SubmitError.TERMS_CHANGED
                        else -> SubmitError.FAILED
                    }
                    if (mapped == SubmitError.TERMS_CHANGED) {
                        // Reload the terms and ask the user to accept the new version.
                        _state.update { it.copy(form = it.form.copy(termsAccepted = false)) }
                        loadTerms()
                    }
                    _state.update {
                        it.copy(
                            submitting = false,
                            submitError = mapped,
                            serverFieldErrors = (error as? RovaError.Validation)?.fieldErrors.orEmpty(),
                        )
                    }
                }
            }
        }
    }

    internal companion object {
        const val KEY_NAME = "creator_name"
        const val KEY_EMAIL = "creator_email"
        const val KEY_IG = "creator_instagram"
        const val KEY_AUDIENCE = "creator_audience"
        const val KEY_X = "creator_x"
        const val KEY_IDEMPOTENCY = "creator_idempotency_key"
    }
}

// ---- Dashboard (INV-CR-03) -----------------------------------------------------------------------

data class CreatorDashboardUiState(
    val dashboard: UiState<CreatorDashboard> = UiState.Loading,
    /** One-shot: `403 not_a_creator` goes back to the programme page. */
    val notACreator: Boolean = false,
) {
    private val data: CreatorDashboard? get() = (dashboard as? UiState.Content)?.data ?: (dashboard as? UiState.Offline)?.cached

    /** Referred users who joined (verified + pending), from the server counts. */
    val joined: Int? get() = data?.let { it.verifiedReferrals + it.pendingReferrals }

    /** Progress bar fraction: active paying subscribers / threshold, clamped to 0..1. Display only. */
    val progress: Float
        get() {
            val d = data ?: return 0f
            if (d.tripEligibilityThreshold <= 0) return 0f
            return (d.activePayingSubscribers.toFloat() / d.tripEligibilityThreshold).coerceIn(0f, 1f)
        }

    /** Server remaining count; falls back to threshold − active only when the server omits it. */
    val remaining: Int?
        get() = data?.let { it.remainingToThreshold ?: (it.tripEligibilityThreshold - it.activePayingSubscribers).coerceAtLeast(0) }
}

@HiltViewModel
class CreatorDashboardViewModel @Inject constructor(
    private val creators: CreatorRepository,
) : ViewModel() {
    private val _state = MutableStateFlow(CreatorDashboardUiState())
    val state: StateFlow<CreatorDashboardUiState> = _state.asStateFlow()

    init {
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(dashboard = UiState.Loading) }
            when (val result = creators.dashboard()) {
                is DataResult.Success -> _state.update { it.copy(dashboard = UiState.Content(result.data, result.freshness)) }
                is DataResult.Failure -> {
                    val notCreator = result.error is RovaError.Forbidden && result.error.code() == CreatorErrors.NOT_A_CREATOR
                    _state.update { it.copy(dashboard = result.error.toUiState(), notACreator = notCreator) }
                }
            }
        }
    }

    fun onNotACreatorHandled() = _state.update { it.copy(notACreator = false) }
}
