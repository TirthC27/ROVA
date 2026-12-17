package com.rova.buildlogic.brand

import com.rova.buildlogic.brand.rules.BrandAssetRules
import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.DirectoryProperty
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.Internal
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction
import java.io.File

/**
 * Fails while ROVA brand placeholders are in use (A-BRAND-01, ADR-A104). Registered by
 * :core:brand, whose `preReleaseBuild` depends on it; debug variants never run it.
 *
 * Inputs are file collections so a missing file is reported as a violation instead of a
 * Gradle validation error. The rules live in [BrandAssetRules].
 */
@CacheableTask
abstract class VerifyBrandAssetsTask : DefaultTask() {

    /** `core/brand/brand-masters.properties` (may be absent). */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val markerFile: ConfigurableFileCollection

    /** `core/brand/src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt` (may be absent). */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val geometrySource: ConfigurableFileCollection

    /** Launcher placeholder drawables that currently exist in :app. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val launcherPlaceholders: ConfigurableFileCollection

    /** Adaptive launcher icon definitions in :app. */
    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val launcherIcons: ConfigurableFileCollection

    /** Directory that messages are relative to (the Android root). Not an input. */
    @get:Internal
    abstract val displayRoot: DirectoryProperty

    @get:OutputFile
    abstract val report: RegularFileProperty

    @TaskAction
    fun verify() {
        val root = displayRoot.get().asFile
        fun display(file: File): String = file.relativeToOrSelf(root).invariantSeparatorsPath
        fun readIfFile(collection: ConfigurableFileCollection): String? =
            collection.files.firstOrNull { it.isFile }?.readText(Charsets.UTF_8)

        val inputs = BrandAssetRules.Inputs(
            markerFile = readIfFile(markerFile),
            geometrySource = readIfFile(geometrySource),
            existingLauncherPlaceholders = launcherPlaceholders.files.filter { it.isFile }.map(::display),
            launcherIconXml = launcherIcons.files.filter { it.isFile }.associate { display(it) to it.readText(Charsets.UTF_8) },
        )
        val violations = BrandAssetRules.violations(inputs)
        val reportFile = report.get().asFile
        reportFile.parentFile.mkdirs()
        if (violations.isNotEmpty()) {
            reportFile.delete()
            throw GradleException(BrandAssetRules.failureMessage(violations))
        }
        reportFile.writeText("OK: approved brand masters in use; no launcher placeholder found.\n")
    }
}
