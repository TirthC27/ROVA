package com.rova.core.security

import android.content.Context
import com.google.crypto.tink.Aead
import com.google.crypto.tink.KeyTemplates
import com.google.crypto.tink.RegistryConfiguration
import com.google.crypto.tink.aead.AeadConfig
import com.google.crypto.tink.integration.android.AndroidKeysetManager
import java.security.GeneralSecurityException
import java.security.KeyStore

/**
 * Tink AES-256-GCM keyset stored in shared preferences [prefFileName] and wrapped by the Android
 * Keystore master key [masterKeyAlias]. Both names are excluded from backup by the app's backup
 * rules. If the Keystore cannot wrap the keyset, [aead] throws instead of accepting Tink's
 * unencrypted-keyset fallback, so tokens are never protected by a cleartext key.
 */
class AndroidKeystoreAeadProvider(
    private val context: Context,
    private val prefFileName: String = PREF_FILE_NAME,
    private val keysetName: String = KEYSET_NAME,
    private val masterKeyAlias: String = MASTER_KEY_ALIAS,
) : AeadProvider {

    override fun aead(): Aead {
        AeadConfig.register()
        val manager = AndroidKeysetManager.Builder()
            .withSharedPref(context, keysetName, prefFileName)
            .withKeyTemplate(KeyTemplates.get("AES256_GCM"))
            .withMasterKeyUri(KEYSTORE_URI_PREFIX + masterKeyAlias)
            .build()
        if (!manager.isUsingKeystore) {
            throw GeneralSecurityException("Android Keystore is unavailable; refusing an unwrapped keyset")
        }
        return manager.keysetHandle.getPrimitive(RegistryConfiguration.get(), Aead::class.java)
    }

    override fun reset() {
        context.getSharedPreferences(prefFileName, Context.MODE_PRIVATE).edit().remove(keysetName).commit()
        runCatching {
            val keyStore = KeyStore.getInstance(ANDROID_KEYSTORE).apply { load(null) }
            if (keyStore.containsAlias(masterKeyAlias)) keyStore.deleteEntry(masterKeyAlias)
        }
    }

    companion object {
        /** Shared preferences file holding the wrapped keyset (`shared_prefs/rova_secure_tokens.xml`). */
        const val PREF_FILE_NAME = "rova_secure_tokens"
        const val KEYSET_NAME = "rova_token_keyset"
        const val MASTER_KEY_ALIAS = "rova_token_master_key"
        const val MASTER_KEY_URI = "android-keystore://rova_token_master_key"

        private const val KEYSTORE_URI_PREFIX = "android-keystore://"
        private const val ANDROID_KEYSTORE = "AndroidKeyStore"
    }
}
