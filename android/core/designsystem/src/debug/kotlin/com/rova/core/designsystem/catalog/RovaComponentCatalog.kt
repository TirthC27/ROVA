package com.rova.core.designsystem.catalog

import androidx.annotation.StringRes
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ColumnScope
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.WindowInsets
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.automirrored.filled.ArrowForward
import androidx.compose.material.icons.filled.Home
import androidx.compose.material.icons.filled.LocationOn
import androidx.compose.material.icons.outlined.DarkMode
import androidx.compose.material.icons.outlined.Download
import androidx.compose.material.icons.outlined.Explore
import androidx.compose.material.icons.outlined.Home
import androidx.compose.material.icons.outlined.LightMode
import androidx.compose.material.icons.outlined.Mail
import androidx.compose.material.icons.outlined.PhoneAndroid
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.res.stringResource
import androidx.compose.ui.semantics.heading
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp
import com.rova.core.designsystem.R
import com.rova.core.designsystem.component.CrowdBadge
import com.rova.core.designsystem.component.PhotoUnavailable
import com.rova.core.designsystem.component.RovaAvatar
import com.rova.core.designsystem.component.RovaCard
import com.rova.core.designsystem.component.RovaChip
import com.rova.core.designsystem.component.RovaChoiceCard
import com.rova.core.designsystem.component.RovaCompactDialog
import com.rova.core.designsystem.component.RovaDemoRibbon
import com.rova.core.designsystem.component.RovaDotMatrix
import com.rova.core.designsystem.component.RovaFilterChip
import com.rova.core.designsystem.component.RovaMainHeader
import com.rova.core.designsystem.component.RovaNavigationBar
import com.rova.core.designsystem.component.RovaNavigationItem
import com.rova.core.designsystem.component.RovaNextButton
import com.rova.core.designsystem.component.RovaNotificationButton
import com.rova.core.designsystem.component.RovaOrganicImageCard
import com.rova.core.designsystem.component.RovaPillTag
import com.rova.core.designsystem.component.RovaPointsBadge
import com.rova.core.designsystem.component.RovaPrimaryButton
import com.rova.core.designsystem.component.RovaProgressDots
import com.rova.core.designsystem.component.RovaSecondaryButton
import com.rova.core.designsystem.component.RovaSectionHeader
import com.rova.core.designsystem.component.RovaSegmentOption
import com.rova.core.designsystem.component.RovaSegmentedControl
import com.rova.core.designsystem.component.RovaSkeleton
import com.rova.core.designsystem.component.RovaSkeletonCard
import com.rova.core.designsystem.component.RovaStateView
import com.rova.core.designsystem.component.RovaStatusBanner
import com.rova.core.designsystem.component.RovaTagStyle
import com.rova.core.designsystem.component.RovaToolbar
import com.rova.core.designsystem.component.RovaTopographicPattern
import com.rova.core.designsystem.component.StateViewKind
import com.rova.core.designsystem.theme.RovaColors
import com.rova.core.designsystem.theme.RovaPaletteId
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.designsystem.theme.RovaThemeTokens
import com.rova.core.designsystem.theme.TokenApproval
import com.rova.core.designsystem.theme.TokenOrigin
import com.rova.core.designsystem.theme.rememberReducedMotion
import com.rova.core.designsystem.theme.rememberRovaThemeTokens
import com.rova.core.model.Appearance
import com.rova.core.model.ConfidenceLevel
import com.rova.core.model.CrowdClassification
import com.rova.core.model.CrowdCondition
import com.rova.core.model.CrowdLevel

/**
 * DEBUG-ONLY component catalog. Shows every design-system component in all four palettes
 * (Beach/Mountain x light/dark) and labels each palette's approval status and source.
 *
 * Debug source set only, so it never ships in release. It has no dependency on
 * :core:navigation; the app shell (Lane A) may host it from its own debug source set. [brand]
 * lets the caller pass the canonical brand component from :core:brand into the header sample
 * (designsystem cannot depend on :core:brand).
 */
@Composable
fun RovaComponentCatalog(
    modifier: Modifier = Modifier,
    onBack: (() -> Unit)? = null,
    brand: (@Composable () -> Unit)? = null,
) {
    val tokens = rememberRovaThemeTokens()
    val reducedMotion = rememberReducedMotion()
    Column(modifier = modifier.fillMaxSize().background(RovaTheme.colors.background)) {
        RovaToolbar(title = stringResource(R.string.rova_catalog_title), onBack = onBack)
        LazyColumn(modifier = Modifier.fillMaxWidth().weight(1f)) {
            RovaPaletteId.entries.forEach { id ->
                item(key = id.key) {
                    CatalogPaletteTheme(id = id, tokens = tokens, reducedMotion = reducedMotion) {
                        CatalogPaletteSection(id = id, tokens = tokens, brand = brand)
                    }
                }
            }
        }
    }
}

