package com.rova.core.ui

import com.rova.core.designsystem.displayCopy
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.ui.Alignment
import androidx.compose.ui.unit.dp
import com.rova.core.brand.RovaBrandMark
import com.rova.core.brand.RovaWordmark
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

/** What the shared main-tab header shows. */
data class MainTabHeaderState(
    val signedIn: Boolean = false,
    val displayName: String? = null,
)

@HiltViewModel
class MainTabHeaderViewModel @Inject constructor(
    session: SessionRepository,
    profile: ProfileRepository,
) : ViewModel() {

    @OptIn(ExperimentalCoroutinesApi::class)
    val state: StateFlow<MainTabHeaderState> = session.state
        .flatMapLatest { state ->
            if (state is SessionState.SignedIn) {
                profile.observeProfile().map { me ->
                    MainTabHeaderState(
                        signedIn = true,
                        displayName = me?.displayName ?: state.displayName,
                    )
                }
            } else {
                flowOf(MainTabHeaderState())
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MainTabHeaderState())
}
/** Position the wordmark independently of both side controls. */
@Composable
fun MainTabHeader(
    onProfile: () -> Unit,
    modifier: Modifier = Modifier,
    viewModel: MainTabHeaderViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    Box(modifier.fillMaxWidth().height(60.dp).padding(horizontal = 20.dp)) {
        RovaBrandMark(Modifier.align(Alignment.CenterStart), clearSpace = 0.dp)
        RovaWordmark(Modifier.align(Alignment.Center), decorative = false, clearSpace = 0.dp)
        Box(Modifier.align(Alignment.CenterEnd)) {
            RovaAvatar(displayName = state.displayName?.displayCopy(), onClick = onProfile)
        }
    }
}
