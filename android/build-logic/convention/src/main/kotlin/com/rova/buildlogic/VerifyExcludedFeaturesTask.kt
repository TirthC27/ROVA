package com.rova.buildlogic

import org.gradle.api.DefaultTask
import org.gradle.api.GradleException
import org.gradle.api.file.ConfigurableFileCollection
import org.gradle.api.file.RegularFileProperty
import org.gradle.api.provider.ListProperty
import org.gradle.api.tasks.CacheableTask
import org.gradle.api.tasks.Input
import org.gradle.api.tasks.InputFiles
import org.gradle.api.tasks.OutputFile
import org.gradle.api.tasks.PathSensitive
import org.gradle.api.tasks.PathSensitivity
import org.gradle.api.tasks.TaskAction

/**
 * Targeted excluded-feature and brand-spelling check (KIRO_LOCAL.md "Explicit exclusions").
 *
 * This is intentionally NOT a generic grep over Kotlin/Gradle sources: generic words such as
 * "group" legitimately appear in build scripts and code. It inspects only places where an
 * excluded feature would surface as product functionality:
 *  - Gradle module paths
 *  - navigation route declarations in :core:navigation
 *  - API paths in the OpenAPI contract (canonical or Android draft)
 *  - user-facing string resources and the app manifest labels
 */
@CacheableTask
abstract class VerifyExcludedFeaturesTask : DefaultTask() {

    @get:Input
    abstract val modulePaths: ListProperty<String>

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val routeSources: ConfigurableFileCollection

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val contractFiles: ConfigurableFileCollection

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val userFacingResources: ConfigurableFileCollection

    @get:OutputFile
    abstract val report: RegularFileProperty

    @TaskAction
    fun verify() {
        val violations = mutableListOf<String>()

        modulePaths.get().forEach { path ->
            path.split(':').filter { it.isNotBlank() }.forEach { segment ->
                if (EXCLUDED_MODULE_SEGMENT.containsMatchIn(segment)) {
                    violations += "Module '$path' matches an excluded feature name."
                }
            }
        }

        routeSources.files.filter { it.isFile && it.extension == "kt" }.forEach { file ->
            ROUTE_DECLARATION.findAll(file.readText()).forEach { match ->
                val name = match.groupValues[1]
                if (EXCLUDED_ROUTE_NAME.containsMatchIn(name)) {
                    violations += "Route '$name' in ${file.name} looks like an excluded feature."
                }
            }
        }

        contractFiles.files.filter { it.isFile }.forEach { file ->
            file.readLines().forEach { line ->
                val pathKey = CONTRACT_PATH_KEY.find(line)?.groupValues?.get(1) ?: return@forEach
                if (EXCLUDED_API_SEGMENT.containsMatchIn(pathKey)) {
                    violations += "API path '$pathKey' in ${file.name} looks like an excluded feature."
                }
            }
        }

        userFacingResources.files.filter { it.isFile }.forEach { file ->
            val text = file.readText().replace(XML_COMMENT, "")
            XML_TEXT.findAll(text).map { it.groupValues[1].trim() }.filter { it.isNotEmpty() }.forEach { value ->
                EXCLUDED_COPY.forEach { (pattern, reason) ->
                    if (pattern.containsMatchIn(value)) {
                        violations += "${file.parentFile.name}/${file.name}: \"$value\" ($reason)"
                    }
                }
            }
        }

        val reportFile = report.get().asFile
        reportFile.parentFile.mkdirs()
        reportFile.writeText(
            if (violations.isEmpty()) "OK: no excluded features or brand misspellings found.\n"
            else violations.joinToString(separator = "\n", postfix = "\n"),
        )
        if (violations.isNotEmpty()) {
            throw GradleException(
                "Excluded-feature / brand check failed:\n" + violations.joinToString("\n") { " - $it" },
            )
        }
    }

    private companion object {
        val EXCLUDED_MODULE_SEGMENT = Regex(
            "(?i)(trek|trail|gpx|itinerar|experience|marketplace|booking|grouptravel|groupchat|agency|tracking|breadcrumb)",
        )
        val ROUTE_DECLARATION = Regex("""(?:object|class)\s+([A-Z]\w*)""")
        val EXCLUDED_ROUTE_NAME = Regex(
            "(Trek|Trail|Gpx|GPX|Itinerar|Experience|Booking|Marketplace|Group|Agency|Breadcrumb|Elevation|OffRoute|Tracking)",
        )
        val CONTRACT_PATH_KEY = Regex("""^\s{2}(/[A-Za-z0-9_{}/.\-]*)\s*:\s*$""")
        val EXCLUDED_API_SEGMENT = Regex(
            "(?i)/(experiences?|treks?|trails?|gpx|itinerar\\w*|groups?|agenc\\w*|breadcrumbs?|elevation\\w*|tracking|bookings?)(/|$)",
        )
        val XML_COMMENT = Regex("<!--.*?-->", RegexOption.DOT_MATCHES_ALL)
        val XML_TEXT = Regex(""">([^<>]+)<""")
        val EXCLUDED_COPY: List<Pair<Regex, String>> = listOf(
            Regex("(?i)local experiences?") to "Local Experiences is excluded",
            Regex("(?i)experience marketplace|book (an )?experience") to "experience booking is excluded",
            Regex("(?i)\\btrek") to "trekking is excluded",
            Regex("(?i)\\bgpx\\b") to "GPX import is excluded",
            Regex("(?i)itinerar") to "AI itinerary planning is excluded",
            Regex("(?i)group (travel|trip|chat|message|location)|travel group|share (your )?location with") to "group travel/location sharing is excluded",
            Regex("(?i)agency (registration|portal|sign ?up)|register (your )?agency") to "travel agency portal is excluded",
            Regex("(?i)breadcrumb|elevation profile|off-route") to "trail tooling is excluded",
            Regex("\\bRove\\b|\\bROVE\\b") to "brand must be spelled ROVA",
            Regex("\\bRova\\b") to "brand must be spelled ROVA (uppercase)",
            Regex("ROVA PLUS\\+|ROVA\\+") to "premium brand must be 'ROVA Plus'",
            Regex("(?i)\\brova travel\\b") to "product name is 'ROVA'",
            Regex("\\brova\\.") to "no decorative dot after the brand name",
            Regex("ROVA (Beach|Mountain)\\b") to "Beach/Mountain are themes, not products",
        )
    }
}
