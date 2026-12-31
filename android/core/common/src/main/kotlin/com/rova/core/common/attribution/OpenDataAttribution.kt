package com.rova.core.common.attribution

import com.rova.core.model.Attribution

/**
 * OpenStreetMap / ODbL attribution links and the ROVA open-data publication entry (B-31).
 *
 * ODbL 1.0 §4.3 and the OSMF attribution guidelines require "© OpenStreetMap contributors" wherever
 * OSM-derived data is shown, with a way to learn that the data is available under the ODbL (the
 * OSM copyright page). Display strings live in resources; only URLs and matching rules live here.
 */
object OpenDataAttribution {
    const val OSM_COPYRIGHT_URL: String = "https://www.openstreetmap.org/copyright"
    const val ODBL_URL: String = "https://opendatacommons.org/licenses/odbl/"
    const val TIMEZONE_BOUNDARY_BUILDER_URL: String = "https://github.com/evansiroky/timezone-boundary-builder"

    /** The OSMF-required credit wording. Kept verbatim in every language, like the string resources that contain it. */
    const val OSM_CREDIT: String = "© OpenStreetMap contributors"

    /**
     * Public URL of ROVA's OpenStreetMap-derived venue database (ODbL §4.6 share-alike offer).
     *
     * Single source of truth. Empty until github.com/TirthC27/ROVA-OpenData is actually published;
     * while empty the app says "Publication pending" instead of linking to an unpublished location.
     */
    const val ROVA_OPEN_DATA_URL: String = ""

    /** [ROVA_OPEN_DATA_URL] when it is a usable web URL, otherwise null ("Publication pending"). */
    fun openDataUrl(configured: String = ROVA_OPEN_DATA_URL): String? = webUrlOrNull(configured)

    /** True when an attribution string or source name credits OpenStreetMap. */
    fun mentionsOpenStreetMap(text: String?): Boolean =
        text != null && text.contains("OpenStreetMap", ignoreCase = true)

    fun isOpenStreetMap(attribution: Attribution): Boolean =
        mentionsOpenStreetMap(attribution.sourceName) || mentionsOpenStreetMap(attribution.text)

    /**
     * Where tapping a server-provided attribution goes. OpenStreetMap data always opens the OSM
     * copyright page (OSMF guideline); other sources open their `attribution_url` (contract 0.6.0),
     * then their licence, then their source page. Only http(s) URLs are returned, so server data
     * cannot launch other intent schemes.
     */
    fun linkFor(attribution: Attribution): String? =
        if (isOpenStreetMap(attribution)) OSM_COPYRIGHT_URL
        else webUrlOrNull(attribution.attributionUrl) ?: webUrlOrNull(attribution.licenseUrl) ?: webUrlOrNull(attribution.sourceUrl)

    /**
     * Display text for a server-provided attribution: the required `text` (or the source name when
     * the server sent none), followed by the licence name unless the text already contains it.
     * OpenStreetMap data always carries [OSM_CREDIT], even if the server text omits it.
     */
    fun creditText(attribution: Attribution): String {
        var text = attribution.text.trim().ifEmpty { attribution.sourceName.trim() }
        if (isOpenStreetMap(attribution) && !text.contains("OpenStreetMap contributors", ignoreCase = true)) {
            text = if (text.isEmpty() || text.equals("OpenStreetMap", ignoreCase = true)) OSM_CREDIT else "$text · $OSM_CREDIT"
        }
        val licence = attribution.licenseName.trim()
        return if (licence.isEmpty() || text.contains(licence, ignoreCase = true)) text else "$text · $licence"
    }

    /**
     * The credit lines for a list of attributions (a response's `attributions`, a destination's
     * provenance plus its `attributions`), in order: every OpenStreetMap entry collapses into the
     * first one, other sources are de-duplicated by their [creditText].
     */
    fun distinctCredits(attributions: List<Attribution>): List<Attribution> {
        var osmSeen = false
        val texts = mutableSetOf<String>()
        return attributions.filter { attribution ->
            if (isOpenStreetMap(attribution)) {
                val first = !osmSeen
                osmSeen = true
                first
            } else {
                texts.add(creditText(attribution).lowercase())
            }
        }
    }

    /** The ODbL 4.3 notice (`license_notice`) of the first attribution that has one, or null. */
    fun licenceNotice(attributions: List<Attribution>): String? =
        attributions.firstNotNullOfOrNull { it.licenseNotice?.trim()?.takeIf(String::isNotEmpty) }

    /**
     * Where ROVA offers its OpenStreetMap-derived database, from the server (`database_url`); null
     * while unpublished or not an http(s) URL. The settings screen keeps using [ROVA_OPEN_DATA_URL].
     */
    fun databaseUrl(attributions: List<Attribution>): String? =
        attributions.firstNotNullOfOrNull { webUrlOrNull(it.databaseUrl) }

    internal fun webUrlOrNull(url: String?): String? {
        val value = url?.trim().orEmpty()
        return value.takeIf { it.startsWith("https://", ignoreCase = true) || it.startsWith("http://", ignoreCase = true) }
    }
}
