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
    ksp(libs.androidx.room.compiler)
    testImplementation(libs.okhttp.mockwebserver3)
}
