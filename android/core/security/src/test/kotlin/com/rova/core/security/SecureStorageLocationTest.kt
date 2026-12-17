package com.rova.core.security

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.ConscryptMode
import java.io.File

/**
 * The names must match the exclusions in app `backup_rules.xml` and `data_extraction_rules.xml`.
 *
 * Conscrypt is off: Robolectric otherwise installs it as the JVM-wide top security provider,
 * and the plain-JVM Tink tests in the same test JVM then fail JCE provider verification.
 */
@RunWith(RobolectricTestRunner::class)
@ConscryptMode(ConscryptMode.Mode.OFF)
class SecureStorageLocationTest {
    private val context: Context = ApplicationProvider.getApplicationContext()

    @Test
    fun encryptedTokensLiveInExcludedDataStoreFile() {
        assertEquals(
            File(context.filesDir, "datastore/rova_secure.preferences_pb").absolutePath,
            TinkTokenStore.secureFile(context).absolutePath,
        )
    }

    @Test
    fun keysetAndMasterKeyUseExcludedNames() {
        assertEquals("rova_secure_tokens", AndroidKeystoreAeadProvider.PREF_FILE_NAME)
        assertEquals("android-keystore://rova_token_master_key", AndroidKeystoreAeadProvider.MASTER_KEY_URI)
        assertEquals(
            AndroidKeystoreAeadProvider.MASTER_KEY_URI,
            "android-keystore://" + AndroidKeystoreAeadProvider.MASTER_KEY_ALIAS,
        )
    }
}
