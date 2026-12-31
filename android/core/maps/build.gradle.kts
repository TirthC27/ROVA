plugins {
    alias(libs.plugins.rova.android.library)
    alias(libs.plugins.rova.android.compose)
    alias(libs.plugins.rova.android.hilt)
    alias(libs.plugins.room)
    alias(libs.plugins.kotlin.serialization)
}

android {
    namespace = "com.rova.core.maps"

    // Debug builds bundle the open-licensed glyph subset and sprite produced by
    // devtools/maps/setup.ps1 (gitignored, never committed). Offline styles use them when a
    // package brings no glyph/sprite assets of its own. Without them, labels are omitted (ADR-A301).
    sourceSets.getByName("debug") {
        assets.srcDir(rootProject.file("devtools/maps/data/app-assets"))
    }
}

// Offline map packages live in their own Room database owned by Lane D, so map package
// bookkeeping never conflicts with the general cache database in :core:database (ADR-A009).
room {
    schemaDirectory("$projectDir/schemas")
}

dependencies {
    api(project(":core:common"))
    api(project(":core:model"))
    implementation(project(":core:designsystem"))
    // @EnvironmentInterceptors for every OkHttpClient in this module (ADR-A013, ADR-A304).
    implementation(project(":core:network"))
    implementation(libs.maplibre.android)
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)
    implementation(libs.coil.compose)
    implementation(libs.androidx.work.runtime.ktx)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)
    implementation(libs.kotlinx.serialization.json)
    implementation(libs.okhttp)
    ksp(libs.androidx.room.compiler)

    testImplementation(libs.androidx.work.testing)
    testImplementation(libs.okhttp.mockwebserver3)
    testImplementation(libs.androidx.room.testing)
    androidTestImplementation(libs.androidx.test.core)
}
