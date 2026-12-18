package com.rova.core.security

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.cancelAndJoin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.StandardTestDispatcher
import kotlinx.coroutines.test.TestScope
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNotEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File
import java.time.Instant
import java.util.Base64

class TinkTokenStoreTest {
    @get:Rule
    val tmp = TemporaryFolder()

    private val file: File get() = File(tmp.root, "rova_secure.preferences_pb")
    private val provider = TestAeadProvider()

    private val tokens = AuthTokens(
        accessToken = "access-7f3c9e1a-SECRET-ACCESS-VALUE",
        refreshToken = "refresh-2b8d4f60-SECRET-REFRESH-VALUE",
        accessTokenExpiresAt = Instant.parse("2026-12-17T11:00:00Z"),
    )

    private fun TestScope.newDataStore(scope: CoroutineScope = backgroundScope): DataStore<Preferences> =
        hostSecureDataStore(scope, file)

    private fun TestScope.newStore(
        dataStore: DataStore<Preferences> = newDataStore(),
        aeadProvider: AeadProvider = provider,
    ) = TinkTokenStore(dataStore, aeadProvider, StandardTestDispatcher(testScheduler))

    @Test
    fun readWithNothingStoredReturnsNullWithoutTouchingKeys() = runTest {
        assertNull(newStore().read())
        assertEquals(0, provider.aeadCalls)
    }

    @Test
    fun saveThenReadRoundTrips() = runTest {
        val store = newStore()
        assertTrue(store.save(tokens))
        assertEquals(tokens, store.read())
    }

    @Test
    fun nullExpiryRoundTrips() = runTest {
        val store = newStore()
        val withoutExpiry = tokens.copy(accessTokenExpiresAt = null)
        assertTrue(store.save(withoutExpiry))
        assertEquals(withoutExpiry, store.read())
    }

    @Test
    fun saveReplacesPreviousTokens() = runTest {
        val store = newStore()
        store.save(tokens)
        val rotated = AuthTokens("access-new", "refresh-new", null)
        store.save(rotated)
        assertEquals(rotated, store.read())
    }

    @Test
    fun tokensSurviveANewStoreInstance() = runTest {
        val firstScope = CoroutineScope(coroutineContext + Job())
        assertTrue(newStore(newDataStore(firstScope)).save(tokens))
        firstScope.coroutineContext[Job]!!.cancelAndJoin()

        assertEquals(tokens, newStore().read())
    }

    @Test
    fun clearRemovesTokens() = runTest {
        val store = newStore()
        store.save(tokens)
        store.clear()
        assertNull(store.read())
    }

    @Test
    fun tokensAreNeverWrittenInCleartext() = runTest {
        val firstScope = CoroutineScope(coroutineContext + Job())
        val dataStore = newDataStore(firstScope)
        newStore(dataStore).save(tokens)
        firstScope.coroutineContext[Job]!!.cancelAndJoin()

        val raw = file.readBytes()
        assertTrue("secure file must exist", raw.isNotEmpty())
        val asText = String(raw, Charsets.ISO_8859_1)
        for (secret in listOf(tokens.accessToken, tokens.refreshToken, "SECRET", tokens.accessTokenExpiresAt!!.toEpochMilli().toString())) {
            assertFalse("found '$secret' in cleartext", asText.contains(secret))
            assertFalse("found Base64 of '$secret'", asText.contains(Base64.getEncoder().encodeToString(secret.toByteArray())))
        }
        assertFalse(String(raw, Charsets.UTF_16LE).contains(tokens.accessToken))
    }

    @Test
    fun corruptedCiphertextIsClearedAndReadReturnsNull() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        dataStore.edit {
            val original = Base64.getDecoder().decode(it[TinkTokenStore.ACCESS_TOKEN]!!)
            original[original.size - 1] = (original[original.size - 1].toInt() xor 0x01).toByte()
            it[TinkTokenStore.ACCESS_TOKEN] = Base64.getEncoder().encodeToString(original)
        }