/** Applies the palette [id] as a full [RovaTheme]. */
@Composable
internal fun CatalogPaletteTheme(
    id: RovaPaletteId,
    tokens: RovaThemeTokens = rememberRovaThemeTokens(),
    reducedMotion: Boolean = false,
    content: @Composable () -> Unit,
) {
    RovaTheme(
        visualTheme = id.visualTheme,
        appearance = if (id.dark) Appearance.DARK else Appearance.LIGHT,
        reducedMotion = reducedMotion,
        tokens = tokens,
        content = content,
    )
}

@Composable
private fun CatalogPaletteSection(id: RovaPaletteId, tokens: RovaThemeTokens, brand: (@Composable () -> Unit)?) {
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .background(RovaTheme.colors.background)
            .padding(vertical = RovaTheme.spacing.lg),
        verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.lg),
    ) {
        CatalogPaletteHeader(id = id, tokens = tokens)
        CatalogSwatches()
        CatalogControls(brand = brand)
        CatalogCards()
        CatalogNavigationAndSettings()
        CatalogStates()
    }
}

@Composable
internal fun CatalogPaletteHeader(id: RovaPaletteId, tokens: RovaThemeTokens = rememberRovaThemeTokens()) {
    val palette = tokens.palettes.getValue(id)
    Column(
        modifier = Modifier.padding(horizontal = RovaTheme.spacing.screenHorizontal),
        verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.xs),
    ) {
        Text(
            text = stringResource(id.label()),
            style = RovaTheme.typography.headline,
            color = RovaTheme.colors.textPrimary,
            modifier = Modifier.semantics { heading() },
        )
        val approved = palette.approval == TokenApproval.APPROVED
        RovaPillTag(
            text = stringResource(if (approved) R.string.rova_catalog_approved else R.string.rova_catalog_proposed),
            style = if (approved) RovaTagStyle.Accent else RovaTagStyle.Muted,
        )
        Text(
            text = stringResource(R.string.rova_catalog_source, palette.source),
            style = RovaTheme.typography.technical,
            color = RovaTheme.colors.textSecondary,
        )
        Text(
            text = stringResource(
                if (palette.origin == TokenOrigin.TOKEN_FILE) R.string.rova_catalog_origin_file else R.string.rova_catalog_origin_built_in,
            ),
            style = RovaTheme.typography.technical,
            color = RovaTheme.colors.textSecondary,
        )
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun CatalogSwatches() {
    CatalogGroup(R.string.rova_catalog_group_tokens) {
        val c = RovaTheme.colors
        val s = RovaTheme.semantic
        val roles: List<Pair<String, Color>> = listOf(
            "background" to c.background, "surface" to c.surface, "surfaceSecondary" to c.surfaceSecondary,
            "surfaceCard" to c.surfaceCard, "primary" to c.primary, "primaryStrong" to c.primaryStrong,
            "textPrimary" to c.textPrimary, "textSecondary" to c.textSecondary, "textAccent" to c.textAccent,
            "accentMuted" to c.accentMuted, "outline" to c.outline, "foliage" to c.illustrationFoliage,
            "water" to c.illustrationWater, "crowdLow" to s.crowdLow, "crowdModerate" to s.crowdModerate,
            "crowdHigh" to s.crowdHigh, "crowdUnknown" to s.crowdUnknown, "error" to s.error,
        )
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            roles.forEach { (name, color) -> Swatch(name, color, c) }
        }
    }
}

