import java.net.URI
import java.util.Properties

plugins {
    alias(libs.plugins.rova.android.application)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.kotlin.serialization)
}

/*
 * Build-time configuration (see ../config.template.properties). Resolution order:
 *   1. Gradle property   -Prova.<key>=value
 *   2. Environment var   ROVA_<KEY> (dots -> underscores, upper-case)
 *   3. config.local.properties (gitignored)
 * Missing values become empty strings, which the app treats as "not configured".
 */
val localConfig = Properties().apply {
    val file = rootProject.file("config.local.properties")
    if (file.exists()) file.inputStream().use { load(it) }
}

fun rovaConfig(key: String): String {
    val fullKey = "rova.$key"
    return providers.gradleProperty(fullKey).orNull
        ?: providers.environmentVariable("ROVA_" + key.uppercase().replace('.', '_')).orNull
        ?: localConfig.getProperty(fullKey)
        ?: ""
}

fun quoted(value: String): String = "\"" + value.replace("\\", "\\\\").replace("\"", "\\\"") + "\""

/** Demo backend base URL (scheme + host + port, no path). */
// Private MapLibre style. Never use the production style or credentials here.
val privateMaps = Properties().apply {
    val file = rootProject.file("local.properties")
    if (file.isFile) file.inputStream().use { load(it) }
}
fun privateMapSetting(name: String) =
    providers.environmentVariable(name).orNull ?: privateMaps.getProperty(name).orEmpty()

val privateMapStyle = run {
    val key = privateMapSetting("MAPTILER_API_KEY").trim()
    val template = privateMapSetting("MAPTILER_STYLE_URL").trim()
        .ifBlank { "https://api.maptiler.com/maps/hybrid/style.json?key=YOUR_API_KEY" }
    if (key.isBlank()) "" else {
        require(key.matches(Regex("[A-Za-z0-9_-]+")) &&
            template.matches(Regex("https://api[.]maptiler[.]com/maps/[A-Za-z0-9_-]+/style[.]json[?]key=YOUR_API_KEY"))) {
            "Check the private MapTiler configuration"
        }
        template.replace("YOUR_API_KEY", key)
    }
}

val demoApiBaseUrl: String = rovaConfig("api.baseUrl.demo").ifBlank { "http://127.0.0.1:8000" }.trimEnd('/')
val demoUri = URI(demoApiBaseUrl)
val demoApiHost = requireNotNull(demoUri.host) { "Missing demo backend host" }
require(demoUri.userInfo == null && demoUri.query == null && demoUri.fragment == null)
val localBackend = demoUri.scheme == "http"
require(demoUri.scheme == "https" || localBackend && (
    demoApiHost in setOf("127.0.0.1", "localhost", "10.0.2.2") ||
    demoApiHost.matches(Regex("""(?:10|192[.]168|172[.](?:1[6-9]|2[0-9]|3[01]))[.][0-9.]+"""))
)) { "Remote demo servers require HTTPS" }

/**
 * Demo-only network security config (ADR-A416): cleartext HTTP to the demo backend's host plus the
 * loopback forms used with adb reverse and the emulator. Live variants use the strict main config.
 */
abstract class DemoNetworkSecurityConfigTask : DefaultTask() {
    @get:Input
    abstract val hosts: ListProperty<String>

    @get:OutputDirectory
    abstract val outputDirectory: DirectoryProperty

    @TaskAction
    fun write() {
        val xml = outputDirectory.get().file("xml/network_security_config.xml").asFile
        xml.parentFile.mkdirs()
        xml.writeText(
            buildString {
                appendLine("<?xml version=\"1.0\" encoding=\"utf-8\"?>")
                appendLine("<!-- GENERATED for the demo flavour only: cleartext to the local demo backend (ADR-A416). -->")
                appendLine("<network-security-config>")
                appendLine("    <base-config cleartextTrafficPermitted=\"false\" />")
                if (hosts.get().isNotEmpty()) {
                appendLine("    <domain-config cleartextTrafficPermitted=\"true\">")
                hosts.get().forEach { appendLine("        <domain includeSubdomains=\"false\">$it</domain>") }
                appendLine("    </domain-config>")
                }
                appendLine("</network-security-config>")
            },
        )
    }
}

