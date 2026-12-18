package com.rova.core.security

import android.content.Context
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.runBlocking
import org.junit.After
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Before
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.security.KeyStore
import java.time.Instant

/**
 * Real Android Keystore path (cannot run on Robolectric). Uses test-only names so it never
 * touches the app's own keyset, master key or token file.
 */
@RunWith(AndroidJUnit4::class)
class AndroidKeystoreTokenStoreTest {
    private val context: Context = ApplicationProvider.getApplicationContext()
    private val file = File(context.filesDir, "datastore/$FILE_NAME.preferences_pb")
    private val tokens = AuthTokens(
        accessToken = "instrumented-access-SECRET",
        refreshToken = "instrumented-refresh-SECRET",
        accessTokenExpiresAt = Instant.ofEpochMilli(1_800_000_000_000),
    )

    private fun provider() = AndroidKeystoreAeadProvider(
        context = context,
        prefFileName = PREF_FILE,
        keysetName = KEYSET,
        masterKeyAlias = MASTER_KEY_ALIAS,
    )

    /** Runs [block] with a store whose DataStore is closed afterwards, so the file can be reopened. */
    private fun <T> withStore(block: suspend (TinkTokenStore) -> T): T = runBlocking {
        val scope = CoroutineScope(Dispatchers.IO + Job())
        try {
            block(TinkTokenStore(TinkTokenStore.createDataStore(scope) { file }, provider(), Dispatchers.IO))
        } finally {
            scope.coroutineContext[Job]!!.cancelAndJoin()
        }
    }

    @Before
    @After
    fun cleanUp() {
        provider().reset()
        file.delete()
    }

    @Test
    fun roundTripWithKeystoreWrappedKeyset() {
        assertTrue(withStore { it.save(tokens) })
        assertEquals(tokens, withStore { it.read() })

        assertTrue(KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.containsAlias(MASTER_KEY_ALIAS))
        val raw = String(file.readBytes(), Charsets.ISO_8859_1)
        assertFalse(raw.contains(tokens.accessToken))
        assertFalse(raw.contains(tokens.refreshToken))
        val keysetXml = context.getSharedPreferences(PREF_FILE, Context.MODE_PRIVATE).getString(KEYSET, null)
        assertTrue("keyset is stored (wrapped by the Keystore key)", !keysetXml.isNullOrEmpty())
    }

    @Test
    fun deletedMasterKeyClearsTokensInsteadOfCrashing() {
        assertTrue(withStore { it.save(tokens) })

        // Simulates Keystore invalidation: the wrapping key is gone, the wrapped keyset remains.
        KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(MASTER_KEY_ALIAS)

        assertNull(withStore { it.read() })
        assertTrue(withStore { it.save(tokens) })
        assertEquals(tokens, withStore { it.read() })
    }

    @Test
    fun sessionWithAccountRoundTripsAndKeepsTheAccountOnRotation() {
        val session = StoredSession(tokens, SessionAccount("instrumented-user", "Instrumented NAME", "instrumented@example.invalid"))
        assertTrue(withStore { it.saveSession(session) })
        assertEquals(session, withStore { it.readSession() })
        val rotated = tokens.copy(accessToken = "instrumented-access-2", refreshToken = "instrumented-refresh-2")
        assertTrue(withStore { it.save(rotated) })
        assertEquals(session.copy(tokens = rotated), withStore { it.readSession() })
        val raw = String(file.readBytes(), Charsets.ISO_8859_1)
        assertFalse(raw.contains("instrumented@example.invalid"))
        assertFalse(raw.contains("Instrumented NAME"))
    }
    @Test
    fun deletedMasterKeyClearsTheSessionInsteadOfCrashing() {
        val session = StoredSession(tokens, SessionAccount("instrumented-user", null, null))
        assertTrue(withStore { it.saveSession(session) })
        KeyStore.getInstance("AndroidKeyStore").apply { load(null) }.deleteEntry(MASTER_KEY_ALIAS)
        assertNull(withStore { it.readSession() })
        assertTrue(withStore { it.saveSession(session) })
        assertEquals(session, withStore { it.readSession() })
    }
    @Test
    fun clearRemovesTokens() {
        withStore { it.save(tokens) }
        withStore { it.clear() }
        assertNull(withStore { it.read() })
    }

    private companion object {
        const val FILE_NAME = "rova_secure_instrumented_test"
        const val PREF_FILE = "rova_secure_tokens_instrumented_test"
        const val KEYSET = "rova_token_keyset_instrumented_test"
        const val MASTER_KEY_ALIAS = "rova_token_master_key_instrumented_test"
    }
}
