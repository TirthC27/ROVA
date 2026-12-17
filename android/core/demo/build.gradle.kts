import groovy.json.JsonOutput
import groovy.json.JsonSlurper
import java.security.MessageDigest

plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
    alias(libs.plugins.room)
}

android {
    namespace = "com.rova.core.demo"
    androidResources {
        // Bundled PMTiles extracts are served with HTTP Range by the demo backend; keep them
        // uncompressed so they can be read with random access (ADR-A014).
        noCompress += listOf("pmtiles")
    }
}

room {
    schemaDirectory("$projectDir/schemas")
}

/**
 * Copies the real Goa PMTiles extracts, the map fonts and sprites from the gitignored
 * `android/devtools/maps/data/` folder into generated assets under `demo/maps/`, writes
 * `demo/maps/packages.json` with the real size and SHA-256 of every package, and renders the
 * online demo style (`demo/maps/style.json`) whose sources and glyphs point at the in-app demo
 * backend (`https://demo.rova.invalid/demo-assets/maps/...`). DEMO MODE ONLY (ADR-A014, ADR-A403).
 */
abstract class PrepareDemoMapAssets : DefaultTask() {
    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val regionsSpec: RegularFileProperty

    @get:InputFile
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val styleTemplate: RegularFileProperty

    /** android/devtools/maps/data. May be missing; the action then fails with instructions. */
    @get:Internal
    abstract val mapsDataDir: DirectoryProperty

    @get:InputFiles
    @get:PathSensitive(PathSensitivity.RELATIVE)
    abstract val mapsDataInputs: ConfigurableFileCollection

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun prepare() {
        val data = mapsDataDir.get().asFile
        @Suppress("UNCHECKED_CAST")
        val spec = JsonSlurper().parse(regionsSpec.get().asFile) as Map<String, Any?>
        @Suppress("UNCHECKED_CAST")
        val regions = spec["regions"] as List<Map<String, Any?>>
        val fontStacks = listOf("Noto Sans Regular", "Noto Sans Medium", "Noto Sans Italic")
        val sprites = listOf("light.json", "light.png", "light@2x.json", "light@2x.png")
        val fontsDir = File(data, "app-assets/rova-map/fonts")
        val spritesDir = File(data, "app-assets/rova-map/sprites")

        val missing = mutableListOf<String>()
        regions.forEach { r -> File(data, "tiles/${r["file"]}").takeIf { !it.isFile }?.let { missing += it.path } }
        fontStacks.forEach { s -> File(fontsDir, s).takeIf { !it.isDirectory || it.listFiles().isNullOrEmpty() }?.let { missing += it.path } }
        sprites.forEach { s -> File(spritesDir, s).takeIf { !it.isFile }?.let { missing += it.path } }
        if (missing.isNotEmpty()) {
            throw GradleException(
                buildString {
                    appendLine("Demo map data is missing (ADR-A014). The demo APK bundles real PMTiles extracts and never invents map data.")
                    missing.forEach { appendLine("  missing: $it") }
                    appendLine("Prepare it with the dev map tools in android/devtools/maps (see android/devtools/maps/README.md):")
                    appendLine("  ./devtools/maps/setup.ps1      # pmtiles CLI, fonts and sprites")
                    appendLine("  ./devtools/maps/extract.ps1    # South Goa extract")
                    regions.forEach { appendLine("  ${it["extract_command"]}   (output into devtools/maps/data/tiles/)") }
                    append("Details: docs/android/DEMO_MODE.md, section 'Offline map packages'.")
                },
            )
        }

        val out = outputDirectory.get().asFile
        val mapsOut = File(out, "demo/maps")
        mapsOut.deleteRecursively()
        File(mapsOut, "tiles").mkdirs()

        val packages = regions.map { r ->
            val source = File(data, "tiles/${r["file"]}")
            val target = File(mapsOut, "tiles/${r["file"]}")
            source.copyTo(target, overwrite = true)
            val digest = MessageDigest.getInstance("SHA-256")
            target.inputStream().use { input ->
                val buffer = ByteArray(1 shl 16)
                while (true) {
                    val n = input.read(buffer)
                    if (n < 0) break
                    digest.update(buffer, 0, n)
                }
            }
            val sha = digest.digest().joinToString("") { "%02x".format(it) }
            @Suppress("UNCHECKED_CAST")
            val bbox = (r["bbox"] as List<Number>).map { it.toDouble() }
            val boundaryFile = File(data, "boundaries/${r["region_id"]}.geojson")
            @Suppress("UNCHECKED_CAST")
            val boundaryFeature = if (boundaryFile.isFile) JsonSlurper().parse(boundaryFile) as Map<String, Any?> else null
            @Suppress("UNCHECKED_CAST")
            val boundaryProps = boundaryFeature?.get("properties") as Map<String, Any?>?
            linkedMapOf(
                "region_id" to r["region_id"],
                "package_id" to r["package_id"],
                "slug" to r["slug"],
                "name" to r["name"],
                "asset_path" to "demo/maps/tiles/${r["file"]}",
                "file_name" to r["file"],
                "size_bytes" to target.length(),
                "sha256" to sha,
                "version" to r["version"],
                "data_as_of" to spec["data_as_of"],
                "bounds" to linkedMapOf("min_lon" to bbox[0], "min_lat" to bbox[1], "max_lon" to bbox[2], "max_lat" to bbox[3]),
                "min_zoom" to r["min_zoom"],
                "max_zoom" to r["max_zoom"],
                "boundary" to boundaryFeature?.get("geometry"),
                "boundary_attribution" to boundaryProps?.let { "${it["attribution"]} (${it["license"]}, ${it["osm_id"]})" },
            )
        }
        val packagesJson = linkedMapOf(
            "_comment" to "GENERATED by :core:demo:prepareDemoMapAssets from demo-maps/regions.json and the real files. DEMO MODE ONLY.",
            "source_url" to spec["source_url"],
            "build" to spec["build"],
            "basemap_schema" to spec["basemap_schema"],
            "attribution" to spec["attribution"],
            "license_name" to spec["license_name"],
            "license_url" to spec["license_url"],
            "packages" to packages,
        )
        File(mapsOut, "packages.json").writeText(JsonOutput.prettyPrint(JsonOutput.toJson(packagesJson)), Charsets.UTF_8)

        fontStacks.forEach { stack -> File(fontsDir, stack).copyRecursively(File(mapsOut, "fonts/$stack"), overwrite = true) }
        sprites.forEach { s -> File(spritesDir, s).copyTo(File(mapsOut, "sprites/$s"), overwrite = true) }
        File(data, "LICENSES/DATA-ATTRIBUTION.txt").takeIf { it.isFile }?.copyTo(File(mapsOut, "ATTRIBUTION.txt"), overwrite = true)

        // Online demo style: one vector source per Goa package; every basemap layer is rendered
        // for each source (the extents do not overlap). URLs resolve through the demo backend.
        val base = "https://demo.rova.invalid/demo-assets/maps"
        val attribution = spec["attribution"] as String
        val templateText = styleTemplate.get().asFile.readText(Charsets.UTF_8)
            .replace("{{GLYPHS_URL}}", "$base/fonts/{fontstack}/{range}.pbf")
            .replace("{{SPRITE_URL}}", "$base/sprites/light")
            .replace("{{ATTRIBUTION}}", attribution)
        @Suppress("UNCHECKED_CAST")
        val style = JsonSlurper().parseText(templateText) as MutableMap<String, Any?>
        style["name"] = "ROVA light, Goa demo (Protomaps basemap v4 schema)"
        @Suppress("UNCHECKED_CAST")
        val metadata = (style["metadata"] as Map<String, Any?>?).orEmpty().toMutableMap()
        metadata["rova:demo"] = "DEMO MODE ONLY. Online demo style served by the in-app demo backend (Goa demo dataset v1). Generated from demo-maps/style-light.template.json."
        style["metadata"] = metadata
        style["sources"] = regions.associate { r ->
            r["slug"] as String to linkedMapOf(
                "type" to "vector",
                "url" to "pmtiles://$base/tiles/${r["file"]}",
                "attribution" to attribution,
            )
        }
        @Suppress("UNCHECKED_CAST")
        val layers = style["layers"] as List<Map<String, Any?>>
        style["layers"] = layers.flatMap { layer ->
            if (layer["source"] == "basemap") {
                regions.map { r -> LinkedHashMap(layer).apply { put("id", "${layer["id"]}-${r["slug"]}"); put("source", r["slug"]) } }
            } else {
                listOf(layer)
            }
        }
        File(mapsOut, "style.json").writeText(JsonOutput.prettyPrint(JsonOutput.toJson(style)), Charsets.UTF_8)
    }
}

