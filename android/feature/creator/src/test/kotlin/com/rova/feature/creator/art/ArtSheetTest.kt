package com.rova.feature.creator.art

import android.graphics.Bitmap
import org.junit.Assume.assumeTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.robolectric.RobolectricTestRunner
import org.robolectric.annotation.Config
import org.robolectric.annotation.GraphicsMode
import java.io.File

/** Paints review sheets of the artwork library: ROVA_ART_SHEETS=<folder> gradlew :feature:creator:testDebugUnitTest */
@RunWith(RobolectricTestRunner::class)
@GraphicsMode(GraphicsMode.Mode.NATIVE)
@Config(sdk = [36])
class ArtSheetTest {
    private val folder = System.getenv("ROVA_ART_SHEETS")
    private val only = System.getenv("ROVA_ART_ONLY")?.split(',')

    private val symbol by lazy { symbolMask(android.graphics.BitmapFactory.decodeFile("../../core/brand/src/main/res/drawable-nodpi/rova_board_symbol.png")) }

    private fun sheet(name: String, w: Float, h: Float, px: Float = 1.2f, moods: List<Mood> = Mood.all, paint: Painter.() -> Unit) {
        assumeTrue(folder != null && (only == null || name in only))
        for (m in moods) {
            val start = System.nanoTime()
            val p = Painter(w, h, px, m, symbol)
            p.canvas.drawColor(m.paper)
            p.paint()
            println("$name ${m.name} ${(System.nanoTime() - start) / 1_000_000} ms")
            File(folder, "${name}_${m.name}.png").outputStream().use { p.bitmap.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    @Test fun land() = sheet("land", 891f, 900f) {
        if (mood.alpine) {
            range(60f, 20f, 560f, 230f, 7, Curve(0f, .35f, .14f, .55f, .30f, .74f, .42f, .98f, .55f, .80f, .70f, .62f, .85f, .40f, 1f, .22f), Cover.Snow)
            stand(Curve(0f, 330f, 300f, 380f, 891f, 470f), 0f, 700f, 40, 70f, 40f, 3, .45f)
            mist(0f, 260f, 891f, 170f, .9f, 4)
            pine(110f, 620f, 330f, 1); pine(230f, 620f, 200f, 2); pine(310f, 620f, 120f, 5); pine(370f, 620f, 60f, 6)
        } else {
            val shore = Bump { _, y -> 380f - (y - 240) * .35f }
            range(60f, 60f, 470f, 190f, 7, Curve(0f, .55f, .2f, .75f, .42f, .98f, .62f, .80f, .82f, .55f, 1f, .05f), Cover.Forest)
            ocean(0f, 250f, 891f, 620f, shore, 3, if (mood.night) 700f else Float.NaN)
            palm(120f, 620f, 330f, .15f, 3); palm(330f, 620f, 160f, -.1f, 4); palm(430f, 620f, 80f, -.1f, 4)
        }
        rock(560f, 640f, 230f, 130f, 5); rock(760f, 640f, 110f, 60f, 9)
        if (mood.night) moon(800f, 80f, 30f, if (mood.alpine) .5f else 1f) else sun(800f, 80f, 26f)
        meadow(640f, 890f, 4, { y -> .7f + (y - 640) / 300f }, { x, y -> smooth(640f, 680f, y + 20 * noise(x * .02f, 0f)) }, { x, _ -> x / 891f })
    }

    @Test fun plants() = sheet("plants", 891f, 620f) {
        daisy(90f, 90f, 60f, 1, 110f, 260f); daisy(210f, 120f, 38f, 2, 200f, 260f); daisy(270f, 90f, 20f, 3, 260f, 260f)
        lupine(350f, 270f, 230f, 1); lupine(430f, 270f, 130f, 2, .06f, .8f)
        buttercups(520f, 260f, 90f, 4)
        hibiscus(660f, 110f, 90f, 2); hibiscus(800f, 90f, 45f, 5, 30f)
        broadleaf(120f, 580f, 210f, 3); monstera(300f, 500f, -.9f, 170f, .5f)
        val d = Dice(4)
        for (i in 0..6) fern(470f, 580f, -2.6f + i * .35f, 170f, if (i < 3) -.6f else .6f, .45f + i * .04f, d)
        reeds(620f, 580f, 200f, 5); shrub(770f, 590f, 180f, 6)
    }

    @Test fun things() = sheet("things", 1000f, 760f, 1.3f) {
        backpack(170f, 330f, 300f); mug(400f, 330f, 120f, mood.night); compass(560f, 330f, 150f); map(780f, 330f, 290f)
        lantern(80f, 700f, 110f, mood.night); tote(290f, 700f, 270f); sunhat(560f, 560f, 260f); camera(560f, 710f, 200f)
        journal(790f, 520f, 210f); bottle(930f, 710f, 60f); scallop(720f, 660f, 40f, -14f); turret(780f, 690f, 90f, -20f)
    }

    @Test fun builds() = sheet("builds", 1000f, 760f, 1.3f) {
        cabin(200f, 300f, 340f); cabin(560f, 300f, 340f); cabin(560f, 300f, 340f, Lamps.Only)
        hut(200f, 620f, 340f); hut(560f, 620f, 340f); hut(560f, 620f, 340f, Lamps.Only)
        lighthouse(830f, 330f, 300f); lighthouse(830f, 690f, 300f); if (mood.night) { lighthouse(830f, 690f, 300f, Lamps.Only); beam(830f, 435f, 170f, 26f) }
        flagpole(900f, 200f, 170f); flag(903f, 34f, 84f, 54f)
    }

    @Test fun signs() = sheet("signs", 700f, 560f, 1.6f) {
        post(200f, 30f, 260f, 56f, 2); board(20f, 60f, 352f, 100f, .07f, 4, 120f, 28f)
        post(460f, 270f, 470f, 60f, 3); board(180f, 290f, 451f, 135f, .07f, 9, 290f, 37f)
        stamp(520f, 90f, 100f, -14f)
        at(20f, 470f) { }
    }

    @Test fun dog() = sheet("dog", 480f, 460f, 2f) { rock(260f, 470f, 420f, 90f, 5); retriever(290f, 415f, 390f) }

    /** Flat composites of whole scenes, for judging composition without the app around them. */
    private fun scene(name: String, px: Float = 1.15f, build: (Mood) -> Scenery) {
        assumeTrue(folder != null && (only == null || name in only))
        Mood.all.parallelStream().forEach { m ->
            val s = build(m)
            val out = Bitmap.createBitmap((s.width * px).toInt(), (s.height * px).toInt(), Bitmap.Config.ARGB_8888)
            val c = android.graphics.Canvas(out).apply { drawColor(m.paper) }
            val slow = ArrayList<Pair<Long, String>>()
            for (piece in s.pieces) {
                val start = System.nanoTime()
                val b = piece.render(px, m, symbol)
                slow += (System.nanoTime() - start) / 1_000_000 to piece.id
                val paint = android.graphics.Paint()
                if (piece.adds) paint.xfermode = android.graphics.PorterDuffXfermode(android.graphics.PorterDuff.Mode.ADD)
                c.drawBitmap(b, piece.x * px, piece.y * px, paint)
            }
            println("$name ${m.name} ${slow.sortedByDescending { it.first }.take(5)} total ${slow.sumOf { it.first }} ms")
            File(folder, "${name}_${m.name}.png").outputStream().use { out.compress(Bitmap.CompressFormat.PNG, 100, it) }
        }
    }

    @Test fun programme() = scene("programme") { programme(it) }

    @Test fun forms() {
        for (stage in FormArt.entries) {
            scene("form-${stage.name.lowercase()}") { m ->
                val head = formHeader(m, stage); val foot = formFooter(m, stage)
                // Stack both on one page the size of a phone.
                val drop = 1500f - foot.height
                Scenery("page", STAGE, 1500f, head.pieces + foot.pieces.map { f ->
                    Piece(f.id, f.x, f.y + drop, f.w, f.h, f.light, f.adds) { canvas.drawBitmap(f.render(px, m, symbol), null, android.graphics.RectF(f.x, f.y + drop, f.x + f.w, f.y + drop + f.h), null) }
                })
            }
        }
    }
}
