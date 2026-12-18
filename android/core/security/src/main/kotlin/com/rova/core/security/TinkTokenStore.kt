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
 *
 * Keystore invalidation: when the AEAD cannot be created even after a retry, the stored record
 * is deleted, the key material is destroyed and fresh keys are created ([aeadOrRecover]). Data
 * that no longer decrypts is deleted on read. Either way the caller sees "no session" and the
 * user signs in again; nothing throws.
 */
class TinkTokenStore(
    private val dataStore: DataStore<Preferences>,
    private val aeadProvider: AeadProvider,
    private val ioDispatcher: CoroutineDispatcher,
) : TokenStore {
    private val mutex = Mutex()
    private var cachedAead: Aead? = null
    override suspend fun save(tokens: AuthTokens): Boolean =
        write(replaceAccount = false) { aead -> sealTokens(aead, tokens) }
    override suspend fun saveSession(session: StoredSession): Boolean =
        write(replaceAccount = true) { aead -> sealTokens(aead, session.tokens) + sealAccount(aead, session.account) }
    override suspend fun read(): AuthTokens? = withContext(ioDispatcher) {
        mutex.withLock { readLocked(withAccount = false)?.first }
    }
    override suspend fun readSession(): StoredSession? = withContext(ioDispatcher) {
        mutex.withLock { readLocked(withAccount = true)?.let { (tokens, account) -> account?.let { StoredSession(tokens, it) } } }
    }
    override suspend fun clear() = withContext(ioDispatcher) {
        mutex.withLock { clearLocked() }
    }
    /**
     * Encrypts the values from [seal] and writes them in one edit. The token slots are always
     * replaced; the account slots too when [replaceAccount] (the whole record is rewritten).
     * Returns false on any failure.
     */
    private suspend fun write(
        replaceAccount: Boolean,
        seal: (Aead) -> List<Preferences.Pair<String>>,
    ): Boolean = withContext(ioDispatcher) {
        mutex.withLock {
            val aead = aeadOrRecover() ?: return@withLock false
            try {
                val sealed = seal(aead)
                dataStore.edit { prefs ->
                    if (replaceAccount) prefs.clear() else TOKEN_KEYS.forEach { prefs.remove(it) }
                    prefs.putAll(*sealed.toTypedArray())
                }
                true
            } catch (e: CancellationException) {
                throw e
            } catch (e: Exception) {
                // Drop the primitive so the next call re-creates it (and recovers if the keys broke).
                cachedAead = null
                false
            }
        }
    }
    private suspend fun readLocked(withAccount: Boolean): Pair<AuthTokens, SessionAccount?>? {
        val prefs = try {
            dataStore.data.first()
        } catch (e: IOException) {
            return null
        }
        val access = prefs[ACCESS_TOKEN]
        val refresh = prefs[REFRESH_TOKEN]
        val userId = prefs[ACCOUNT_USER_ID]
        if (access == null || refresh == null || (withAccount && userId == null)) {
            // A partial record is unusable; drop it so the session layer sees "signed out".
            if (prefs.asMap().isNotEmpty()) clearLocked()
            return null
        }
        val aead = aeadOrRecover() ?: return null
        return try {
            val tokens = AuthTokens(
                accessToken = aead.open(access, AD_ACCESS),
                refreshToken = aead.open(refresh, AD_REFRESH),
                accessTokenExpiresAt = prefs[ACCESS_EXPIRY]?.let {
                    Instant.ofEpochMilli(aead.open(it, AD_EXPIRY).toLong())
                },
            )
            val account = if (withAccount && userId != null) {
                SessionAccount(
                    userId = aead.open(userId, AD_USER_ID),
                    displayName = prefs[ACCOUNT_DISPLAY_NAME]?.let { aead.open(it, AD_DISPLAY_NAME) },
                    email = prefs[ACCOUNT_EMAIL]?.let { aead.open(it, AD_EMAIL) },
                )
            } else {
                null
            }
            tokens to account
        } catch (e: CancellationException) {
            throw e
        } catch (e: Exception) {
            // Tampered or corrupted ciphertext, or data written under keys that no longer exist.
            clearLocked()
            null
        }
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
     * the stored record is cleared, the keys destroyed and new keys created. Returns null when
     * even fresh keys cannot be created.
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
    private fun sealTokens(aead: Aead, tokens: AuthTokens): List<Preferences.Pair<String>> = buildList {
        add(ACCESS_TOKEN to aead.seal(tokens.accessToken, AD_ACCESS))
        add(REFRESH_TOKEN to aead.seal(tokens.refreshToken, AD_REFRESH))
        tokens.accessTokenExpiresAt?.let { add(ACCESS_EXPIRY to aead.seal(it.toEpochMilli().toString(), AD_EXPIRY)) }
    }
    private fun sealAccount(aead: Aead, account: SessionAccount): List<Preferences.Pair<String>> = buildList {
        add(ACCOUNT_USER_ID to aead.seal(account.userId, AD_USER_ID))
        account.displayName?.let { add(ACCOUNT_DISPLAY_NAME to aead.seal(it, AD_DISPLAY_NAME)) }
        account.email?.let { add(ACCOUNT_EMAIL to aead.seal(it, AD_EMAIL)) }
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
        internal val ACCOUNT_USER_ID = stringPreferencesKey("account_user_id")
        internal val ACCOUNT_DISPLAY_NAME = stringPreferencesKey("account_display_name")
        internal val ACCOUNT_EMAIL = stringPreferencesKey("account_email")
        private val TOKEN_KEYS = listOf(ACCESS_TOKEN, REFRESH_TOKEN, ACCESS_EXPIRY)
        private val AD_ACCESS = "rova/token/access/v1".toByteArray(Charsets.UTF_8)
        private val AD_REFRESH = "rova/token/refresh/v1".toByteArray(Charsets.UTF_8)
        private val AD_EXPIRY = "rova/token/access-expiry/v1".toByteArray(Charsets.UTF_8)
        private val AD_USER_ID = "rova/account/user-id/v1".toByteArray(Charsets.UTF_8)
        private val AD_DISPLAY_NAME = "rova/account/display-name/v1".toByteArray(Charsets.UTF_8)
        private val AD_EMAIL = "rova/account/email/v1".toByteArray(Charsets.UTF_8)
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