val generateDemoNetworkConfig = tasks.register<DemoNetworkSecurityConfigTask>("generateDemoNetworkSecurityConfig") {
    hosts.set(if (localBackend) listOf(demoApiHost) else emptyList())
}

android {
    namespace = "com.rova.app"

    defaultConfig {
        // Interim application ID; must be confirmed by the owner before any Play Console upload
        // (docs/BLOCKERS.md A-RELEASE-01).
        applicationId = "com.rova.app"
        versionCode = 1
        versionName = "0.1.0"

        buildConfigField("String", "GOOGLE_WEB_CLIENT_ID", quoted(rovaConfig("auth.googleWebClientId")))
        buildConfigField("String", "MAP_STYLE_URL", quoted(rovaConfig("maps.styleUrl")))
        buildConfigField("String", "TERRAIN_SOURCE_URL", quoted(rovaConfig("maps.terrainSourceUrl")))
        buildConfigField("String", "BILLING_CHANNEL", quoted(rovaConfig("billing.channel").ifBlank { "none" }))
        buildConfigField("String", "PUSH_PROVIDER", quoted(rovaConfig("push.provider").ifBlank { "none" }))
        buildConfigField("String", "SUPPORT_EMAIL", quoted(rovaConfig("contact.supportEmail")))
        buildConfigField("String", "AGENCY_EMAIL", quoted(rovaConfig("contact.agencyEmail")))
        buildConfigField("String", "APP_MODE", quoted("LIVE"))
        // Empty in LIVE; the demo flavour sets Kiro Cloud's demo backend URL.
        buildConfigField("String", "DEMO_API_BASE_URL", quoted(""))
    }

    // ADR-A013: strictly separated environments. demo is the default for owner testing.
    flavorDimensions += "mode"
    productFlavors {
        create("demo") {
            dimension = "mode"
            isDefault = true
            applicationIdSuffix = ".demo"
            versionNameSuffix = "-demo"
            buildConfigField("String", "APP_MODE", quoted("DEMO"))
            // Kiro Cloud's demo backend (docs/HANDOVER_KIRO_LOCAL.md §5). Default: the host laptop
            // through `adb reverse tcp:8000 tcp:8000` (USB device or emulator). For a phone on
            // Wi-Fi set rova.api.baseUrl.demo=http://<laptop-LAN-IP>:8000. Must equal the
            // backend's ROVA_API_BASE_URL, because download and photo URLs are built from it.
            buildConfigField("String", "DEMO_API_BASE_URL", quoted(demoApiBaseUrl))
            buildConfigField("String", "MAP_STYLE_URL", quoted(privateMapStyle))
        }
        create("live") {
            dimension = "mode"
            buildConfigField("String", "APP_MODE", quoted("LIVE"))
        }
    }

    buildFeatures {
        buildConfig = true
    }

    buildTypes {
        debug {
            isDefault = true
            applicationIdSuffix = ".debug"
            versionNameSuffix = "-debug"
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("DEBUG"))
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.debug")))
        }
        create("staging") {
            initWith(getByName("debug"))
            applicationIdSuffix = ".staging"
            versionNameSuffix = "-staging"
            // Libraries only publish debug/release; staging consumes release library variants so
            // no debug-only fixtures or dev hosts reach a staging build.
            matchingFallbacks += listOf("release")
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("STAGING"))
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.staging")))
        }
        release {
            isMinifyEnabled = true
            isShrinkResources = true
            proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("RELEASE"))
            // No production default. Production endpoints require owner approval.
            buildConfigField("String", "API_BASE_URL", quoted(rovaConfig("api.baseUrl.release")))
        }
        // Release-like local performance build (docs/android/performance/ROADMAP.md P0-01): R8 and
        // resource shrinking exactly as release, profileable from the shell, signed with the local
        // debug key (no release key is created or referenced). DEMO only: livePerf is disabled below.
        create("perf") {
            initWith(getByName("release"))
            isDebuggable = false
            isProfileable = true
            signingConfig = signingConfigs.getByName("debug")
            applicationIdSuffix = ".perf"
            versionNameSuffix = "-perf"
            // Libraries only publish debug/release; perf consumes release library variants so no
            // debug-only library code (component catalog, ui-tooling, ui-test-manifest) is packaged.
            matchingFallbacks += listOf("release")
            // x86_64 lets API 33+ emulators run the R8 build.
            ndk.abiFilters += setOf("arm64-v8a", "armeabi-v7a", "x86_64")
            buildConfigField("String", "ROVA_ENVIRONMENT", quoted("PERF"))
            buildConfigField("String", "API_BASE_URL", quoted(""))
        }
    }

    // Release library variants carry no glyph/sprite assets (:core:maps adds them to debug only),
    // so the perf build bundles the same local, gitignored set as debug builds (ADR-A301).
    sourceSets.getByName("perf").assets.srcDir(rootProject.file("devtools/maps/data/app-assets"))
}

