plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.roborazzi)
}

android {
    namespace = "com.rova.core.designsystem"
}

// Screenshot goldens are committed (ADR-A102). Record: recordRoborazziDebug. Verify: verifyRoborazziDebug.
roborazzi {
    outputDir.set(layout.projectDirectory.dir("src/test/screenshots"))
}

tasks.withType<Test>().configureEach {
    // Robolectric native graphics needs more than the 512 MB default; one fork keeps RAM bounded.
    maxHeapSize = "1g"
    maxParallelForks = 1
}

dependencies {
    api(project(":core:model"))
    api(platform(libs.androidx.compose.bom))
    api(libs.androidx.compose.material3)
    api(libs.androidx.compose.material.icons.extended)
    implementation(libs.androidx.core.ktx)
    // RovaArtwork decodes bundled art off the main thread (already packaged by :app and :core:ui).
    implementation(libs.coil.compose)
    // Token file parsing only (JSON element API, no compiler plugin needed).
    implementation(libs.kotlinx.serialization.json)

    testImplementation(libs.roborazzi)
    testImplementation(libs.roborazzi.compose)
    testImplementation(libs.roborazzi.junit.rule)
}
