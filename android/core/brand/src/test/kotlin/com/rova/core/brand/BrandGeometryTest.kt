package com.rova.core.brand

import androidx.compose.ui.graphics.vector.VectorPath
import androidx.compose.ui.unit.dp
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertThrows
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import java.io.File

/**
 * Aspect-ratio and drop-in behaviour of the geometry pipeline. The fixture is a plain
 * 300 x 100 rectangle used only to exercise the code path; it is not, and does not imitate,
 * any ROVA mark.
 */
@RunWith(RobolectricTestRunner::class)
@Config(sdk = [36])
class BrandGeometryTest {

    private val fixture = RovaBrandGeometry(
        viewportWidth = 300f,
        viewportHeight = 100f,
        paths = listOf(RovaBrandPathData("M0,0H300V100H0Z"), RovaBrandPathData("M10,10H20V20H10Z", evenOddFill = true)),
    )

    @Test
    fun imageVectorKeepsTheMasterViewportAndAspectRatio() {
        val vector = fixture.toImageVector("Fixture", defaultHeight = 24.dp)
        assertEquals(300f, vector.viewportWidth)
        assertEquals(100f, vector.viewportHeight)
        assertEquals(24.dp, vector.defaultHeight)
        assertEquals(72.dp, vector.defaultWidth)
        assertEquals(fixture.aspectRatio, vector.defaultWidth / vector.defaultHeight, 0.0001f)
        assertFalse("brand geometry is never mirrored", vector.autoMirror)
        assertEquals(2, vector.root.size)
        assertTrue(vector.root.all { it is VectorPath })
    }

    @Test
    fun aspectRatioComesFromTheViewportOnly() {
        assertEquals(3f, fixture.aspectRatio, 0.0001f)
        assertEquals(0.5f, RovaBrandGeometry(50f, 100f, fixture.paths).aspectRatio, 0.0001f)
    }

    @Test
    fun invalidMastersAreRejected() {
        assertThrows(IllegalArgumentException::class.java) { RovaBrandGeometry(0f, 100f, fixture.paths) }
        assertThrows(IllegalArgumentException::class.java) { RovaBrandGeometry(300f, 100f, emptyList()) }
        assertThrows(IllegalArgumentException::class.java) { RovaBrandGeometry(300f, 100f, listOf(RovaBrandPathData(" "))) }
    }

    @Test
    fun placeholdersAreInUseUntilTheMastersAreImported() {
        assertNull(RovaBrandPaths.symbol)
        assertNull(RovaBrandPaths.wordmark)
        assertFalse(RovaBrandPaths.hasApprovedMasters)
        assertEquals(RovaBrandDefaults.PLACEHOLDER_SYMBOL_ASPECT_RATIO, RovaBrandDefaults.symbolAspectRatio)
        assertEquals(RovaBrandDefaults.PLACEHOLDER_WORDMARK_ASPECT_RATIO, RovaBrandDefaults.wordmarkAspectRatio)
    }

    /** The marker file, the geometry file and RovaBrandPaths must agree, or the release gate lies. */
    @Test
    fun markerFileAgreesWithTheGeometrySource() {
        val marker = File("brand-masters.properties").readText()
        val geometry = File("src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt").readText()
        val approved = Regex("(?m)^approved=(\\S*)").find(marker)?.groupValues?.get(1)
        assertEquals(RovaBrandPaths.hasApprovedMasters, approved.equals("true", ignoreCase = true))
        assertEquals(!RovaBrandPaths.hasApprovedMasters, geometry.contains("BRAND_MASTER_PLACEHOLDER"))
    }
}
