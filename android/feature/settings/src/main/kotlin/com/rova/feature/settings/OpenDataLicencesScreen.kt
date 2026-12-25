package com.rova.feature.settings

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.unit.dp
import com.rova.core.common.attribution.OpenDataAttribution
import com.rova.core.designsystem.component.RovaBackground
import com.rova.core.designsystem.component.RovaCreditLink
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.theme.RovaTheme

internal const val OPEN_DATA_PUBLICATION_TAG = "open-data-publication"

/**
 * "Open data & licences" (B-31): the ODbL notice for OpenStreetMap-derived venue and map data,
 * where ROVA publishes its derived venue database, and the other data credits.
 *
 * [openDataUrl] is [OpenDataAttribution.ROVA_OPEN_DATA_URL] when published; null shows
 * "Publication pending" rather than an unpublished link.
 */
@Composable
internal fun OpenDataLicencesScreen(
    onBack: () -> Unit,
    openDataUrl: String? = OpenDataAttribution.openDataUrl(),
) {
    val spacing = RovaTheme.spacing
    val linkLabel = stringResource(R.string.open_data_link_label)
    RovaBackground {
        Column(Modifier.fillMaxSize()) {
            RovaToolbar(title = stringResource(R.string.open_data_title).uppercase(), onBack = onBack)
            Column(
                Modifier.fillMaxSize().verticalScroll(rememberScrollState()).padding(horizontal = spacing.md),
                verticalArrangement = Arrangement.spacedBy(spacing.xs),
            ) {
                SectionLabel(stringResource(R.string.open_data_osm_section))
                Body(stringResource(R.string.open_data_osm_notice))
                Link(stringResource(R.string.open_data_osm_copyright), OpenDataAttribution.OSM_COPYRIGHT_URL, linkLabel)
                Link(stringResource(R.string.open_data_odbl), OpenDataAttribution.ODBL_URL, linkLabel)

                SectionLabel(stringResource(R.string.open_data_rova_section))
                Body(stringResource(R.string.open_data_rova_database))
                if (openDataUrl != null) {
                    Link(openDataUrl, openDataUrl, linkLabel, Modifier.testTag(OPEN_DATA_PUBLICATION_TAG))
                } else {
                    Text(
                        stringResource(R.string.open_data_publication_pending),
                        style = RovaTheme.typography.body,
                        color = RovaTheme.colors.textSecondary,
                        modifier = Modifier.testTag(OPEN_DATA_PUBLICATION_TAG),
                    )
                }

                SectionLabel(stringResource(R.string.open_data_other_section))
                Link(stringResource(R.string.open_data_timezones), OpenDataAttribution.TIMEZONE_BOUNDARY_BUILDER_URL, linkLabel)
                Body(stringResource(R.string.open_data_maps))
                Body(stringResource(R.string.open_data_photos), Modifier.padding(bottom = spacing.md))
            }
        }
    }
}

@Composable
private fun Body(text: String, modifier: Modifier = Modifier) {
    Text(text, style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary, modifier = modifier.fillMaxWidth())
}

@Composable
private fun Link(text: String, url: String, label: String, modifier: Modifier = Modifier) {
    RovaCreditLink(
        text = text,
        url = url,
        linkLabel = label,
        style = RovaTheme.typography.body,
        color = RovaTheme.colors.textAccent,
        contentPadding = androidx.compose.foundation.layout.PaddingValues(vertical = 8.dp),
        maxLines = 4,
        modifier = modifier.fillMaxWidth(),
    )
}
