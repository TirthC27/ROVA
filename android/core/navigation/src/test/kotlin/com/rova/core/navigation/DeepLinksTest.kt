package com.rova.core.navigation

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class DeepLinksTest {

    private val id = "3f1c2a9e-1b2c-4d5e-8f90-123456789abc"

    @Test
    fun `accepts every link in the backend notification allow-list`() {
        assertEquals(DestinationRoute(id), DeepLinks.parse("rova://destinations/$id"))
        assertEquals(QuietNearbyRoute, DeepLinks.parse("rova://quiet-nearby"))
        assertEquals(NotificationsRoute, DeepLinks.parse("rova://notifications"))
        assertEquals(PlusPlansRoute, DeepLinks.parse("rova://plus"))
        assertEquals(CreatorDashboardRoute, DeepLinks.parse("rova://creator"))
        assertEquals(OfflineRegionRoute(id), DeepLinks.parse("rova://maps/regions/$id"))
        assertEquals(LocalAwarenessDetailRoute(id), DeepLinks.parse("rova://local-awareness/$id"))
        assertEquals(CommunityFootprintDetailRoute(id), DeepLinks.parse("rova://footprints/$id"))
    }

    @Test
    fun `rejects unknown hosts schemes and malformed ids`() {
        assertNull(DeepLinks.parse(null))
        assertNull(DeepLinks.parse(""))
        assertNull(DeepLinks.parse("https://example.com/destinations/1"))
        assertNull(DeepLinks.parse("ROVA://destinations/1"))
        assertNull(DeepLinks.parse("javascript:alert(1)"))
        assertNull(DeepLinks.parse("rova://unknown/1"))
        assertNull(DeepLinks.parse("rova://destinations/"))
        assertNull(DeepLinks.parse("rova://destinations/a/b"))
        assertNull(DeepLinks.parse("rova://destinations/..%2F..%2Fetc"))
        assertNull(DeepLinks.parse("rova://destinations/1?redirect=https://evil"))
        assertNull(DeepLinks.parse("rova://destinations/1#frag"))
        assertNull(DeepLinks.parse("rova://user@destinations/1"))
        assertNull(DeepLinks.parse("rova://destinations:8080/1"))
        assertNull(DeepLinks.parse("rova://notifications/extra"))
        assertNull(DeepLinks.parse("rova://creator/dashboard"))
        assertNull(DeepLinks.parse("rova://maps/regions"))
        assertNull(DeepLinks.parse("rova://maps/other/$id"))
        assertNull(DeepLinks.parse("rova://destinations/" + "a".repeat(65)))
    }

    @Test
    fun `old android-only forms are no longer accepted`() {
        assertNull(DeepLinks.parse("rova://destination/$id"))
        assertNull(DeepLinks.parse("rova://crowd-insights/$id"))
        assertNull(DeepLinks.parse("rova://offline-maps"))
    }
}
