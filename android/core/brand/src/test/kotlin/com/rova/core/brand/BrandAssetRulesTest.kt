package com.rova.core.brand

import com.rova.buildlogic.brand.rules.BrandAssetRules
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import java.io.File

/**
 * Release-check logic of `verifyBrandAssets` (ADR-A104). [BrandAssetRules] is the same source
 * file that build-logic compiles into the Gradle task.
 */
class BrandAssetRulesTest {

    private val approvedMarker = """
        approved=true
        approvedBy=Owner
        approvedOn=2027-01-10
        source=rova-symbol-v1.svg, rova-wordmark-option10-v1.svg
    """.trimIndent()

    private val approvedGeometry = "object RovaBrandPaths { val symbol = RovaBrandGeometry(1f, 1f, listOf()) }"

    private val releaseReady = BrandAssetRules.Inputs(
        markerFile = approvedMarker,
        geometrySource = approvedGeometry,
        existingLauncherPlaceholders = emptyList(),
        launcherIconXml = mapOf("app/src/main/res/mipmap-anydpi/ic_launcher.xml" to "<foreground android:drawable=\"@drawable/ic_launcher_foreground\" />"),
    )

    @Test
    fun releaseReadyInputsPass() {
        assertEquals(emptyList<String>(), BrandAssetRules.violations(releaseReady))
    }

    @Test
    fun theRepositoryAsCommittedFailsTheReleaseCheck() {
        val launcherRes = File("../../app/src/main/res")
        val placeholder = File(launcherRes, "drawable/ic_launcher_placeholder_foreground.xml")
        val icon = File(launcherRes, "mipmap-anydpi/ic_launcher.xml")
        val inputs = BrandAssetRules.Inputs(
            markerFile = File(BrandAssetRules.MARKER_FILE_NAME).readText(),
            geometrySource = File("src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt").readText(),
            existingLauncherPlaceholders = listOfNotNull(placeholder.takeIf { it.isFile }?.name),
            launcherIconXml = if (icon.isFile) mapOf(icon.name to icon.readText()) else emptyMap(),
        )
        val violations = BrandAssetRules.violations(inputs)
        assertTrue(violations.joinToString("\n"), violations.any { it.contains("approved=false") })
        assertTrue(violations.joinToString("\n"), violations.any { it.contains(BrandAssetRules.PLACEHOLDER_SENTINEL) })
        assertTrue(violations.joinToString("\n"), violations.any { it.contains("ic_launcher_placeholder_foreground.xml") })
        assertTrue(violations.joinToString("\n"), violations.any { it.contains("references the launcher placeholder") })
    }

    @Test
    fun missingMarkerFileFails() {
        val violations = BrandAssetRules.violations(releaseReady.copy(markerFile = null))
        assertEquals(1, violations.size)
        assertTrue(violations.single().contains("missing"))
    }

    @Test
    fun approvalWithoutProvenanceFails() {
        val violations = BrandAssetRules.violations(releaseReady.copy(markerFile = "approved=true\napprovedBy=Owner\n"))
        assertEquals(listOf("approvedOn", "source"), violations.map { it.substringAfter("but '").substringBefore("'") })
    }

    @Test
    fun approvalValueIsCaseInsensitiveAndAnythingElseFails() {
        assertEquals(emptyList<String>(), BrandAssetRules.violations(releaseReady.copy(markerFile = approvedMarker.replace("approved=true", "approved=TRUE"))))
        listOf("approved=false", "approved=yes", "approved=").forEach { line ->
            val violations = BrandAssetRules.violations(releaseReady.copy(markerFile = approvedMarker.replace("approved=true", line)))
            assertEquals(line, 1, violations.size)
        }
    }

    @Test
    fun placeholderGeometryFailsEvenWhenTheMarkerSaysApproved() {
        val violations = BrandAssetRules.violations(
            releaseReady.copy(geometrySource = "// ${BrandAssetRules.PLACEHOLDER_SENTINEL}\nobject RovaBrandPaths"),
        )
        assertEquals(1, violations.size)
        assertTrue(violations.single().contains("BRAND ASSET PENDING"))
    }

    @Test
    fun missingGeometrySourceFails() {
        assertEquals(1, BrandAssetRules.violations(releaseReady.copy(geometrySource = null)).size)
    }

    @Test
    fun launcherPlaceholderFileOrReferenceFails() {
        val withFile = BrandAssetRules.violations(
            releaseReady.copy(existingLauncherPlaceholders = listOf("app/src/main/res/drawable/ic_launcher_placeholder_foreground.xml")),
        )
        assertEquals(1, withFile.size)
        val withReference = BrandAssetRules.violations(
            releaseReady.copy(
                launcherIconXml = mapOf("app/src/main/res/mipmap-anydpi/ic_launcher.xml" to "@drawable/ic_launcher_placeholder_foreground"),
            ),
        )
        assertEquals(1, withReference.size)
    }

    @Test
    fun failureMessageExplainsTheBlockerAndTheFix() {
        val message = BrandAssetRules.failureMessage(listOf("first problem", "second problem"))
        assertTrue(message.contains("A-BRAND-01"))
        assertTrue(message.contains("  - first problem"))
        assertTrue(message.contains("  - second problem"))
        assertTrue(message.contains("Debug builds are not affected"))
        assertTrue(message.contains("BRAND_PROVENANCE.md"))
    }
}
