package com.rova.app.di
import coil3.ColorImage
import coil3.memory.MemoryCache
import com.rova.core.session.SessionEndReason
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Test
class OwnerMediaModuleTest {
    @Test fun everySessionEndClearsTheMemoryCache() = runTest {
        val cache = MemoryCache.Builder().maxSizeBytes(1024L * 1024).build()
        val cleanup = OwnerMediaCleanup { cache }
        SessionEndReason.entries.forEach { reason ->
            cache[MemoryCache.Key("owner-media:a1:p1")] = MemoryCache.Value(ColorImage(size = 100))
            cache[MemoryCache.Key("https://example.org/photo.jpg")] = MemoryCache.Value(ColorImage(size = 100))
            assertEquals(2, cache.keys.size)
            cleanup.onSessionEnded(reason)
            assertEquals("after $reason", 0, cache.keys.size)
            assertEquals(0L, cache.size)
        }
    }
    @Test fun noImageLoaderCacheIsHarmless() = runTest {
        OwnerMediaCleanup { null }.onSessionEnded(SessionEndReason.LOGOUT)
    }
}
