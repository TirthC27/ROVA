package com.rova.core.ui

import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.hilt.navigation.compose.hiltViewModel
import androidx.lifecycle.ViewModel
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewModelScope
import com.rova.core.brand.RovaBrandLockup
import com.rova.core.data.repository.NotificationRepository
import com.rova.core.data.repository.ProfileRepository
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaMainHeader
import com.rova.core.designsystem.component.RovaNotificationButton
import com.rova.core.session.SessionRepository
import com.rova.core.session.SessionState
import dagger.hilt.android.lifecycle.HiltViewModel
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.stateIn
import javax.inject.Inject

/** What the shared main-tab header shows. */
data class MainTabHeaderState(
    val signedIn: Boolean = false,
    val displayName: String? = null,
    val hasUnreadNotifications: Boolean = false,
)

@HiltViewModel
class MainTabHeaderViewModel @Inject constructor(
    session: SessionRepository,
    profile: ProfileRepository,
    notifications: NotificationRepository,
) : ViewModel() {

    @OptIn(ExperimentalCoroutinesApi::class)
    val state: StateFlow<MainTabHeaderState> = session.state
        .flatMapLatest { state ->
            if (state is SessionState.SignedIn) {
                combine(profile.observeProfile(), notifications.observeUnreadCount()) { me, unread ->
                    MainTabHeaderState(
                        signedIn = true,
                        displayName = me?.displayName ?: state.displayName,
                        hasUnreadNotifications = unread > 0,
                    )
                }
            } else {
                flowOf(MainTabHeaderState())
            }
        }
        .stateIn(viewModelScope, SharingStarted.WhileSubscribed(5_000), MainTabHeaderState())
}

/**
 * Header for the three main tabs (Explore, Quiet Nearby, Offline Maps), as in the approved main
 * screen references: canonical brand lockup on the left, notifications bell (with an unread dot)
 * and profile avatar on the right. Inner screens use `RovaToolbar` instead.
 *
 * The avatar shows honest initials (no stock photo). Signed-out users still get both actions;
 * the destinations handle sign-in.
 */
@Composable
fun MainTabHeader(
    onNotifications: () -> Unit,
    onProfile: () -> Unit,
    modifier: Modifier = Modifier,
    viewModel: MainTabHeaderViewModel = hiltViewModel(),
) {
    val state by viewModel.state.collectAsStateWithLifecycle()
    RovaMainHeader(
        modifier = modifier,
        brand = { RovaBrandLockup() },
        actions = {
            RovaNotificationButton(hasUnread = state.hasUnreadNotifications, onClick = onNotifications)
            RovaAvatar(displayName = state.displayName, onClick = onProfile)
        },
    )
}
