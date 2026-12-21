package com.rova.core.maps.offline

import com.rova.core.maps.InstalledPackage
import java.io.File
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertTrue
import org.junit.Assume.assumeNotNull
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class LocalPlacesTest {
    @get:Rule val folder = TemporaryFolder()

    private fun places() = runBlocking {
        InstalledPackage("goa", "1", folder.root.absolutePath, "", "", null, 0, 15).localPlaces()
    }

    @Test fun rejectsTruncatedData() {
        folder.newFile("tiles.pmtiles").writeBytes(ByteArray(120))
        assertTrue(runCatching { places() }.isFailure)
    }

    @Test fun findsSouthGoaPlacesAtRealCoordinates() {
        val archive = File("../../devtools/maps/data/tiles").listFiles()?.firstOrNull {
            it.name.startsWith("south-goa-") && it.extension == "pmtiles"
        }
        assumeNotNull(archive)
        archive!!.copyTo(File(folder.root, "tiles.pmtiles"))
        val result = places()
        assertTrue(result.any { it.name.contains("Margao", true) &&
            it.point.latitude in 15.24..15.32 && it.point.longitude in 73.93..74.01 })
    }
}
