package com.rova.core.navigation

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DeepLinksTest {

    @Test
    fun `accepts allowlisted links`() {
        assertEquals(DestinationRoute("3f1c2a9e-1b2c-4d5e-8f90-123456789abc"), DeepLinks.parse("rova://destination/3f1c2a9e-1b2c-4d5e-8f90-123456789abc"))
        assertEquals(CrowdInsightsRoute("abc-123"), DeepLinks.parse("rova://crowd-insights/abc-123"))
        assertEquals(LocalAwarenessDetailRoute("i-1"), DeepLinks.parse("rova://local-awareness/i-1"))
        assertEquals(NotificationsRoute, DeepLinks.parse("rova://notifications"))
        assertEquals(OfflineMapsRoute, DeepLinks.parse("rova://offline-maps"))
        assertEquals(CreatorDashboardRoute, DeepLinks.parse("rova://creator/dashboard"))
        assertEquals(PlusPlansRoute, DeepLinks.parse("rova://plus"))
    }

    @Test
    fun `rejects unknown hosts schemes and malformed ids`() {
        assertNull(DeepLinks.parse(null))
        assertNull(DeepLinks.parse(""))
        assertNull(DeepLinks.parse("https://example.com/destination/1"))
        assertNull(DeepLinks.parse("javascript:alert(1)"))
        assertNull(DeepLinks.parse("rova://unknown/1"))
        assertNull(DeepLinks.parse("rova://destination/"))
        assertNull(DeepLinks.parse("rova://destination/a/b"))
        assertNull(DeepLinks.parse("rova://destination/..%2F..%2Fetc"))
        assertNull(DeepLinks.parse("rova://destination/1?redirect=https://evil"))
        assertNull(DeepLinks.parse("rova://destination/1#frag"))
        assertNull(DeepLinks.parse("rova://user@destination/1"))
        assertNull(DeepLinks.parse("rova://notifications/extra"))
        assertNull(DeepLinks.parse("rova://destination/" + "a".repeat(65)))
    }
}
