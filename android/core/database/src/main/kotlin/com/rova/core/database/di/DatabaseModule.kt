package com.rova.core.database.di

import android.content.Context
import androidx.room.Room
import com.rova.core.database.CacheDatabaseCleaner
import com.rova.core.database.RoomCacheDatabaseCleaner
import com.rova.core.database.RovaCacheDatabase
import com.rova.core.database.RovaCacheMigrations
import com.rova.core.database.cache.CacheStore
import com.rova.core.database.cache.RoomCacheStore
import com.rova.core.database.dao.CachedDocumentDao
import com.rova.core.database.dao.NotificationDao
import com.rova.core.database.dao.PendingMutationDao
import com.rova.core.database.dao.SyncStateDao
import com.rova.core.database.dao.WishlistDao
import dagger.Binds
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import javax.inject.Singleton

@Module
@InstallIn(SingletonComponent::class)
internal object DatabaseModule {
    @Provides
    @Singleton
    fun provideRovaCacheDatabase(@ApplicationContext context: Context): RovaCacheDatabase =
        Room.databaseBuilder(context, RovaCacheDatabase::class.java, RovaCacheDatabase.FILE_NAME)
            .addMigrations(*RovaCacheMigrations.ALL)
            // Upgrades must always migrate (wishlist intents and queued mutations are user data).
            // Downgrades only happen on development installs.
            .fallbackToDestructiveMigrationOnDowngrade(dropAllTables = true)
            .build()

    @Provides
    fun provideCachedDocumentDao(database: RovaCacheDatabase): CachedDocumentDao = database.cachedDocumentDao()

    @Provides
    fun provideWishlistDao(database: RovaCacheDatabase): WishlistDao = database.wishlistDao()

    @Provides
    fun providePendingMutationDao(database: RovaCacheDatabase): PendingMutationDao = database.pendingMutationDao()

    @Provides
    fun provideNotificationDao(database: RovaCacheDatabase): NotificationDao = database.notificationDao()

    @Provides
    fun provideSyncStateDao(database: RovaCacheDatabase): SyncStateDao = database.syncStateDao()

    @Provides
    @Singleton
    fun provideCacheStore(dao: CachedDocumentDao): CacheStore = RoomCacheStore(dao)
}

@Module
@InstallIn(SingletonComponent::class)
internal abstract class DatabaseBindingsModule {
    @Binds
    abstract fun bindCacheDatabaseCleaner(impl: RoomCacheDatabaseCleaner): CacheDatabaseCleaner
}
