package com.rova.app.di
import android.content.Context
import coil3.SingletonImageLoader
import coil3.memory.MemoryCache
import com.rova.core.session.SessionCleanup
import com.rova.core.session.SessionEndReason
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import dagger.multibindings.IntoSet
/**
 * Owner-only photos (`OwnerMediaRef`) live only in Coil's memory cache. It is emptied when a session
 * ends, so nothing decoded for one account outlives its sign-out, expiry or deletion.
 */
internal class OwnerMediaCleanup(private val memoryCache: () -> MemoryCache?) : SessionCleanup {
    override suspend fun onSessionEnded(reason: SessionEndReason) {
        memoryCache()?.clear()
    }
}
@Module
@InstallIn(SingletonComponent::class)
internal object OwnerMediaModule {
    @Provides
    @IntoSet
    fun clearOwnerMedia(@ApplicationContext context: Context): SessionCleanup =
        OwnerMediaCleanup { SingletonImageLoader.get(context).memoryCache }
}
