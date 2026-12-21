package com.rova.feature.localawareness

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.rova.core.common.demo.DemoControls
import com.rova.core.common.result.DataResult
import com.rova.core.common.result.RovaError
import com.rova.core.data.repository.LocalAwarenessRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.location.LocationFix
import com.rova.core.location.LocationProvider
import com.rova.core.model.ConsentPurpose
import com.rova.core.model.EntityId
import com.rova.core.model.LocalAwarenessCategoryCode
import com.rova.core.model.LocalAwarenessTip
import com.rova.core.model.LocalAwarenessTipDraft
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.util.Optional
import java.util.UUID
import javax.inject.Inject

/** What blocks posting before the form can be sent. */
enum class PostGate { SIGN_IN, CONSENT }

enum class LocationProblem { PERMISSION, SERVICES_OFF, UNAVAILABLE, LOW_ACCURACY }

enum class TipField { CATEGORY, TITLE, BODY, LOCATION_LABEL }

data class PostTipUiState(
    val category: LocalAwarenessCategoryCode? = null,
    val title: String = "",
    val body: String = "",
    val stickerId: String? = null,
    val photoUploadId: String? = null,
    val locationLabel: String = "",
    val signedIn: Boolean = false,
    /** Null until the profile is known. */
    val consentGranted: Boolean? = null,
    val consentSaving: Boolean = false,
    val submitting: Boolean = false,
    val invalidFields: Set<TipField> = emptySet(),
    val locationProblem: LocationProblem? = null,
    /** Contract error shown inline (for example `location_not_verified`). */
    val error: TipNotice? = null,
    val simulatedLocation: Boolean = false,
    /** Event: the server accepted the tip. */
    val posted: LocalAwarenessTip? = null,
) {
    val gate: PostGate?
        get() = when {
            !signedIn -> PostGate.SIGN_IN
            consentGranted != true -> PostGate.CONSENT
            else -> null
        }
}

/**
 * `POST /local-awareness`. Needs a session, the `community_sharing` consent (asked here and saved
 * with `PUT /me/consents/community_sharing`) and a current fix within 5 km of the subject; the fix
 * is the subject location as well, because the tip is about where the user is now. Contract
 * errors are shown as sent (for example `location_not_verified`). One idempotency key per draft.
 */
