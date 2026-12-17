package com.rova.core.database

import androidx.room.TypeConverter
import java.time.Instant

/** Timestamps are stored as UTC epoch milliseconds (sub-millisecond precision is dropped). */
internal object InstantConverters {
    @TypeConverter
    @JvmStatic
    fun toEpochMillis(instant: Instant?): Long? = instant?.toEpochMilli()

    @TypeConverter
    @JvmStatic
    fun fromEpochMillis(epochMillis: Long?): Instant? = epochMillis?.let(Instant::ofEpochMilli)
}
