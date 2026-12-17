package com.rova.core.datastore

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import java.io.File

@RunWith(RobolectricTestRunner::class)
class PreferencesFileLocationTest {
    @Test
    fun preferencesLiveInFilesDatastore() {
        val context: Context = ApplicationProvider.getApplicationContext()
        // Must not be datastore/rova_secure.preferences_pb, which backup rules exclude for tokens.
        assertEquals(
            File(context.filesDir, "datastore/rova_preferences.preferences_pb").absolutePath,
            RovaPreferencesDataSource.preferencesFile(context).absolutePath,
        )
    }
}
