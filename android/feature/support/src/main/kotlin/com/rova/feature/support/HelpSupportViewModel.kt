package com.rova.feature.support

import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.config.AppConfig
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.common.ui.UiState
import com.rova.core.data.repository.SupportRepository
import com.rova.core.model.SupportCategory
import com.rova.core.model.SupportContact
import com.rova.core.model.SupportRequest
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import com.rova.core.ui.toUiState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.UUID
import javax.inject.Inject

enum class SupportFormError { SUBJECT, MESSAGE, EMAIL }

enum class SubmitResult { SENT, OFFLINE, RATE_LIMITED, FAILED }

data class SupportForm(
    val category: SupportCategory = SupportCategory.OTHER,
    val subject: String = "",
    val message: String = "",
    val contactEmail: String = "",
) {
    /** Contract `SupportCreate`: subject 3–120, message 10–4000, contact_email required when signed out. */
    fun errors(signedIn: Boolean): Set<SupportFormError> = buildSet {
        if (subject.trim().length !in SUBJECT_RANGE) add(SupportFormError.SUBJECT)
        if (message.trim().length !in MESSAGE_RANGE) add(SupportFormError.MESSAGE)
        if (!signedIn && !EMAIL.matches(contactEmail.trim())) add(SupportFormError.EMAIL)
    }

    companion object {
        val SUBJECT_RANGE = 3..120
        val MESSAGE_RANGE = 10..4000
        private val EMAIL = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")
    }
}

data class HelpSupportUiState(
    /** `GET /support/contact`: null addresses are "not configured" (B-06). */
    val contact: UiState<SupportContact> = UiState.Loading,
    val query: String = "",
    val versionName: String = "",
    val signedIn: Boolean = false,
    val form: SupportForm = SupportForm(),
    val showErrors: Boolean = false,
    val submitting: Boolean = false,
    val result: SubmitResult? = null,
    val ticketId: String? = null,
) {
    val topics: List<String>
        get() {
            val all = (contact as? UiState.Content)?.data?.helpTopics.orEmpty()
            val q = query.trim()
            return if (q.isEmpty()) all else all.filter { it.contains(q, ignoreCase = true) }
        }
    val formErrors: Set<SupportFormError> get() = if (showErrors) form.errors(signedIn) else emptySet()
}

/**
 * INV-PRF-07 Help and Support. Topics and owner-configured addresses come from
 * `GET /support/contact`; nothing is hard-coded. Travel agencies contact ROVA by email only.
 * The request form posts `POST /support` with a stable idempotency key per draft.
 */
@HiltViewModel
class HelpSupportViewModel @Inject constructor(
    private val support: SupportRepository,
    session: SessionRepository,
    appConfig: AppConfig,
    private val savedState: SavedStateHandle,
) : ViewModel() {
    private val _state = MutableStateFlow(
        HelpSupportUiState(
            versionName = appConfig.versionName,
            query = savedState.get<String>(KEY_QUERY).orEmpty(),
            form = SupportForm(
                subject = savedState.get<String>(KEY_SUBJECT).orEmpty(),
                message = savedState.get<String>(KEY_MESSAGE).orEmpty(),
                contactEmail = savedState.get<String>(KEY_EMAIL).orEmpty(),
            ),
        ),
    )
    val state: StateFlow<HelpSupportUiState> = _state.asStateFlow()

    init {
        viewModelScope.launch {
            session.state.collect { s -> _state.update { it.copy(signedIn = s is SessionState.SignedIn) } }
        }
        load()
    }

    fun load() {
        viewModelScope.launch {
            _state.update { it.copy(contact = UiState.Loading) }
            val ui = when (val result = support.contact()) {
                is DataResult.Success -> UiState.Content(result.data)
                is DataResult.Failure -> result.error.toUiState()
            }
            _state.update { it.copy(contact = ui) }
        }
    }

    fun onQueryChange(query: String) {
        savedState[KEY_QUERY] = query
        _state.update { it.copy(query = query) }
    }

    fun onCategoryChange(category: SupportCategory) = updateForm { it.copy(category = category) }

    fun onSubjectChange(value: String) {
        savedState[KEY_SUBJECT] = value
        updateForm { it.copy(subject = value.take(SupportForm.SUBJECT_RANGE.last)) }
    }

    fun onMessageChange(value: String) {
        savedState[KEY_MESSAGE] = value
        updateForm { it.copy(message = value.take(SupportForm.MESSAGE_RANGE.last)) }
    }

    fun onEmailChange(value: String) {
        savedState[KEY_EMAIL] = value
        updateForm { it.copy(contactEmail = value.trim()) }
    }

    private fun updateForm(transform: (SupportForm) -> SupportForm) {
        // A changed draft is a new request; only an unchanged retry reuses the idempotency key.
        savedState.remove<String>(KEY_IDEMPOTENCY)
        _state.update { it.copy(form = transform(it.form), result = null) }
    }

    fun submit() {
        val current = _state.value
        if (current.submitting) return
        if (current.form.errors(current.signedIn).isNotEmpty()) {
            _state.update { it.copy(showErrors = true) }
            return
        }
        val key = savedState.get<String>(KEY_IDEMPOTENCY) ?: UUID.randomUUID().toString().also { savedState[KEY_IDEMPOTENCY] = it }
        _state.update { it.copy(submitting = true, result = null) }
        viewModelScope.launch {
            val form = current.form
            val request = SupportRequest(
                subject = form.subject.trim(),
                message = form.message.trim(),
                contactEmail = form.contactEmail.trim().ifEmpty { null },
                category = form.category,
                appVersion = current.versionName.ifEmpty { null },
            )
            when (val result = support.submit(request, idempotencyKey = key)) {
                is DataResult.Success -> {
                    listOf(KEY_IDEMPOTENCY, KEY_SUBJECT, KEY_MESSAGE).forEach { savedState.remove<String>(it) }
                    _state.update {
                        it.copy(
                            submitting = false,
                            result = SubmitResult.SENT,
                            ticketId = result.data.id,
                            form = SupportForm(contactEmail = it.form.contactEmail),
                            showErrors = false,
                        )
                    }
                }
                is DataResult.Failure -> _state.update {
                    it.copy(
                        submitting = false,
                        result = when (result.error) {
                            RovaError.Offline -> SubmitResult.OFFLINE
                            is RovaError.RateLimited -> SubmitResult.RATE_LIMITED
                            else -> SubmitResult.FAILED
                        },
                    )
                }
            }
        }
    }

    internal companion object {
        const val KEY_QUERY = "support_query"
        const val KEY_SUBJECT = "support_subject"
        const val KEY_MESSAGE = "support_message"
        const val KEY_EMAIL = "support_email"
        const val KEY_IDEMPOTENCY = "support_idempotency_key"
    }
}
