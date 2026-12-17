package com.rova.core.location.device

import android.content.Context
import android.content.pm.PackageManager
import android.location.LocationManager
import androidx.core.content.ContextCompat
import androidx.core.location.LocationManagerCompat
import com.rova.core.location.LocationPermissions
import dagger.hilt.android.qualifiers.ApplicationContext
import javax.inject.Inject

/** The foreground location grant currently held by the app. */
enum class LocationGrant { NONE, APPROXIMATE, PRECISE }

/** Reads permission and device settings. Implementation detail of :core:location; swapped in tests. */
interface LocationAccess {
    fun grant(): LocationGrant

    /** False when the user switched location services off for the whole device. */
    fun servicesEnabled(): Boolean
}

class AndroidLocationAccess @Inject constructor(
    @ApplicationContext private val context: Context,
) : LocationAccess {
    override fun grant(): LocationGrant = when {
        isGranted(LocationPermissions.FINE) -> LocationGrant.PRECISE
        isGranted(LocationPermissions.COARSE) -> LocationGrant.APPROXIMATE
        else -> LocationGrant.NONE
    }

    override fun servicesEnabled(): Boolean {
        val manager = context.getSystemService(LocationManager::class.java) ?: return false
        return LocationManagerCompat.isLocationEnabled(manager)
    }

    private fun isGranted(permission: String): Boolean =
        ContextCompat.checkSelfPermission(context, permission) == PackageManager.PERMISSION_GRANTED
}
