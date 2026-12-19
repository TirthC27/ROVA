package com.rova.feature.footprints

import com.rova.core.model.Photo
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class FootprintPhotoTest {
    private val cover = Photo("https://example.org/coast.jpg", 960, 640, null, null, "Coast")

    @Test fun missingAttributionDoesNotUseAltTextOrLicenceAlone() {
        assertNull(cover.footprintCredit())
        assertNull(cover.copy(attribution = "  ", license = "CC BY-SA 4.0").footprintCredit())
    }

    @Test fun personalAndCommunityCardsKeepTheCompleteSourceCredit() {
        val source = "A photographer / CC BY-SA 4.0 / Wikimedia Commons"
        assertEquals(source, cover.copy(attribution = source).footprintCredit())
    }
}
