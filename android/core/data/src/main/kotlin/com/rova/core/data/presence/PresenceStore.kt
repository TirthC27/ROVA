package com.rova.core.data.presence

import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import com.rova.core.location.geometry.GeoPoint
import com.rova.core.location.geometry.VenueShape
import com.rova.core.network.RovaJson
import com.rova.core.network.dto.GeofenceCellResponseDto
import com.rova.core.network.dto.PresenceBoundaryConfidenceDto
import com.rova.core.network.dto.PresenceBoundaryTypeDto
import kotlinx.coroutines.flow.first
import java.io.File

/** An eligible venue as cached from a grid cell. */
internal class CachedVenue(
    val id: String,
    val version: String,
    val center: GeoPoint,
    val radiusMeters: Int,
    val shape: VenueShape,
)

/**
 * State in a DataStore and one JSON file per grid cell, both under `noBackupFilesDir`, so nothing
 * here reaches a device backup.
 */
internal class PresenceStore(
    private val dataStore: DataStore<Preferences>,
    private val cellDir: File,
) {
    private val parsed = HashMap<String, List<CachedVenue>>()

    suspend fun load(): PresenceState = dataStore.data.first()[STATE]
        ?.let { runCatching { RovaJson.instance.decodeFromString(PresenceState.serializer(), it) }.getOrNull() }
        ?: PresenceState()

    suspend fun save(state: PresenceState) {
        val encoded = RovaJson.instance.encodeToString(PresenceState.serializer(), state)
        dataStore.edit { it[STATE] = encoded }
    }

    fun writeCell(cell: String, response: GeofenceCellResponseDto) {
        cellDir.mkdirs()
        file(cell).writeText(RovaJson.instance.encodeToString(GeofenceCellResponseDto.serializer(), response))
        synchronized(parsed) { parsed.remove(cell) }
    }

    fun deleteCell(cell: String) {
        file(cell).delete()
        synchronized(parsed) { parsed.remove(cell) }
    }

    /** Venues with a usable boundary; invalid geometry or unknown classification is skipped. */
    fun venues(cell: String): List<CachedVenue> = synchronized(parsed) {
        parsed.getOrPut(cell) {
            val response = runCatching {
                RovaJson.instance.decodeFromString(GeofenceCellResponseDto.serializer(), file(cell).readText())
            }.getOrNull() ?: return emptyList()
            response.venues.mapNotNull { dto ->
                if (!dto.contributionEligible ||
                    dto.boundaryType == PresenceBoundaryTypeDto.UNKNOWN ||
                    dto.boundaryConfidence == PresenceBoundaryConfidenceDto.UNKNOWN
                ) {
                    return@mapNotNull null
                }
                val center = dto.monitoring.center
                if (center.lat !in -90.0..90.0 || center.lon !in -180.0..180.0 || dto.monitoring.radiusM <= 0) return@mapNotNull null
                val shape = VenueShape.parse(dto.geometry) ?: return@mapNotNull null
                CachedVenue(dto.venueId, dto.boundaryVersion, GeoPoint(center.lat, center.lon), dto.monitoring.radiusM, shape)
            }
        }
    }

    suspend fun clear() {
        cellDir.deleteRecursively()
        synchronized(parsed) { parsed.clear() }
        dataStore.edit { it.clear() }
    }

    private fun file(cell: String) = File(cellDir, cell.replace(':', '_') + ".json")

    private companion object {
        val STATE = stringPreferencesKey("state")
    }
}
