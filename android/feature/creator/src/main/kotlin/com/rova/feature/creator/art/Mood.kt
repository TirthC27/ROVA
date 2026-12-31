package com.rova.feature.creator.art

/** Light and surrounding colour for one theme. Every element is shaded from this, never filtered. */
internal class Mood(
    val name: String,
    val alpine: Boolean,
    val night: Boolean,
    /** The native surface the scene grows out of. */
    val paper: Int,
    /** Key light direction, x right, y down, z toward the viewer. */
    val lx: Float, val ly: Float, val lz: Float,
    val key: Int, val keyPower: Float,
    /** Light arriving from above and bounced from below. */
    val sky: Int, val skyPower: Float,
    val bounce: Int, val bouncePower: Float,
    val mist: Int,
    val shadow: Int,
    /** Foliage from deepest interior to sunlit tip. */
    val leafDeep: Int, val leafDark: Int, val leaf: Int, val leafLit: Int, val leafTip: Int,
    val pineDeep: Int, val pine: Int, val pineLit: Int,
    val rock: Int, val rockWarm: Int, val moss: Int,
    val dirt: Int, val dirtLit: Int, val dirtDark: Int,
    val accent: Int,
) {
    companion object {
        val MountainLight = Mood(
            "mountain_light", true, false, hex(0xFFFAF5EA),
            .60f, -.56f, .57f, hex(0xFFFFE9BF), .92f, hex(0xFFCFE0F2), .46f, hex(0xFFD8C98C), .17f,
            hex(0xFFFBF6EC), hex(0xFF26301C),
            hex(0xFF2C3C14), hex(0xFF4C6824), hex(0xFF7C9634), hex(0xFFB0BE4C), hex(0xFFE2DE7E),
            hex(0xFF1D301C), hex(0xFF42602E), hex(0xFF9CAB4E),
            hex(0xFF918C82), hex(0xFFB9A88B), hex(0xFF8C9440),
            hex(0xFFC09A6B), hex(0xFFE9CFA2), hex(0xFF80603C), hex(0xFF526528),
        )
        val MountainDark = Mood(
            "mountain_dark", true, true, hex(0xFF0F1A16),
            .42f, -.70f, .58f, hex(0xFFC9D6E6), .70f, hex(0xFF6C8CA4), .44f, hex(0xFF3C5140), .13f,
            hex(0xFF43606A), hex(0xFF040A09),
            hex(0xFF07120D), hex(0xFF14281B), hex(0xFF274330), hex(0xFF44654A), hex(0xFF7F9F78),
            hex(0xFF07130F), hex(0xFF17302A), hex(0xFF426154),
            hex(0xFF7A848A), hex(0xFF7F7D74), hex(0xFF4F6440),
            hex(0xFF7D7059), hex(0xFFA89A7E), hex(0xFF43382A), hex(0xFFBDEF9E),
        )
        val BeachLight = Mood(
            "beach_light", false, false, hex(0xFFFBF1EA),
            .56f, -.60f, .57f, hex(0xFFFFEBC8), .92f, hex(0xFFD3E6F0), .46f, hex(0xFFE8C99A), .19f,
            hex(0xFFFCF1EA), hex(0xFF2B2A18),
            hex(0xFF1D3A17), hex(0xFF376427), hex(0xFF5F9438), hex(0xFF9ABD4A), hex(0xFFDBE07E),
            hex(0xFF1C3818), hex(0xFF3F6A2C), hex(0xFF8CA848),
            hex(0xFF978A7E), hex(0xFFC2A78A), hex(0xFF81904A),
            hex(0xFFD6B083), hex(0xFFF3DCB4), hex(0xFF9A7046), hex(0xFFB43D16),
        )
        val BeachDark = Mood(
            "beach_dark", false, true, hex(0xFF1D1411),
            .30f, -.72f, .62f, hex(0xFFD2D4E2), .68f, hex(0xFF75819E), .42f, hex(0xFF6B4630), .20f,
            hex(0xFF3A3F55), hex(0xFF080404),
            hex(0xFF08140F), hex(0xFF15301F), hex(0xFF285032), hex(0xFF477549), hex(0xFF86AE78),
            hex(0xFF081510), hex(0xFF193729), hex(0xFF466C52),
            hex(0xFF80797C), hex(0xFF8D7767), hex(0xFF556542),
            hex(0xFF927158), hex(0xFFBE9A79), hex(0xFF4C3527), hex(0xFFFF7F5F),
        )
        val all = listOf(MountainLight, MountainDark, BeachLight, BeachDark)
        fun of(alpine: Boolean, night: Boolean) = when {
            alpine && night -> MountainDark
            alpine -> MountainLight
            night -> BeachDark
            else -> BeachLight
        }
    }
}
