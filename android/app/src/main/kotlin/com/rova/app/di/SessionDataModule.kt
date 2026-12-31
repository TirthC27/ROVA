package com.rova.app.di

import com.rova.core.data.cleanup.DataCleanup
import com.rova.core.data.presence.VenuePresence
import com.rova.core.session.SessionCleanup
import com.rova.core.session.SessionEndReason
import dagger.Lazy
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet

@Module
@InstallIn(SingletonComponent::class)
internal object SessionDataModule {
    /** Sign-out, session expiry and account deletion stop venue presence monitoring. */
    @Provides
    @IntoSet
    fun stopVenuePresence(presence: Lazy<VenuePresence>): SessionCleanup = object : SessionCleanup {
        override suspend fun onSessionEnded(reason: SessionEndReason) = presence.get().withdraw()
    }

    @Provides
    @IntoSet
    fun clearAccountCache(data: Lazy<DataCleanup>): SessionCleanup = object : SessionCleanup {
        override suspend fun onSessionEnded(reason: SessionEndReason) {
            when (reason) {
                SessionEndReason.ACCOUNT_DELETED -> data.get().onAccountDeleted()
                SessionEndReason.LOGOUT, SessionEndReason.SESSION_EXPIRED -> data.get().onSignedOut()
            }
        }
    }
}
