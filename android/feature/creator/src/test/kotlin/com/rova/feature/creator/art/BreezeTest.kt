package com.rova.feature.creator.art

import org.junit.Assert.*
import org.junit.Test

class BreezeTest {
    @Test fun contactPushesAwayAndSettlesAfterRelease() {
        val brush = LeafBrush()
        brush.contact(100f, 1450f)
        repeat(15) { brush.step(1f / 60) }
        assertTrue(brush.displacement(65f, 1450f, true) < -.5f)
        assertTrue(brush.displacement(135f, 1450f, true) > .5f)
        assertEquals(0f, brush.displacement(251f, 1450f, true), 0f)
        brush.contact(163f, 1450f)
        brush.step(.04f)
        assertTrue(brush.displacement(65f, 1450f, true) < 0f)
        brush.release()
        brush.step(.033f)
        assertTrue(brush.active)
        repeat(60) { brush.step(1f / 60) }
        assertFalse(brush.active)
        assertEquals(0f, brush.displacement(135f, 1450f, true), 0f)
    }

    @Test fun meshHasFixedEdgesAndTouchIsLocalAtEveryScale() {
        for (scale in listOf(.5f, 1f, 1.5f, 2f)) for (alpine in listOf(false, true)) {
            val mesh = PieceMesh(windZones("corner-left", alpine, false, 300f, 420f),
                300f * scale, 420f * scale, 0f, 1330f * scale, scale)
            val brush = LeafBrush()
            val atRest = mesh.vertices.clone()
            mesh.update(1.3f, brush)
            val ambient = mesh.vertices.clone()
            assertFalse(atRest.contentEquals(ambient))
            brush.contact(50f, 1460f)
            brush.step(.15f)
            mesh.update(1.3f, brush)
            assertFalse(ambient.contentEquals(mesh.vertices))
            for (row in 0..mesh.rows) for (col in 0..mesh.cols) {
                val i = 2 * (row * (mesh.cols+1) + col)
                if (row == 0 || row == mesh.rows || col == 0 || col == mesh.cols) {
                    assertEquals(atRest[i], mesh.vertices[i], 0f)
                    assertEquals(atRest[i+1], mesh.vertices[i+1], 0f)
                }
                if (atRest[i] > 165f * scale) {
                    assertEquals(ambient[i], mesh.vertices[i], 0f)
                    assertEquals(ambient[i+1], mesh.vertices[i+1], 0f)
                }
            }
        }
    }

    @Test fun controlsAndTerrainNeverReceiveWind() {
        for (id in listOf("trail", "cabin", "board", "button", "sky", "rocks", "unknown")) {
            assertTrue(windZones(id, true, false, 891f, 1766f).isEmpty())
        }
        val chest = windZones("dog", false, false, 891f, 1766f).single()
        assertEquals(0f, chest.weight(732f, 1150f), 0f)
        assertEquals(0f, chest.weight(590f, 1438f), 0f)
        assertTrue(chest.weight(706f, 1320f) > 0f)
    }

    @Test fun trailBendsStayOutsideGroundMotion() {
        val bends = listOf(
            Triple(590, 940, 12), Triple(430, 975, 17), Triple(276, 1145, 39),
            Triple(540, 1275, 51), Triple(566, 1340, 58), Triple(398, 1490, 80),
        )
        for (band in 0..2) for (zone in windZones("ground$band", true, false, 891f, 1766f)) {
            for ((center, y, radius) in bends) for (x in center-radius..center+radius) {
                assertEquals(0f, zone.weight(x.toFloat(), y.toFloat()), 0f)
            }
        }
    }
}
