package com.rova.core.security

import com.google.crypto.tink.Aead

/**
 * Supplies the AEAD primitive that encrypts tokens. Production uses
 * [AndroidKeystoreAeadProvider]; host tests use an in-memory Tink keyset because Robolectric
 * has no Android Keystore.
 */
interface AeadProvider {
    /** Returns the primitive, creating key material on first use. May throw on keystore errors. */
    fun aead(): Aead

    /**
     * Destroys the key material so the next [aead] call creates fresh keys. Called when the
     * existing keys are unusable; anything encrypted with them is lost.
     */
    fun reset()
}
