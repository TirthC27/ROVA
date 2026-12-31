package com.rova.core.ui
import androidx.test.core.app.ApplicationProvider
import coil3.request.Options
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNotEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
@RunWith(RobolectricTestRunner::class)
class OwnerMediaKeyerTest {
    private val options = Options(ApplicationProvider.getApplicationContext())
    @Test fun keyNamesTheAccountAndTheMedia() =
        assertEquals("owner-media:a1:m1", OwnerMediaKeyer.key(OwnerMediaRef("a1", "m1"), options))
    @Test fun sameMediaForAnotherAccountHasAnotherKey() =
        assertNotEquals(OwnerMediaKeyer.key(OwnerMediaRef("a1", "m1"), options), OwnerMediaKeyer.key(OwnerMediaRef("a2", "m1"), options))
}