        assertNull(store.read())
        assertTrue("undecryptable tokens are deleted", dataStore.data.first().asMap().isEmpty())
        // The store stays usable: a new sign-in can be saved.
        assertTrue(store.save(tokens))
        assertEquals(tokens, store.read())
    }

    @Test
    fun invalidBase64IsClearedAndReadReturnsNull() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        dataStore.edit { it[TinkTokenStore.REFRESH_TOKEN] = "%%% not base64 %%%" }

        assertNull(store.read())
        assertTrue(dataStore.data.first().asMap().isEmpty())
    }

    @Test
    fun swappedCiphertextsAreRejectedByAssociatedData() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        dataStore.edit {
            val access = it[TinkTokenStore.ACCESS_TOKEN]!!
            it[TinkTokenStore.ACCESS_TOKEN] = it[TinkTokenStore.REFRESH_TOKEN]!!
            it[TinkTokenStore.REFRESH_TOKEN] = access
        }
        assertNull(store.read())
    }

    @Test
    fun partialRecordIsClearedAndReadReturnsNull() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        dataStore.edit { it.remove(TinkTokenStore.REFRESH_TOKEN) }

        assertNull(store.read())
        assertTrue(dataStore.data.first().asMap().isEmpty())
    }

    @Test
    fun corruptedFileFallsBackToSignedOut() = runTest {
        file.writeBytes(ByteArray(32) { 0xFF.toByte() })
        val store = newStore()
        assertNull(store.read())
        assertTrue(store.save(tokens))
        assertEquals(tokens, store.read())
    }

    @Test
    fun ciphertextsDifferBetweenSaves() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        val first = dataStore.data.first()[TinkTokenStore.ACCESS_TOKEN]
        store.save(tokens)
        val second = dataStore.data.first()[TinkTokenStore.ACCESS_TOKEN]
        assertNotEquals("AES-GCM uses a random nonce", first, second)
    }

    @Test
    fun invalidatedKeysClearTokensAndRecoverWithFreshKeys() = runTest {
        val dataStore = newDataStore()
        newStore(dataStore).save(tokens)

        // A new process where the Keystore key can no longer unwrap the keyset.
        val broken = TestAeadProvider(failuresBeforeSuccess = 2)
        val store = newStore(dataStore, broken)

        assertNull(store.read())
        assertEquals(1, broken.resetCalls)
        assertTrue("old tokens are deleted", dataStore.data.first().asMap().isEmpty())
        assertTrue(store.save(tokens))
        assertEquals(tokens, store.read())
    }

    @Test
    fun transientKeystoreErrorIsRetriedWithoutLosingTokens() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)

        provider.failuresBeforeSuccess = 1
        val secondProcess = newStore(dataStore)

        assertEquals(tokens, secondProcess.read())
        assertEquals(0, provider.resetCalls)
    }

    @Test
    fun unavailableKeystoreMeansSaveReturnsFalseWithoutCrashing() = runTest {
        val unavailable = TestAeadProvider(failuresBeforeSuccess = Int.MAX_VALUE)
        val store = newStore(aeadProvider = unavailable)

        assertFalse(store.save(tokens))
        assertNull(store.read())
        assertFalse(file.exists() && file.readBytes().let { String(it, Charsets.ISO_8859_1).contains(tokens.accessToken) })
    }

    @Test
    fun tokensToStringIsRedacted() {
        assertFalse(tokens.toString().contains(tokens.accessToken))
        assertFalse(tokens.toString().contains(tokens.refreshToken))
    }
    // ---- account slot (session restore) ----
    private val account = SessionAccount(
        userId = "user-0b6e1c2a",
        displayName = "Asha SECRET-NAME",
        email = "asha.secret@example.invalid",
    )
    private val session = StoredSession(tokens, account)
    @Test
    fun saveSessionRoundTripsTokensAndAccount() = runTest {
        val store = newStore()
        assertTrue(store.saveSession(session))
        assertEquals(session, store.readSession())
        assertEquals(tokens, store.read())
    }
    @Test
    fun accountWithoutNameOrEmailRoundTrips() = runTest {
        val store = newStore()
        val bare = StoredSession(tokens, SessionAccount("user-1", displayName = null, email = null))
        assertTrue(store.saveSession(bare))
        assertEquals(bare, store.readSession())
    }
    @Test
    fun tokenRotationKeepsTheAccount() = runTest {
        val store = newStore()
        store.saveSession(session)
        val rotated = AuthTokens("access-rotated", "refresh-rotated", Instant.parse("2026-12-17T11:15:00Z"))
        assertTrue(store.save(rotated))
        assertEquals(StoredSession(rotated, account), store.readSession())
    }
    @Test
    fun saveSessionReplacesThePreviousAccount() = runTest {
        val store = newStore()
        store.saveSession(session)
        val other = StoredSession(AuthTokens("a2", "r2", null), SessionAccount("user-2", null, null))
        store.saveSession(other)
        assertEquals(other, store.readSession())
    }
    @Test
    fun tokensWithoutAnAccountAreClearedByReadSession() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.save(tokens)
        assertNull(store.readSession())
        assertTrue("an unusable record is deleted", dataStore.data.first().asMap().isEmpty())
    }
    @Test
    fun accountIsNeverWrittenInCleartext() = runTest {
        val firstScope = CoroutineScope(coroutineContext + Job())
        newStore(newDataStore(firstScope)).saveSession(session)
        firstScope.coroutineContext[Job]!!.cancelAndJoin()
        val asText = String(file.readBytes(), Charsets.ISO_8859_1)
        for (secret in listOf(account.userId, account.displayName!!, account.email!!, "SECRET", "example.invalid")) {
            assertFalse("found '$secret' in cleartext", asText.contains(secret))
        }
    }
    @Test
    fun swappedAccountCiphertextsAreRejected() = runTest {
        val dataStore = newDataStore()
        val store = newStore(dataStore)
        store.saveSession(session)
        dataStore.edit {
            val name = it[TinkTokenStore.ACCOUNT_DISPLAY_NAME]!!
            it[TinkTokenStore.ACCOUNT_DISPLAY_NAME] = it[TinkTokenStore.ACCOUNT_EMAIL]!!
            it[TinkTokenStore.ACCOUNT_EMAIL] = name
        }
        assertNull(store.readSession())
        assertTrue(dataStore.data.first().asMap().isEmpty())
    }
    /**
     * Keystore invalidation where the key material is silently replaced (for example, the wrapped
     * keyset was lost and Tink created a new one): the old record no longer decrypts. It is
     * deleted, the read reports "no session" and a new sign-in can be stored.
     */
    @Test
    fun freshKeysCannotDecryptTheOldRecordSoItIsClearedWithoutCrashing() = runTest {
        val dataStore = newDataStore()
        newStore(dataStore).saveSession(session)
        provider.reset()
        val secondProcess = newStore(dataStore)
        assertNull(secondProcess.readSession())
        assertTrue("old record deleted", dataStore.data.first().asMap().isEmpty())
        assertNull(secondProcess.read())
        assertTrue(secondProcess.saveSession(session))
        assertEquals(session, secondProcess.readSession())
    }
    @Test
    fun invalidatedKeystoreKeyClearsTheSessionAndRecovers() = runTest {
        val dataStore = newDataStore()
        newStore(dataStore).saveSession(session)
        val broken = TestAeadProvider(failuresBeforeSuccess = 2)
        val store = newStore(dataStore, broken)
        assertNull(store.readSession())
        assertEquals(1, broken.resetCalls)
        assertTrue(dataStore.data.first().asMap().isEmpty())
        assertTrue(store.saveSession(session))
        assertEquals(session, store.readSession())
    }
    @Test
    fun unavailableKeystoreMeansSaveSessionReturnsFalse() = runTest {
        val store = newStore(aeadProvider = TestAeadProvider(failuresBeforeSuccess = Int.MAX_VALUE))
        assertFalse(store.saveSession(session))
        assertNull(store.readSession())
    }
    @Test
    fun accountToStringIsRedacted() {
        assertFalse(account.toString().contains(account.displayName!!))
        assertFalse(account.toString().contains(account.email!!))
        assertFalse(session.toString().contains(tokens.accessToken))
    }
}