val mapsData = rootProject.layout.projectDirectory.dir("devtools/maps/data")
val prepareDemoMapAssets = tasks.register<PrepareDemoMapAssets>("prepareDemoMapAssets") {
    group = "rova demo"
    description = "Copies the real Goa PMTiles, fonts and sprites into demo assets and writes packages.json (ADR-A014)."
    regionsSpec.set(layout.projectDirectory.file("demo-maps/regions.json"))
    styleTemplate.set(layout.projectDirectory.file("demo-maps/style-light.template.json"))
    mapsDataDir.set(mapsData)
    mapsDataInputs.from(
        fileTree(mapsData) {
            include("tiles/*-goa-*.pmtiles", "app-assets/rova-map/fonts/**", "app-assets/rova-map/sprites/**", "boundaries/*.geojson", "LICENSES/DATA-ATTRIBUTION.txt")
        },
    )
}

androidComponents {
    onVariants { variant ->
        variant.sources.assets?.addGeneratedSourceDirectory(prepareDemoMapAssets, PrepareDemoMapAssets::outputDirectory)
    }
}

// DEMO MODE ONLY (ADR-A013). Only :app's demo flavour may depend on this module; the module
// graph rule fails the build otherwise, and no demo release variant exists.
dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:network"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:location"))
    implementation(libs.okhttp)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    // Ed25519 offline entitlement proofs (subtle.Ed25519Sign, pure Java).
    implementation(libs.tink.android)
    ksp(libs.androidx.room.compiler)
    testImplementation(libs.okhttp.mockwebserver3)
    testImplementation(libs.json.schema.validator)
}