@Composable
private fun Swatch(name: String, color: Color, colors: RovaColors) {
    Column(horizontalAlignment = Alignment.CenterHorizontally, modifier = Modifier.width(72.dp)) {
        Box(
            Modifier
                .size(40.dp)
                .background(color, RovaTheme.shapes.small)
                .border(1.dp, colors.outline, RovaTheme.shapes.small),
        )
        Text(name, style = RovaTheme.typography.technical.copy(fontSize = RovaTheme.typography.labelSmall.fontSize), color = colors.textSecondary)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun CatalogControls(brand: (@Composable () -> Unit)? = null) {
    CatalogGroup(R.string.rova_catalog_group_buttons) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(12.dp), verticalArrangement = Arrangement.spacedBy(12.dp)) {
            RovaPrimaryButton(text = stringResource(R.string.rova_catalog_primary), onClick = {})
            RovaPrimaryButton(text = stringResource(R.string.rova_catalog_primary), onClick = {}, leadingIcon = Icons.Outlined.Mail)
            RovaSecondaryButton(text = stringResource(R.string.rova_catalog_secondary), onClick = {})
            RovaPrimaryButton(text = stringResource(R.string.rova_catalog_primary), onClick = {}, enabled = false)
            RovaNextButton(onClick = {}, contentDescription = stringResource(R.string.rova_catalog_next))
        }
    }
    CatalogGroup(R.string.rova_catalog_group_chips) {
        var filter by remember { mutableIntStateOf(0) }
        val filters = listOf(R.string.rova_catalog_filter_nearby, R.string.rova_catalog_filter_recent, R.string.rova_catalog_filter_discoveries)
        FlowRow(
            modifier = Modifier.selectableGroup(),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            filters.forEachIndexed { index, label ->
                RovaFilterChip(text = stringResource(label), selected = filter == index, onClick = { filter = index })
            }
        }
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            RovaChip(
                text = stringResource(R.string.rova_catalog_chip_view_on_map),
                onClick = {},
                trailingIcon = Icons.AutoMirrored.Filled.ArrowForward,
            )
            RovaPillTag(text = stringResource(R.string.rova_catalog_tag_hidden_gems), leadingIcon = Icons.Filled.LocationOn)
            RovaPillTag(text = stringResource(R.string.rova_catalog_tag_muted), style = RovaTagStyle.Muted)
            RovaPillTag(text = stringResource(R.string.rova_catalog_tag_accent), style = RovaTagStyle.Accent)
            RovaPointsBadge(points = 1)
            RovaPointsBadge(points = 10)
        }
    }
    CatalogGroup(R.string.rova_catalog_group_header, inset = false) {
        RovaMainHeader(
            brand = brand ?: { BrandSlotSample() },
            actions = {
                RovaNotificationButton(hasUnread = true, onClick = {})
                RovaAvatar(displayName = stringResource(R.string.rova_catalog_avatar_name), onClick = {})
            },
        )
        Row(
            modifier = Modifier.padding(horizontal = RovaTheme.spacing.screenHorizontal),
            horizontalArrangement = Arrangement.spacedBy(12.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            RovaNotificationButton(hasUnread = false, onClick = {})
            RovaAvatar(displayName = null)
            RovaAvatar(displayName = stringResource(R.string.rova_catalog_avatar_name), size = 40.dp)
        }
    }
}

@Composable
private fun BrandSlotSample() {
    Box(
        modifier = Modifier
            .border(1.dp, RovaTheme.colors.outline, RovaTheme.shapes.small)
            .padding(horizontal = 8.dp, vertical = 6.dp),
    ) {
        Text(stringResource(R.string.rova_catalog_brand_slot), style = RovaTheme.typography.technical, color = RovaTheme.colors.textSecondary)
    }
}

