package com.rova.core.maps.offline

import android.os.StatFs
import java.io.File
import java.io.IOException

/** Free-space checks for offline packages. Replaced by a fake in tests. */
fun interface StorageSpace {
    fun availableBytes(dir: File): Long
}

class StatFsStorageSpace : StorageSpace {
    override fun availableBytes(dir: File): Long {
        var probe: File? = dir
        while (probe != null && !probe.exists()) probe = probe.parentFile
        return runCatching { StatFs((probe ?: dir).path).availableBytes }.getOrDefault(0L)
    }
}

object StorageRules {
    /** Head room kept free beyond the package itself: the larger of 32 MiB and 5 % of the package. */
    fun requiredBytes(remainingBytes: Long): Long = remainingBytes + maxOf(32L * 1024 * 1024, remainingBytes / 20)
}

/** True when [error] (or a cause) is the kernel's "no space left on device". */
fun isNoSpaceLeft(error: Throwable): Boolean {
    var current: Throwable? = error
    while (current != null) {
        if (current is android.system.ErrnoException && current.errno == android.system.OsConstants.ENOSPC) return true
        if (current is IOException && current.message?.contains("ENOSPC") == true) return true
        if (current.message?.contains("No space left on device") == true) return true
        current = current.cause
    }
    return false
}