@HiltViewModel
class PostTipViewModel @Inject constructor(
    private val repository: LocalAwarenessRepository,
    private val profiles: ProfileRepository,
    private val location: LocationProvider,
    private val session: SessionRepository,
    private val demoControls: Optional<DemoControls>,
) : ViewModel() {
    private val _state = MutableStateFlow(PostTipUiState())
    val state: StateFlow<PostTipUiState> = _state.asStateFlow()
    private var idempotencyKey: String? = null

    init {
        viewModelScope.launch {
            session.state.collect { s ->
                val signedIn = s is SessionState.SignedIn
                _state.update { it.copy(signedIn = signedIn) }
                if (signedIn) profiles.refreshProfile()
            }
        }
        viewModelScope.launch {
            profiles.observeProfile().collect { profile ->
                _state.update { it.copy(consentGranted = profile?.consent(ConsentPurpose.COMMUNITY_SHARING)?.granted ?: false) }
            }
        }
    }

    fun onCategory(code: LocalAwarenessCategoryCode) = edit { it.copy(category = code, invalidFields = it.invalidFields - TipField.CATEGORY) }

    fun onTitle(value: String) = edit { it.copy(title = value.take(TITLE_MAX), invalidFields = it.invalidFields - TipField.TITLE) }

    fun onMedia(sticker: String?, photo: String?) = edit {
        it.copy(stickerId = sticker, photoUploadId = photo)
    }

    fun onBody(value: String) = edit { it.copy(body = value.take(BODY_MAX), invalidFields = it.invalidFields - TipField.BODY) }

    fun onLocationLabel(value: String) =
        edit { it.copy(locationLabel = value.take(LABEL_MAX), invalidFields = it.invalidFields - TipField.LOCATION_LABEL) }

    private fun edit(transform: (PostTipUiState) -> PostTipUiState) {
        idempotencyKey = null
        _state.update { transform(it).copy(error = null, locationProblem = null) }
    }

    /** The user agreed to the community-sharing prompt. */
    fun grantConsent() {
        if (_state.value.consentSaving) return
        _state.update { it.copy(consentSaving = true, error = null) }
        viewModelScope.launch {
            val result = profiles.setConsent(ConsentPurpose.COMMUNITY_SHARING, granted = true, policyVersion = PENDING_POLICY_VERSION)
            _state.update { current ->
                when (result) {
                    is DataResult.Success -> current.copy(
                        consentSaving = false,
                        consentGranted = result.data.consent(ConsentPurpose.COMMUNITY_SHARING)?.granted ?: true,
                    )
                    is DataResult.Failure -> current.copy(
                        consentSaving = false,
                        signedIn = current.signedIn && result.error != RovaError.SessionExpired,
                        error = if (result.error == RovaError.Offline) TipNotice(TipNoticeKind.OFFLINE) else TipNotice(TipNoticeKind.CONSENT_FAILED, result.error.serverMessage()),
                    )
                }
            }
        }
    }

    fun submit(placeId: EntityId?) {
        val s = _state.value
        if (s.submitting || s.gate != null) return
        val invalid = buildSet {
            if (s.category == null || s.category == LocalAwarenessCategoryCode.UNKNOWN) add(TipField.CATEGORY)
            if (s.title.trim().length !in TITLE_MIN..TITLE_MAX) add(TipField.TITLE)
            if (s.body.trim().length !in BODY_MIN..BODY_MAX) add(TipField.BODY)
            if (s.locationLabel.trim().length !in LABEL_MIN..LABEL_MAX) add(TipField.LOCATION_LABEL)
        }
        if (invalid.isNotEmpty()) {
            _state.update { it.copy(invalidFields = invalid) }
            return
        }
        _state.update { it.copy(submitting = true, error = null, locationProblem = null) }
        viewModelScope.launch {
            val fix = location.currentLocation()
            val problem = when (fix) {
                LocationFix.PermissionMissing -> LocationProblem.PERMISSION
                LocationFix.ServicesDisabled -> LocationProblem.SERVICES_OFF
                LocationFix.Unavailable -> LocationProblem.UNAVAILABLE
                is LocationFix.Available -> {
                    val accuracy = fix.accuracyMeters
                    if (accuracy == null || accuracy <= 0f || accuracy > MAX_ACCURACY_M) LocationProblem.LOW_ACCURACY else null
                }
            }
            if (problem != null || fix !is LocationFix.Available) {
                _state.update { it.copy(submitting = false, locationProblem = problem ?: LocationProblem.UNAVAILABLE) }
                return@launch
            }
            val simulated = demoControls.map { it.simulatedLocationEnabled.value }.orElse(false)
            val draft = LocalAwarenessTipDraft(
                category = s.category!!,
                title = s.title.trim(),
                stickerId = s.stickerId,
                photoUploadId = s.photoUploadId,
                body = s.body.trim(),
                locationLabel = s.locationLabel.trim(),
                subjectLocation = fix.coordinates,
                currentLocation = fix.coordinates,
                currentAccuracyMeters = fix.accuracyMeters!!.toDouble(),
                placeId = placeId,
            )
            val key = idempotencyKey ?: UUID.randomUUID().toString().also { idempotencyKey = it }
            when (val result = repository.post(draft, key)) {
                is DataResult.Success -> {
                    idempotencyKey = null
                    _state.value = PostTipUiState(
                        signedIn = true,
                        consentGranted = true,
                        simulatedLocation = simulated,
                        posted = result.data,
                    )
                }
                is DataResult.Failure -> _state.update { current ->
                    val error = result.error
                    when {
                        error == RovaError.SessionExpired -> current.copy(submitting = false, signedIn = false)
                        error.code() == ErrorCodes.CONSENT_REQUIRED -> current.copy(submitting = false, consentGranted = false)
                        else -> current.copy(submitting = false, simulatedLocation = simulated, error = error.toPostNotice())
                    }
                }
            }
        }
    }

    fun onPostedHandled() = _state.update { it.copy(posted = null) }

    private fun RovaError.toPostNotice(): TipNotice = when {
        this == RovaError.Offline -> TipNotice(TipNoticeKind.OFFLINE)
        this is RovaError.RateLimited -> TipNotice(TipNoticeKind.RATE_LIMITED)
        code() == ErrorCodes.LOCATION_NOT_VERIFIED -> TipNotice(TipNoticeKind.LOCATION_NOT_VERIFIED, serverMessage())
        else -> TipNotice(TipNoticeKind.POST_FAILED, serverMessage())
    }

    internal companion object {
        /** Same interim policy version as Privacy and Setup until B-13 publishes the text version. */
        const val PENDING_POLICY_VERSION = "pending-b13"
        const val TITLE_MIN = 3
        const val TITLE_MAX = 60
        const val BODY_MIN = 3
        const val BODY_MAX = 80
        const val LABEL_MIN = 2
        const val LABEL_MAX = 80
        const val MAX_ACCURACY_M = 500f
    }
}
