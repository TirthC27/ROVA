package com.rova.core.database.cache

import org.junit.Assert.assertEquals
import org.junit.Test

class CacheKeyTest {
    @Test
    fun valueJoinsPrefixAndParts() {
        assertEquals("explore/area/3f2a-11", CacheKey.of("explore", "area", "3f2a-11").value)
        assertEquals("destination/abc", CacheKey("destination", "abc").value)
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsCoordinateLikeIds() {
        CacheKey.of("quiet-nearby", "15.29930", "74.12400")
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsNegativeCoordinateLikeIds() {
        CacheKey("explore", "near=-33.8688,151.2093")
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsInvalidPrefix() {
        CacheKey("Explore/Area", "x")
    }

    @Test(expected = IllegalArgumentException::class)
    fun rejectsEmptyId() {
        CacheKey("explore", "")
    }
}
