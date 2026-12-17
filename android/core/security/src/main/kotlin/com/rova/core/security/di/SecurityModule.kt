package com.rova.core.security.di

import android.content.Context
import com.rova.core.common.dispatchers.Dispatcher
import com.rova.core.common.dispatchers.RovaDispatchers
import com.rova.core.security.AndroidKeystoreAeadProvider
import com.rova.core.security.TinkTokenStore
import com.rova.core.security.TokenStore
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import javax.inject.Singleton

/** Binds [TokenStore]. The secure DataStore is private to this module and not in the graph. */
@Module
@InstallIn(SingletonComponent::class)
internal object SecurityModule {
    @Provides
    @Singleton
    fun provideTokenStore(
        @ApplicationContext context: Context,
        @Dispatcher(RovaDispatchers.IO) ioDispatcher: CoroutineDispatcher,
    ): TokenStore = TinkTokenStore(
        dataStore = TinkTokenStore.createDataStore(CoroutineScope(ioDispatcher + SupervisorJob())) {
            TinkTokenStore.secureFile(context)
        },
        aeadProvider = AndroidKeystoreAeadProvider(context),
        ioDispatcher = ioDispatcher,
    )
}
