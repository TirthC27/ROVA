package com.rova.core.ui

import org.junit.Assert.*
import org.junit.Test

class StickerRegistryTest {
    @Test fun collectionIsCompleteAndOffline() {
        val all = StickerRegistry.all
        assertEquals(40, all.size)
        assertEquals(40, all.map { it.id }.distinct().size)
        assertEquals(List(5) { 8 }, StickerRegistry.groups.values.map { it.size })
        assertEquals(80, all.flatMap { listOf(it.mountain, it.beach) }.distinct().size)
        all.forEach { assertSame(it, StickerRegistry.resolve(it.id, "bus")) }
    }

    @Test fun legacyAndUnknownStickersHaveSafeDefaults() {
        assertEquals("bus", StickerRegistry.resolve(null, "bus").id)
        assertEquals("footprints", StickerRegistry.resolve("removed", "bus").id)
    }
}
