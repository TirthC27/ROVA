package com.rova.core.datastore.di

import android.content.Context
import com.rova.core.common.dispatchers.Dispatcher
import com.rova.core.common.dispatchers.RovaDispatchers
import com.rova.core.datastore.RovaPreferencesDataSource
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.SupervisorJob
import javax.inject.Singleton

/**
 * Provides the preferences data source. The underlying `DataStore<Preferences>` is deliberately
 * not bound in the graph, so it cannot collide with other DataStores (for example the encrypted
 * token store in `:core:security`).
 */
@Module
@InstallIn(SingletonComponent::class)
internal object DataStoreModule {
    @Provides
    @Singleton
    fun provideRovaPreferencesDataSource(
        @ApplicationContext context: Context,
        @Dispatcher(RovaDispatchers.IO) ioDispatcher: CoroutineDispatcher,
    ): RovaPreferencesDataSource = RovaPreferencesDataSource(
        RovaPreferencesDataSource.createDataStore(CoroutineScope(ioDispatcher + SupervisorJob())) {
            RovaPreferencesDataSource.preferencesFile(context)
        },
    )
}
