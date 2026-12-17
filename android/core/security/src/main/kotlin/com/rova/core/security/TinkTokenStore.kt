package com.rova.core.security

import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.datastore.preferences.preferencesDataStoreFile
import com.google.crypto.tink.Aead
import kotlinx.coroutines.CoroutineDispatcher
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException
import java.time.Instant
import java.util.Base64
import kotlin.coroutines.cancellation.CancellationException

/**
 * [TokenStore] that encrypts each value with Tink AEAD and keeps only Base64 ciphertext in the
 * DataStore file `rova_secure` (`files/datastore/rova_secure.preferences_pb`, excluded from
 * backup). Each value uses its own associated data, so a ciphertext cannot be moved to another
 * slot (for example, the refresh token presented as the access token).
 */
class TinkTokenStore(
    private val dataStore: DataStore<Preferences>,
    private val aeadProvider: AeadProvider,
    private val ioDispatcher: CoroutineDispatcher,
) : TokenStore {
    private val mutex = Mutex()
    private var cachedAead: Aead? = null

    override suspend fun save(tokens: AuthTokens): Boolean = withContext(ioDispatcher) {
        mutex.withLock {
            val aead = aeadOrRecover() ?: return@withLock false
            try {
                val access = aead.seal(tokens.accessToken, AD_ACCESS)
                val refresh = aead.seal(tokens.refreshToken, AD_REFRESH)
                val expiry = tokens.accessTokenExpiresAt?.let { aead.seal(it.toEpochMilli().toString(), AD_EXPIRY) }
                dataStore.edit { prefs ->
                    prefs.clear()
                    prefs[ACCESS_TOKEN] = access
                    prefs[REFRESH_TOKEN] = refresh
                    expiry?.let { prefs[ACCESS_EXPIRY] = it }
                }
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                false
            }
        }
    }

    override suspend fun read(): AuthTokens? = withContext(ioDispatcher) {
        mutex.withLock {
            val prefs = try {
                dataStore.data.first()
            } catch (e: IOException) {
                return@withLock null
            }
            val access = prefs[ACCESS_TOKEN]
            val refresh = prefs[REFRESH_TOKEN]
            if (access == null || refresh == null) {
                // A partial record is unusable; drop it so the session layer sees "signed out".
                if (prefs.asMap().isNotEmpty()) clearLocked()
                return@withLock null
            }
            val aead = aeadOrRecover() ?: return@withLock null
            try {
                AuthTokens(
                    accessToken = aead.open(access, AD_ACCESS),
                    refreshToken = aead.open(refresh, AD_REFRESH),
                    accessTokenExpiresAt = prefs[ACCESS_EXPIRY]?.let {
                        Instant.ofEpochMilli(aead.open(it, AD_EXPIRY).toLong())
                    },
                )
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // Tampered or corrupted ciphertext, or data written under keys that no longer exist.
                clearLocked()
                null
            }
        }
    }

    override suspend fun clear() = withContext(ioDispatcher) {
        mutex.withLock { clearLocked() }
    }

    private suspend fun clearLocked() {
        try {
            dataStore.edit { it.clear() }
        } catch (e: IOException) {
            // Nothing else to do; a later read treats unreadable data as signed out.
        }
    }

    /**
     * Returns the AEAD. Creation is retried once (some Keystore errors are transient). If it still
     * fails, the key material is treated as unusable (Keystore key invalidated, keyset corrupted):
     * the tokens are cleared, the keys destroyed and new keys created. Returns null when even
     * fresh keys cannot be created.
     */
    private suspend fun aeadOrRecover(): Aead? {
        cachedAead?.let { return it }
        val aead = tryCreateAead() ?: tryCreateAead() ?: run {
            clearLocked()
            runCatching { aeadProvider.reset() }
            tryCreateAead()
        }
        cachedAead = aead
        return aead
    }

    // Keystore failures surface as many exception types (GeneralSecurityException, ProviderException, ...).
    private fun tryCreateAead(): Aead? = try {
        aeadProvider.aead()
    } catch (e: Exception) {
        null
    }

    private fun Aead.seal(plaintext: String, associatedData: ByteArray): String =
        Base64.getEncoder().encodeToString(encrypt(plaintext.toByteArray(Charsets.UTF_8), associatedData))

    private fun Aead.open(ciphertext: String, associatedData: ByteArray): String =
        String(decrypt(Base64.getDecoder().decode(ciphertext), associatedData), Charsets.UTF_8)

    companion object {
        /** DataStore name; the file is `files/datastore/rova_secure.preferences_pb`. */
        const val FILE_NAME = "rova_secure"

        internal val ACCESS_TOKEN = stringPreferencesKey("access_token")
        internal val REFRESH_TOKEN = stringPreferencesKey("refresh_token")
        internal val ACCESS_EXPIRY = stringPreferencesKey("access_token_expires_at")

        private val AD_ACCESS = "rova/token/access/v1".toByteArray(Charsets.UTF_8)
        private val AD_REFRESH = "rova/token/refresh/v1".toByteArray(Charsets.UTF_8)
        private val AD_EXPIRY = "rova/token/access-expiry/v1".toByteArray(Charsets.UTF_8)

        fun secureFile(context: Context): File = context.preferencesDataStoreFile(FILE_NAME)

        /** Creates the production DataStore (file storage) with [corruptionHandler]. */
        fun createDataStore(scope: CoroutineScope, produceFile: () -> File): DataStore<Preferences> =
            PreferenceDataStoreFactory.create(
                corruptionHandler = corruptionHandler(),
                scope = scope,
                produceFile = produceFile,
            )

        /** An unreadable file is replaced with an empty one: the user signs in again. */
        internal fun corruptionHandler(): ReplaceFileCorruptionHandler<Preferences> =
            ReplaceFileCorruptionHandler { emptyPreferences() }
    }
}
