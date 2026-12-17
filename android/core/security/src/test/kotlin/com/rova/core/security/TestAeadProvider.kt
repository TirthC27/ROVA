package com.rova.core.security

import com.google.crypto.tink.Aead
import com.google.crypto.tink.KeysetHandle
import com.google.crypto.tink.RegistryConfiguration
import com.google.crypto.tink.aead.AeadConfig
import com.google.crypto.tink.aead.PredefinedAeadParameters
import java.security.GeneralSecurityException

/**
 * Test-only provider: an in-memory Tink AES-256-GCM keyset, no Android Keystore.
 * [failuresBeforeSuccess] simulates an unusable Keystore key for that many [aead] calls.
 */
internal class TestAeadProvider(var failuresBeforeSuccess: Int = 0) : AeadProvider {
    var aeadCalls = 0
        private set
    var resetCalls = 0
        private set
    private var handle: KeysetHandle? = null

    override fun aead(): Aead {
        aeadCalls++
        if (failuresBeforeSuccess > 0) {
            failuresBeforeSuccess--
            throw GeneralSecurityException("simulated keystore failure")
        }
        AeadConfig.register()
        val keyset = handle ?: KeysetHandle.generateNew(PredefinedAeadParameters.AES256_GCM).also { handle = it }
        return keyset.getPrimitive(RegistryConfiguration.get(), Aead::class.java)
    }

    override fun reset() {
        resetCalls++
        handle = null
    }
}
