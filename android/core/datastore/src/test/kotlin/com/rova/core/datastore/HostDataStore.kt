package com.rova.core.datastore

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
 *
 * DataStore's `File` storage (used on devices) replaces the file with `File.renameTo`, which
 * cannot overwrite an existing file on Windows, so every second write fails on Windows hosts.
 * Okio's atomic move uses `REPLACE_EXISTING` and works on every host.
 */
internal fun hostPreferencesDataStore(scope: CoroutineScope, file: File): DataStore<Preferences> =
    DataStoreFactory.create(
        storage = OkioStorage(FileSystem.SYSTEM, PreferencesSerializer) { file.absoluteFile.toOkioPath() },
        corruptionHandler = RovaPreferencesDataSource.corruptionHandler(),
        migrations = emptyList(),
        scope = scope,
    )
