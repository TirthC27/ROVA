package com.rova.core.ui
import org.junit.Assert.assertEquals
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
@RunWith(RobolectricTestRunner::class)
class DestinationImageTest {
    private val commons = "https://upload.wikimedia.org/wikipedia/commons/a/ab/Palolem_Beach.jpg"
    private val bundled = setOf("Palolem_Beach.jpg", "CREDITS.txt")
    @Test fun bundledCommonsFileUsesTheAsset() =
        assertEquals("file:///android_asset/nearby/Palolem_Beach.jpg", bundledDestinationImage(commons, "https://thumb", bundled))
    @Test fun unbundledFileUsesTheThumbnail() =
        assertEquals("https://thumb", bundledDestinationImage(commons, "https://thumb", emptySet()))
    @Test fun withoutThumbnailUsesTheOriginal() =
        assertEquals(commons, bundledDestinationImage(commons, null, emptySet()))
    @Test fun sameNameOnAnotherHostIsNotBundled() =
        assertEquals("https://thumb", bundledDestinationImage("https://example.org/wikipedia/commons/a/ab/Palolem_Beach.jpg", "https://thumb", bundled))
    @Test fun commonsPathIsRequired() =
        assertEquals("https://thumb", bundledDestinationImage("https://upload.wikimedia.org/other/Palolem_Beach.jpg", "https://thumb", bundled))
    @Test fun creditsFileIsNeverAnImage() =
        assertEquals("https://thumb", bundledDestinationImage("https://upload.wikimedia.org/wikipedia/commons/CREDITS.txt", "https://thumb", bundled))
}
