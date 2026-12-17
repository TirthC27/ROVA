package com.rova.core.security

import androidx.datastore.core.DataStore
import androidx.datastore.core.DataStoreFactory
import androidx.datastore.core.okio.OkioStorage
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.PreferencesSerializer
import kotlinx.coroutines.CoroutineScope
import okio.FileSystem
import okio.Path.Companion.toOkioPath
import java.io.File

/**
 * Host-test DataStore: production corruption handler and the same file format, on Okio storage.
 * DataStore's `File` storage (used on devices) cannot overwrite files on Windows hosts
 * (`File.renameTo`), so every second write would fail there.
 */
internal fun hostSecureDataStore(scope: CoroutineScope, file: File): DataStore<Preferences> =
    DataStoreFactory.create(
        storage = OkioStorage(FileSystem.SYSTEM, PreferencesSerializer) { file.absoluteFile.toOkioPath() },
        corruptionHandler = TinkTokenStore.corruptionHandler(),
        migrations = emptyList(),
        scope = scope,
    )
