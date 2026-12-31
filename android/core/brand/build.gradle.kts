import com.rova.buildlogic.brand.VerifyBrandAssetsTask

plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.roborazzi)
}

android {
    namespace = "com.rova.core.brand"
    // The release-gate rules are plain JDK Kotlin shared with build-logic. The same source file
    // is compiled into these unit tests, so the tested logic is the logic that gates releases.
    sourceSets.getByName("test").kotlin.directories +=
        rootProject.file("build-logic/convention/src/main/kotlin/com/rova/buildlogic/brand/rules").absolutePath
}

// Screenshot goldens are committed (ADR-A102). Record: recordRoborazziDebug. Verify: verifyRoborazziDebug.
roborazzi {
    outputDir.set(layout.projectDirectory.dir("src/test/screenshots"))
}

tasks.withType<Test>().configureEach {
    maxHeapSize = "1g"
    maxParallelForks = 1
}

dependencies {
    implementation(project(":core:designsystem"))
    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.roborazzi.junit.rule)
}

// Release gate (ADR-A104, A-BRAND-01): fails while brand placeholders are in use. The app's
// preLiveReleaseBuild and preLiveStagingBuild depend on it (android/app/build.gradle.kts); debug
// builds and the local demoPerf build never run it.
val verifyBrandAssets = tasks.register<VerifyBrandAssetsTask>("verifyBrandAssets") {
    group = "verification"
    description = "Fails while ROVA brand placeholders are in use (A-BRAND-01). :app:preLiveReleaseBuild and :app:preLiveStagingBuild depend on it."
    val appSources = rootProject.layout.projectDirectory.dir("app/src")
    markerFile.from(layout.projectDirectory.file("brand-masters.properties"))
    geometrySource.from(layout.projectDirectory.file("src/main/kotlin/com/rova/core/brand/RovaBrandPaths.kt"))
    launcherPlaceholders.from(fileTree(appSources) { include("*/res/drawable*/ic_launcher_placeholder*") })
    launcherIcons.from(fileTree(appSources) { include("*/res/mipmap-anydpi*/ic_launcher*.xml") })
    displayRoot.set(rootProject.layout.projectDirectory)
    report.set(layout.buildDirectory.file("reports/rova/brand-assets.txt"))
}