@OptIn(ExperimentalLayoutApi::class)
@Composable
internal fun CatalogCards() {
    CatalogGroup(R.string.rova_catalog_group_cards) {
        RovaOrganicImageCard(
            title = stringResource(R.string.rova_catalog_card_title),
            subtitle = stringResource(R.string.rova_catalog_card_subtitle),
            modifier = Modifier.fillMaxWidth(),
            onClick = {},
            topStart = { RovaPillTag(text = stringResource(R.string.rova_catalog_tag_hidden_gems), leadingIcon = Icons.Filled.LocationOn) },
        ) {
            // Decorative pattern instead of a photo: the catalog never shows sample photos.
            Box(Modifier.fillMaxSize().background(RovaTheme.colors.illustrationWater.copy(alpha = 0.35f))) {
                RovaTopographicPattern(Modifier.fillMaxSize(), color = RovaTheme.colors.textSecondary.copy(alpha = 0.5f))
            }
        }
        RovaOrganicImageCard(
            title = stringResource(R.string.rova_catalog_card_title),
            modifier = Modifier.fillMaxWidth(),
            minHeight = 180.dp,
        ) {
            PhotoUnavailable(Modifier.fillMaxSize())
        }
        RovaCard(modifier = Modifier.fillMaxWidth(), onClick = {}) {
            Column(Modifier.padding(RovaTheme.spacing.md), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Row(verticalAlignment = Alignment.Top) {
                    Text(
                        stringResource(R.string.rova_catalog_plain_card_title),
                        style = RovaTheme.typography.titleSmall,
                        color = RovaTheme.colors.textAccent,
                        modifier = Modifier.weight(1f),
                    )
                    RovaDotMatrix(columns = 5, rows = 3)
                }
                Text(stringResource(R.string.rova_catalog_plain_card_body), style = RovaTheme.typography.bodySmall, color = RovaTheme.colors.textPrimary)
                Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) { RovaPointsBadge(points = 1) }
            }
        }
    }
    CatalogGroup(R.string.rova_catalog_group_crowd) {
        FlowRow(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
            CrowdBadge(sampleCrowd(CrowdClassification.OBSERVED, CrowdLevel.LOW))
            CrowdBadge(sampleCrowd(CrowdClassification.OBSERVED, CrowdLevel.MODERATE))
            CrowdBadge(sampleCrowd(CrowdClassification.ESTIMATED, CrowdLevel.HIGH))
            CrowdBadge(sampleCrowd(CrowdClassification.PREDICTED, CrowdLevel.LOW))
            CrowdBadge(CrowdCondition.Unavailable)
        }
    }
    CatalogGroup(R.string.rova_catalog_group_decorations) {
        Row(horizontalArrangement = Arrangement.spacedBy(16.dp), verticalAlignment = Alignment.CenterVertically) {
            RovaDotMatrix()
            RovaDotMatrix(columns = 4, rows = 4, color = RovaTheme.colors.accentMuted)
        }
        RovaTopographicPattern(
            Modifier
                .fillMaxWidth()
                .height(96.dp)
                .background(RovaTheme.colors.surface, RovaTheme.shapes.medium),
            seed = 2,
        )
    }
}

private fun sampleCrowd(classification: CrowdClassification, level: CrowdLevel) = CrowdCondition(
    classification = classification,
    level = level,
    confidence = ConfidenceLevel.MEDIUM,
    occupancyPercent = null,
    asOf = null,
    validUntil = null,
)

@Composable
internal fun CatalogNavigationAndSettings() {
    CatalogGroup(R.string.rova_catalog_group_navigation, inset = false) {
        var tab by remember { mutableIntStateOf(1) }
        RovaNavigationBar(windowInsets = WindowInsets(0, 0, 0, 0)) {
            RovaNavigationItem(
                selected = tab == 0,
                onClick = { tab = 0 },
                icon = Icons.Outlined.Home,
                selectedIcon = Icons.Filled.Home,
                label = stringResource(R.string.rova_catalog_nav_explore),
            )
            RovaNavigationItem(
                selected = tab == 1,
                onClick = { tab = 1 },
                icon = Icons.Outlined.Explore,
                label = stringResource(R.string.rova_catalog_nav_quiet_nearby),
            )
            RovaNavigationItem(
                selected = tab == 2,
                onClick = { tab = 2 },
                icon = Icons.Outlined.Download,
                label = stringResource(R.string.rova_catalog_nav_offline),
            )
        }
    }
    CatalogGroup(R.string.rova_catalog_group_settings) {
        var beach by remember { mutableStateOf(true) }
        // Side by side as in the Settings reference; stacked (as in the setup reference) when
        // large text would otherwise break words inside half-width cards.
        val stacked = LocalDensity.current.fontScale > 1.3f
        val select: (Boolean) -> Unit = { beach = it }
        if (stacked) {
            Column(Modifier.fillMaxWidth().selectableGroup(), verticalArrangement = Arrangement.spacedBy(12.dp)) {
                CatalogThemeCard(isBeach = true, beachSelected = beach, onSelect = select, modifier = Modifier.fillMaxWidth())
                CatalogThemeCard(isBeach = false, beachSelected = beach, onSelect = select, modifier = Modifier.fillMaxWidth())
            }
        } else {
            Row(Modifier.fillMaxWidth().selectableGroup(), horizontalArrangement = Arrangement.spacedBy(12.dp)) {
                CatalogThemeCard(isBeach = true, beachSelected = beach, onSelect = select, modifier = Modifier.weight(1f))
                CatalogThemeCard(isBeach = false, beachSelected = beach, onSelect = select, modifier = Modifier.weight(1f))
            }
        }
        var appearance by remember { mutableStateOf(Appearance.LIGHT) }
        RovaSegmentedControl(
            options = listOf(
                RovaSegmentOption(Appearance.LIGHT, stringResource(R.string.rova_catalog_appearance_light), Icons.Outlined.LightMode),
                RovaSegmentOption(Appearance.DARK, stringResource(R.string.rova_catalog_appearance_dark), Icons.Outlined.DarkMode),
                RovaSegmentOption(Appearance.SYSTEM, stringResource(R.string.rova_catalog_appearance_system), Icons.Outlined.PhoneAndroid),
            ),
            selected = appearance,
            onSelect = { appearance = it },
        )
    }
    CatalogGroup(R.string.rova_catalog_group_loading) {
        RovaProgressDots(count = 3, activeIndex = 1)
        RovaSkeletonCard(Modifier.fillMaxWidth())
        RovaSkeleton(Modifier.fillMaxWidth().height(16.dp))
    }
}

