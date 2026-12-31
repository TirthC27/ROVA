package com.rova.core.common.attribution

import com.rova.core.model.Attribution
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test

class OpenDataAttributionTest {

    // Matches backend OSM_SOURCE (osm_ingestion.py): the copyright page is not in the contract.
    private val osm = Attribution(
        sourceName = "OpenStreetMap",
        licenseName = "ODbL 1.0",
        licenseUrl = "https://opendatacommons.org/licenses/odbl/1-0/",
        text = "© OpenStreetMap contributors",
        sourceUrl = null,
    )
    private val wikidata = Attribution("Wikidata", "CC0 1.0", "https://creativecommons.org/publicdomain/zero/1.0/", "Data: Wikidata", "https://www.wikidata.org/wiki/Q1")

    @Test
    fun `open data URL is pending while the constant is empty`() {
        assertEquals("", OpenDataAttribution.ROVA_OPEN_DATA_URL)
        assertNull(OpenDataAttribution.openDataUrl())
        assertNull(OpenDataAttribution.openDataUrl("  "))
        assertNull(OpenDataAttribution.openDataUrl("github.com/TirthC27/ROVA-OpenData"))
        assertEquals("https://github.com/TirthC27/ROVA-OpenData", OpenDataAttribution.openDataUrl("https://github.com/TirthC27/ROVA-OpenData"))
    }

    @Test
    fun `OpenStreetMap provenance links to the OSM copyright page`() {
        assertTrue(OpenDataAttribution.isOpenStreetMap(osm))
        assertEquals("https://www.openstreetmap.org/copyright", OpenDataAttribution.linkFor(osm))
        assertEquals("© OpenStreetMap contributors · ODbL 1.0", OpenDataAttribution.creditText(osm))
    }

    @Test
    fun `other sources link to their licence, then their source page, http only`() {
        assertFalse(OpenDataAttribution.isOpenStreetMap(wikidata))
        assertEquals(wikidata.licenseUrl, OpenDataAttribution.linkFor(wikidata))
        assertEquals(wikidata.sourceUrl, OpenDataAttribution.linkFor(wikidata.copy(licenseUrl = null)))
        assertNull(OpenDataAttribution.linkFor(wikidata.copy(licenseUrl = "javascript:alert(1)", sourceUrl = "intent://x")))
    }

    @Test
    fun `credit text falls back to the source name and does not repeat the licence`() {
        assertEquals("Wikidata · CC0 1.0", OpenDataAttribution.creditText(wikidata.copy(text = " ")))
        assertEquals("Data: Wikidata, CC0 1.0", OpenDataAttribution.creditText(wikidata.copy(text = "Data: Wikidata, CC0 1.0")))
        assertEquals("© OpenStreetMap contributors", OpenDataAttribution.creditText(osm.copy(licenseName = "")))
    }

    @Test
    fun `OpenStreetMap mentions are matched case-insensitively`() {
        assertTrue(OpenDataAttribution.mentionsOpenStreetMap("Protomaps © OpenStreetMap contributors"))
        assertTrue(OpenDataAttribution.mentionsOpenStreetMap("© openstreetmap"))
        assertFalse(OpenDataAttribution.mentionsOpenStreetMap("© MapTiler"))
        assertFalse(OpenDataAttribution.mentionsOpenStreetMap(null))
    }

    @Test
    fun `server attribution_url is preferred for other sources, OSM always opens the copyright page`() {
        val withPage = wikidata.copy(attributionUrl = "https://www.wikidata.org/wiki/Wikidata:Licensing")
        assertEquals("https://www.wikidata.org/wiki/Wikidata:Licensing", OpenDataAttribution.linkFor(withPage))
        assertEquals(wikidata.licenseUrl, OpenDataAttribution.linkFor(wikidata.copy(attributionUrl = "intent://x")))
        assertEquals(OpenDataAttribution.OSM_COPYRIGHT_URL, OpenDataAttribution.linkFor(osm.copy(attributionUrl = "https://example.org/")))
    }

    @Test
    fun `OpenStreetMap credits always name the contributors`() {
        assertEquals("© OpenStreetMap contributors · ODbL 1.0", OpenDataAttribution.creditText(osm.copy(text = "OpenStreetMap")))
        assertEquals("© OpenStreetMap contributors · ODbL 1.0", OpenDataAttribution.creditText(osm.copy(text = "")))
        assertEquals("Venue data · © OpenStreetMap contributors · ODbL 1.0", OpenDataAttribution.creditText(osm.copy(text = "Venue data")))
    }

    @Test
    fun `distinct credits list OpenStreetMap once and keep the order`() {
        val osmVariant = osm.copy(text = "Contains OpenStreetMap data", licenseNotice = "notice")
        val credits = OpenDataAttribution.distinctCredits(listOf(wikidata, osm, osmVariant, wikidata.copy(sourceUrl = null), osm))
        assertEquals(listOf(wikidata, osm), credits)
        assertEquals(emptyList<Attribution>(), OpenDataAttribution.distinctCredits(emptyList()))
    }

    @Test
    fun `licence notice and database URL come from the first attribution that has them`() {
        assertNull(OpenDataAttribution.licenceNotice(listOf(osm, wikidata)))
        assertNull(OpenDataAttribution.databaseUrl(listOf(osm, wikidata)))
        val list = listOf(wikidata, osm.copy(licenseNotice = "  ", databaseUrl = "ftp://x"), osm.copy(licenseNotice = "ODbL notice", databaseUrl = "https://github.com/TirthC27/ROVA-OpenData"))
        assertEquals("ODbL notice", OpenDataAttribution.licenceNotice(list))
        assertEquals("https://github.com/TirthC27/ROVA-OpenData", OpenDataAttribution.databaseUrl(list))
        // The settings screen keeps the constant: server data does not change it.
        assertNull(OpenDataAttribution.openDataUrl())
    }
}