// Brand release gate (ADR-A104, A-BRAND-01): every LIVE release and staging build fails while brand
// placeholders are in use. demoPerf is not gated: it is a local, debug-signed DEMO build.
tasks.named { it == "preLiveReleaseBuild" || it == "preLiveStagingBuild" }.configureEach {
    dependsOn(":core:brand:verifyBrandAssets")
}

// Demo exists only as demoDebug and demoPerf (local, debug-signed, release-like performance build):
// no demo staging or release build can be produced, and livePerf does not exist (ADR-A013).
androidComponents {
    onVariants(selector().withFlavor("mode" to "demo")) { variant ->
        variant.sources.res?.addGeneratedSourceDirectory(generateDemoNetworkConfig, DemoNetworkSecurityConfigTask::outputDirectory)
    }
    beforeVariants { variant ->
        val demo = variant.productFlavors.any { it.second == "demo" }
        val allowed = if (demo) variant.buildType == "debug" || variant.buildType == "perf" else variant.buildType != "perf"
        if (!allowed) {
            variant.enable = false
        }
    }
}

dependencies {
    // DEMO MODE ONLY: in-app demo backend, Goa seed data, test accounts, simulated billing.
    "demoImplementation"(project(":core:demo"))

    implementation(project(":core:common"))
    implementation(project(":core:model"))
    implementation(project(":core:data"))
    implementation(project(":core:navigation"))
    implementation(project(":core:designsystem"))
    implementation(project(":core:brand"))
    implementation(project(":core:network"))
    implementation(project(":core:database"))
    implementation(project(":core:datastore"))
    implementation(project(":core:security"))
    implementation(project(":core:session"))
    implementation(project(":core:entitlements"))
    implementation(project(":core:location"))
    implementation(project(":core:maps"))

    implementation(project(":feature:onboarding"))
    implementation(project(":feature:auth"))
    implementation(project(":feature:setup"))
    implementation(project(":feature:explore"))
    implementation(project(":feature:localawareness"))
    implementation(project(":feature:search"))
    implementation(project(":feature:footprints"))
    implementation(project(":feature:destination"))
    implementation(project(":feature:quietnearby"))
    implementation(project(":feature:offlinemaps"))
    implementation(project(":feature:terrain"))
    implementation(project(":feature:profile"))
    implementation(project(":feature:wishlist"))
    implementation(project(":feature:notifications"))
    implementation(project(":feature:settings"))
    implementation(project(":feature:support"))
    implementation(project(":feature:plus"))
    implementation(project(":feature:billing"))
    implementation(project(":feature:hiddengems"))
    implementation(project(":feature:creator"))

    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.core.splashscreen)
    implementation(libs.androidx.activity.compose)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.androidx.lifecycle.viewmodel.compose)
    implementation(libs.androidx.navigation.compose)
    implementation(libs.androidx.hilt.navigation.compose)
    implementation(libs.androidx.profileinstaller)
    implementation(libs.coil.compose)
    implementation(libs.coil.network.okhttp)

    // :core:testing is test-only. It used to be debugImplementation, which packaged Robolectric
    // (android-all jars, CJK fonts, ICU data) into the demo APK: 248 MB, too big for the emulator.
    testImplementation(project(":core:testing"))
    // Device tests need Android's looper, not the host-side Robolectric shadows.
    implementation(project(":core:ui"))
    androidTestImplementation(libs.androidx.room.runtime)
    androidTestImplementation(libs.androidx.test.core)
    androidTestImplementation(libs.androidx.compose.ui.test.junit4)
}
