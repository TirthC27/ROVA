package com.rova.core.maps.di

import android.content.Context
import androidx.room.Room
import com.rova.core.common.config.AppConfig
import com.rova.core.common.dispatchers.ApplicationScope
import com.rova.core.common.dispatchers.Dispatcher
import com.rova.core.common.dispatchers.RovaDispatchers
import com.rova.core.maps.OfflineRegionManager
import com.rova.core.maps.manifest.OfflineManifestSource
import com.rova.core.maps.network.MapsHttp
import com.rova.core.maps.network.MapsHttpClient
import com.rova.core.maps.offline.DefaultOfflineRegionManager
import com.rova.core.maps.offline.DownloadScheduler
import com.rova.core.maps.offline.PackageDownloader
import com.rova.core.maps.offline.PackageFiles
import com.rova.core.maps.offline.StatFsStorageSpace
import com.rova.core.maps.offline.StorageSpace
import com.rova.core.maps.offline.WorkManagerDownloadScheduler
import com.rova.core.maps.offline.db.OfflineMapsDatabase
import com.rova.core.maps.offline.db.OfflinePackageDao
import com.rova.core.maps.style.DefaultMapStyleResolver
import com.rova.core.maps.style.MapStyleResolver
import com.rova.core.network.env.EnvironmentInterceptors
import dagger.Binds
import dagger.BindsOptionalOf
import dagger.Module
import dagger.Provides
import dagger.hilt.InstallIn
import dagger.hilt.android.qualifiers.ApplicationContext
import dagger.hilt.components.SingletonComponent
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.launch
import okhttp3.Interceptor
import okhttp3.OkHttpClient
import java.util.Optional
import javax.inject.Singleton

/**
 * Environment-independent map bindings. DEMO and LIVE differ only in `AppConfig.mapStyleUrl`,
 * the `@EnvironmentInterceptors` set and the [OfflineManifestSource] implementation.
 */
@Module
@InstallIn(SingletonComponent::class)
abstract class MapsBindingsModule {
    @Binds
    abstract fun bindStyleResolver(impl: DefaultMapStyleResolver): MapStyleResolver

    @Binds
    abstract fun bindScheduler(impl: WorkManagerDownloadScheduler): DownloadScheduler

    /** Bound by the data layer (Lane C). Absent → expired URLs fail with `manifest_refresh_unavailable`. */
    @BindsOptionalOf
    abstract fun optionalManifestSource(): OfflineManifestSource
}

@Module
@InstallIn(SingletonComponent::class)
object MapsModule {

    @Provides
    @Singleton
    @MapsHttpClient
    fun mapsHttpClient(
        @EnvironmentInterceptors environmentInterceptors: Set<@JvmSuppressWildcards Interceptor>,
        config: AppConfig,
    ): OkHttpClient = MapsHttp.build(environmentInterceptors, MapsHttp.userAgent(config.versionName))

    @Provides
    @Singleton
    fun offlineMapsDatabase(@ApplicationContext context: Context): OfflineMapsDatabase =
        Room.databaseBuilder(context, OfflineMapsDatabase::class.java, OfflineMapsDatabase.NAME).build()

    @Provides
    fun offlinePackageDao(database: OfflineMapsDatabase): OfflinePackageDao = database.packages()

    @Provides
    @Singleton
    fun packageFiles(@ApplicationContext context: Context): PackageFiles = PackageFiles(context.filesDir)

    @Provides
    fun storageSpace(): StorageSpace = StatFsStorageSpace()

    @Provides
    @Singleton
    fun packageDownloader(
        dao: OfflinePackageDao,
        files: PackageFiles,
        @MapsHttpClient client: OkHttpClient,
        storage: StorageSpace,
        manifestSource: Optional<OfflineManifestSource>,
        @Dispatcher(RovaDispatchers.IO) io: CoroutineDispatcher,
    ): PackageDownloader = PackageDownloader(dao, files, client, storage, manifestSource.orElse(null), io)

    @Provides
    @Singleton
    fun offlineRegionManager(
        dao: OfflinePackageDao,
        files: PackageFiles,
        storage: StorageSpace,
        scheduler: DownloadScheduler,
        @Dispatcher(RovaDispatchers.IO) io: CoroutineDispatcher,
        @ApplicationScope scope: CoroutineScope,
    ): OfflineRegionManager = DefaultOfflineRegionManager(dao, files, storage, scheduler, io).also { manager ->
        // Recovery after process death: re-enqueue interrupted downloads, sweep orphaned files.
        scope.launch { manager.recover() }
    }
}
