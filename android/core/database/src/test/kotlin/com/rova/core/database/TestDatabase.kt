package com.rova.core.database

import androidx.room.Room
import androidx.test.core.app.ApplicationProvider
import java.time.Instant

internal fun inMemoryCacheDatabase(): RovaCacheDatabase =
    Room.inMemoryDatabaseBuilder(ApplicationProvider.getApplicationContext(), RovaCacheDatabase::class.java)
        .allowMainThreadQueries()
        .build()

/** Mutable test clock. Millisecond precision because the schema stores epoch millis. */
internal class TestClock(var now: Instant = Instant.parse("2026-12-17T10:00:00Z")) {
    fun advanceSeconds(seconds: Long) {
        now = now.plusSeconds(seconds)
    }
}
