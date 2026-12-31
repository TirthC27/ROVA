package com.rova.core.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.res.stringResource
import com.rova.core.common.attribution.OpenDataAttribution
import com.rova.core.designsystem.component.RovaCreditLink
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.Attribution

/**
 * A server-provided attribution (`provenance`, `attribution`), shown as visible text that opens the
 * source's copyright or licence page (OpenStreetMap: openstreetmap.org/copyright). B-31.
 */
@Composable
fun SourceAttributionCredit(
    attribution: Attribution,
    modifier: Modifier = Modifier,
    color: Color = RovaTheme.colors.textSecondary,
    maxLines: Int = 3,
) {
    RovaCreditLink(
        text = OpenDataAttribution.creditText(attribution),
        url = OpenDataAttribution.linkFor(attribution),
        linkLabel = stringResource(R.string.rova_ui_credit_link_label),
        color = color,
        maxLines = maxLines,
        modifier = modifier,
    )
}

/**
 * Compact venue-data credit for screens that list venues without a map (a map carries its own
 * credit). [attributions] is the server list (top-level `attributions`: contract 0.6.0 on destination
 * pages, explore and search, 0.7.0 on Quiet Nearby): when present it replaces the static "Venue data
 * © OpenStreetMap contributors" line, one line per distinct source (OpenStreetMap once, linked to its
 * copyright page). An empty list keeps the static line.
 */
@Composable
fun VenueDataCredit(
    modifier: Modifier = Modifier,
    attributions: List<Attribution> = emptyList(),
    color: Color = RovaTheme.colors.textSecondary,
) {
    val distinct = OpenDataAttribution.distinctCredits(attributions)
    if (distinct.isEmpty()) {
        RovaCreditLink(
            text = stringResource(R.string.rova_ui_venue_data_osm),
            url = OpenDataAttribution.OSM_COPYRIGHT_URL,
            linkLabel = stringResource(R.string.rova_ui_credit_link_label),
            color = color,
            maxLines = 2,
            modifier = modifier,
        )
    } else {
        Column(modifier) {
            distinct.forEach { SourceAttributionCredit(it, color = color, maxLines = 2) }
        }
    }
}

/**
 * ODbL details for a credit dialog: the server's ODbL 4.3 notice (`license_notice`) and, when the
 * server sends `database_url`, a link to ROVA's OpenStreetMap-derived database. Shows nothing when
 * neither is present. The "Open data & licences" screen keeps its own static text and
 * `ROVA_OPEN_DATA_URL` ("Publication pending" while empty).
 */
@Composable
fun OpenDataNotice(
    attributions: List<Attribution>,
    modifier: Modifier = Modifier,
    color: Color = RovaTheme.colors.textSecondary,
) {
    val notice = OpenDataAttribution.licenceNotice(attributions)
    val databaseUrl = OpenDataAttribution.databaseUrl(attributions)
    if (notice == null && databaseUrl == null) return
    Column(modifier, verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs)) {
        notice?.let { Text(it, style = RovaTheme.typography.bodySmall, color = color) }
        databaseUrl?.let { url ->
            RovaCreditLink(
                text = stringResource(R.string.rova_ui_open_data_database, url),
                url = url,
                linkLabel = stringResource(R.string.rova_ui_credit_link_label),
                color = RovaTheme.colors.textAccent,
                contentPadding = PaddingValues(vertical = RovaTheme.spacing.xs),
                maxLines = 4,
            )
        }
    }
}

/** True when [OpenDataNotice] has something to show for [attributions]. */
fun hasOpenDataNotice(attributions: List<Attribution>): Boolean =
    OpenDataAttribution.licenceNotice(attributions) != null || OpenDataAttribution.databaseUrl(attributions) != null
