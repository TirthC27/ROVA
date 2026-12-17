package com.rova.buildlogic.brand.rules

import java.io.StringReader
import java.util.Properties

/**
 * Release-gate rules for the ROVA brand masters (docs/BLOCKERS.md A-BRAND-01, ADR-A104).
 *
 * Plain JDK Kotlin on purpose: this one file is compiled into build-logic (used by the
 * `verifyBrandAssets` Gradle task) and into the :core:brand unit tests, so the tested logic is
 * exactly the logic that gates release builds. Keep it free of Gradle and Android APIs.
 */
object BrandAssetRules {
    const val MARKER_FILE_NAME: String = "brand-masters.properties"

    /** Marker line in the placeholder `RovaBrandPaths.kt`; the approved drop-in file has none. */
    const val PLACEHOLDER_SENTINEL: String = "BRAND_MASTER_PLACEHOLDER"

    /** Resource-name prefix of the neutral launcher placeholder in :app. */
    const val LAUNCHER_PLACEHOLDER_NAME: String = "ic_launcher_placeholder"

    /** Marker keys that must be non-blank once `approved=true`. */
    val REQUIRED_WHEN_APPROVED: List<String> = listOf("approvedBy", "approvedOn", "source")

    data class Inputs(
        /** Contents of `brand-masters.properties`, or null when the file does not exist. */
        val markerFile: String?,
        /** Contents of `RovaBrandPaths.kt` (the one-file geometry drop-in), or null when missing. */
        val geometrySource: String?,
        /** Launcher placeholder drawables that still exist, as display paths. */
        val existingLauncherPlaceholders: List<String>,
        /** Launcher icon XML files (adaptive icons) by display path. */
        val launcherIconXml: Map<String, String>,
    )

    /** Every reason a release build must not ship yet; empty when the brand is release-ready. */
    fun violations(inputs: Inputs): List<String> {
        val violations = mutableListOf<String>()
        val marker = inputs.markerFile
        if (marker == null) {
            violations += "$MARKER_FILE_NAME is missing. It must say approved=true for a release build."
        } else {
            val properties = Properties().apply { load(StringReader(marker)) }
            val approved = properties.getProperty("approved")?.trim()
            when {
                approved.isNullOrEmpty() ->
                    violations += "$MARKER_FILE_NAME has no 'approved' value."
                !approved.equals("true", ignoreCase = true) ->
                    violations += "$MARKER_FILE_NAME says approved=$approved: the owner-approved ROVA symbol and " +
                        "wordmark masters have not been imported."
                else -> REQUIRED_WHEN_APPROVED
                    .filter { properties.getProperty(it).isNullOrBlank() }
                    .forEach { violations += "$MARKER_FILE_NAME says approved=true but '$it' is blank." }
            }
        }
        val geometry = inputs.geometrySource
        when {
            geometry == null ->
                violations += "RovaBrandPaths.kt (the brand geometry source) is missing."
            geometry.contains(PLACEHOLDER_SENTINEL) ->
                violations += "RovaBrandPaths.kt still carries the $PLACEHOLDER_SENTINEL marker, so every brand " +
                    "component renders the \"BRAND ASSET PENDING\" placeholder."
        }
        inputs.existingLauncherPlaceholders.sorted().forEach { path ->
            violations += "Launcher placeholder $path is still present. Replace it with an icon derived from " +
                "the approved symbol."
        }
        inputs.launcherIconXml.toSortedMap().forEach { (path, xml) ->
            if (xml.contains(LAUNCHER_PLACEHOLDER_NAME)) {
                violations += "$path still references the launcher placeholder ($LAUNCHER_PLACEHOLDER_NAME)."
            }
        }
        return violations
    }

    /** Message for the failed Gradle task: what is wrong, why it matters and how to fix it. */
    fun failureMessage(violations: List<String>): String = buildString {
        appendLine("ROVA brand release check failed (docs/BLOCKERS.md A-BRAND-01).")
        appendLine("Release builds need the owner-approved brand masters, but placeholders are still in use:")
        violations.forEach { appendLine("  - $it") }
        appendLine("Debug builds are not affected by this check.")
        append(
            "To fix: replace android/core/brand/src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt with the " +
                "approved geometry, replace the launcher placeholder, set approved=true plus approvedBy, approvedOn " +
                "and source in android/core/brand/$MARKER_FILE_NAME, and record the masters in " +
                "docs/android/BRAND_PROVENANCE.md.",
        )
    }
}
