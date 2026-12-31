package com.rova.core.designsystem.component

import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.aspectRatio
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.Alignment
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.*
import androidx.compose.ui.graphics.drawscope.clipRect
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.res.painterResource
import com.rova.core.designsystem.R
import com.rova.core.designsystem.theme.RovaTheme
import com.rova.core.model.VisualTheme

enum class PostArt(val mountain: Int, val beach: Int) {
    CREATOR_APPLICATION_HEADER(R.drawable.approved_mountain_creator_application_header, R.drawable.approved_beach_creator_application_header),
    CREATOR_HERO_LANDSCAPE(R.drawable.approved_mountain_creator_hero_landscape, R.drawable.approved_beach_creator_hero_landscape),
    CREATOR_JOURNEY_LANDSCAPE(R.drawable.approved_mountain_creator_journey_landscape, R.drawable.approved_beach_creator_journey_landscape),
    CREATOR_PANEL_CORNER_MOTIF(R.drawable.approved_mountain_creator_panel_corner_motif, R.drawable.approved_beach_creator_panel_corner_motif),
    FORM_NEGATIVE_SPACE_ART(R.drawable.approved_mountain_form_negative_space_art, R.drawable.approved_beach_form_negative_space_art),
    ADD_PHOTO_ART(R.drawable.approved_mountain_add_photo_art, R.drawable.approved_beach_add_photo_art),
    ADD_STICKER_ART(R.drawable.approved_mountain_add_sticker_art, R.drawable.approved_beach_add_sticker_art),
    DESTINATION_SIDE_ART(R.drawable.approved_mountain_destination_side_art, R.drawable.approved_beach_destination_side_art),
    FOOTPRINT_FOOTER_LANDSCAPE(R.drawable.approved_mountain_footprint_footer_landscape, R.drawable.approved_beach_footprint_footer_landscape),
    FOOTPRINT_STICKER(R.drawable.approved_mountain_footprint_sticker, R.drawable.approved_beach_footprint_sticker),
    POSTCARD_BASE(R.drawable.approved_mountain_postcard_base, R.drawable.approved_beach_postcard_base),
    POSTCARD_LANDSCAPE_CORNER(R.drawable.approved_mountain_postcard_landscape_corner, R.drawable.approved_beach_postcard_landscape_corner),
    POSTMARK_CANCELLATION_LINES(R.drawable.approved_mountain_postmark_cancellation_lines, R.drawable.approved_beach_postmark_cancellation_lines),
    REVIEW_FIELD_CORNER(R.drawable.approved_mountain_review_field_corner, R.drawable.approved_beach_review_field_corner),
    STICKER_POSTCARD_LANDSCAPE(R.drawable.approved_mountain_sticker_postcard_landscape, R.drawable.approved_beach_sticker_postcard_landscape),
}

@Composable
fun PostArtwork(art: PostArt, modifier: Modifier, description: String? = null) {
    val id = if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) art.mountain else art.beach
    val painter = painterResource(id)
    val size = painter.intrinsicSize
    Image(painter, description, modifier.aspectRatio(size.width / size.height), contentScale = ContentScale.Fit)
}

// Mask only the artwork layer. Labels and touch targets remain outside the mask.
@Composable
fun IntegratedScene(art: PostArt, modifier: Modifier, topFade: Float = 0f, bottomFade: Float = 0f,
                    opacity: Float = 1f, alignment: Alignment = Alignment.Center, scale: Float = 1f) {
    val id = if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) art.mountain else art.beach
    Image(painterResource(id), null, modifier.clipToBounds().graphicsLayer {
        compositingStrategy = CompositingStrategy.Offscreen
        alpha = opacity
    }.drawWithContent {
        drawContent()
        if (topFade > 0f) drawRect(Brush.verticalGradient(listOf(Color.Transparent, Color.White),
            endY = size.height * topFade), blendMode = BlendMode.DstIn)
        if (bottomFade > 0f) drawRect(Brush.verticalGradient(listOf(Color.White, Color.Transparent),
            startY = size.height * (1f - bottomFade)), blendMode = BlendMode.DstIn)
    }.graphicsLayer { scaleX = scale; scaleY = scale }, alignment = alignment, contentScale = ContentScale.Crop)
}

// Use the four corners of the original paper at the same density. Joining
// inside the textured centre keeps its small perforations on all four edges.
@Composable
fun PostcardPaper(modifier: Modifier) {
    val art = PostArt.POSTCARD_BASE
    val painter = painterResource(if (RovaTheme.visualTheme == VisualTheme.MOUNTAIN) art.mountain else art.beach)
    Image(painter, null, modifier.clipToBounds().graphicsLayer {
        compositingStrategy = CompositingStrategy.Offscreen
    }.drawWithContent {
        val ratio = painter.intrinsicSize.width / painter.intrinsicSize.height
        val width = maxOf(size.width * .59f, size.height * ratio * .61f)
        val extent = androidx.compose.ui.geometry.Size(width, width / ratio)
        val x = size.width / 2
        val y = size.height / 2
        for (row in 0..1) for (col in 0..1) {
            clipRect(x * col, y * row, x * (col + 1), y * (row + 1)) {
                translate((size.width - width) * col, (size.height - extent.height) * row) {
                    with(painter) { draw(extent) }
                }
            }
        }
        drawRect(Color(0x58FFF9F4), blendMode = BlendMode.SrcAtop)
    })
}