@Composable
private fun CatalogThemeCard(isBeach: Boolean, beachSelected: Boolean, onSelect: (Boolean) -> Unit, modifier: Modifier) {
    RovaChoiceCard(
        title = stringResource(if (isBeach) R.string.rova_catalog_theme_beach else R.string.rova_catalog_theme_mountain),
        selected = beachSelected == isBeach,
        onClick = { onSelect(isBeach) },
        modifier = modifier,
        description = stringResource(R.string.rova_catalog_theme_description),
        media = { RovaTopographicPattern(Modifier.fillMaxSize(), seed = if (isBeach) 1 else 4) },
    )
}

@Composable
internal fun CatalogStates() {
    CatalogGroup(R.string.rova_catalog_group_states, inset = false) {
        RovaDemoRibbon(windowInsets = WindowInsets(0, 0, 0, 0))
        RovaToolbar(title = stringResource(R.string.rova_catalog_toolbar_title), onBack = {})
        RovaSectionHeader(
            text = stringResource(R.string.rova_catalog_section_header),
            trailing = { RovaChip(text = stringResource(R.string.rova_catalog_chip_view_on_map), onClick = {}) },
        )
        RovaStatusBanner(text = stringResource(R.string.rova_catalog_banner))
        val inset = Modifier.padding(horizontal = RovaTheme.spacing.screenHorizontal)
        // RovaStateView fills its area; bound the sample so it does not take the whole screen.
        Box(
            inset
                .fillMaxWidth()
                .heightIn(min = 260.dp, max = 440.dp)
                .background(RovaTheme.colors.surface, RovaTheme.shapes.medium),
        ) {
            RovaStateView(
                kind = StateViewKind.OFFLINE,
                modifier = Modifier.heightIn(min = 260.dp),
                actionLabel = stringResource(R.string.rova_catalog_primary),
                onAction = {},
            )
        }
        var showDialog by remember { mutableStateOf(false) }
        RovaSecondaryButton(
            text = stringResource(R.string.rova_catalog_dialog_show),
            onClick = { showDialog = true },
            modifier = inset,
        )
        if (showDialog) {
            RovaCompactDialog(
                title = stringResource(R.string.rova_catalog_dialog_title),
                onDismiss = { showDialog = false },
                confirmLabel = stringResource(R.string.rova_catalog_dialog_confirm),
                onConfirm = { showDialog = false },
                dismissLabel = stringResource(R.string.rova_catalog_dialog_close),
            ) {
                Text(stringResource(R.string.rova_catalog_dialog_body), style = RovaTheme.typography.body, color = RovaTheme.colors.textPrimary)
            }
        }
    }
}

/**
 * Titled group. [inset] = false lets full-width components that apply the screen inset
 * themselves (main header, toolbar, section header, banner) render at their real position.
 */
@Composable
private fun CatalogGroup(@StringRes title: Int, inset: Boolean = true, content: @Composable ColumnScope.() -> Unit) {
    val horizontal = RovaTheme.spacing.screenHorizontal
    Column(
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = if (inset) horizontal else 0.dp),
        verticalArrangement = Arrangement.spacedBy(RovaTheme.spacing.sm),
    ) {
        Text(
            text = stringResource(title),
            style = RovaTheme.typography.technical,
            color = RovaTheme.colors.textSecondary,
            modifier = Modifier
                .padding(horizontal = if (inset) 0.dp else horizontal)
                .semantics { heading() },
        )
        content()
    }
}

private fun RovaPaletteId.label(): Int = when (this) {
    RovaPaletteId.BEACH_LIGHT -> R.string.rova_catalog_palette_beach_light
    RovaPaletteId.BEACH_DARK -> R.string.rova_catalog_palette_beach_dark
    RovaPaletteId.MOUNTAIN_LIGHT -> R.string.rova_catalog_palette_mountain_light
    RovaPaletteId.MOUNTAIN_DARK -> R.string.rova_catalog_palette_mountain_dark
}
